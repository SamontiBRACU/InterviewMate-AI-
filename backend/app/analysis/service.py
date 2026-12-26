"""Analyse one answer: measured metrics always, model feedback when allowed and available."""
import logging
import time
import uuid
from datetime import UTC, datetime, timedelta

from pydantic import ValidationError
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.analysis import llm as assessment
from app.analysis import metrics as m
from app.db.enums import Category, Dimension, ProcessingStatus, ScoreSource
from app.evaluation import scoring
from app.llm.provider import LLMError, LLMProvider
from app.models import (
    AIRequestLog,
    AudioRecording,
    EvaluationReport,
    EvaluationScore,
    GrammarError,
    Interview,
    InterviewQuestion,
    InterviewSession,
    Transcription,
    User,
    UserAnswer,
    UserProfile,
    VocabularyRecord,
)

log = logging.getLogger(__name__)
KNOWLEDGE_CATEGORIES = (Category.TECHNICAL, Category.ACADEMIC)


def find_report(db: Session, answer_id: uuid.UUID) -> EvaluationReport | None:
    return db.scalars(select(EvaluationReport).where(EvaluationReport.answer_id == answer_id)).first()


def is_complete(report: EvaluationReport | None) -> bool:
    """A report with no missing AI part. Too-short answers are complete too."""
    return report is not None and report.feedback.get("note") in (None, "too_short")


def _context(db: Session, answer_id: uuid.UUID):
    return db.execute(
        select(UserAnswer, InterviewQuestion, Interview, User, UserProfile)
        .select_from(UserAnswer).join(InterviewQuestion).join(InterviewSession).join(Interview)
        .join(User, User.id == InterviewSession.user_id).join(UserProfile, UserProfile.user_id == User.id)
        .where(UserAnswer.id == answer_id)).first()


def _ask_model(db: Session, user_id: uuid.UUID, llm: LLMProvider, request: str):
    db.commit()  # no open transaction while waiting for the provider
    started, result, error, parsed = time.monotonic(), None, None, None
    try:
        result = llm.generate_json(assessment.SYSTEM, request, assessment.Assessment.model_json_schema())
        parsed = assessment.Assessment.model_validate(result.data)
    except LLMError as exc:
        error = exc.code
    except ValidationError:
        error = "invalid_output"
    db.add(AIRequestLog(
        user_id=user_id, operation="analyze_answer", provider=llm.name, model=llm.model,
        latency_ms=int((time.monotonic() - started) * 1000), succeeded=error is None, error_code=error,
        input_units=result.input_tokens if result else 0, output_units=result.output_tokens if result else 0))
    db.commit()
    return parsed, error


def analyze_answer(db: Session, answer_id: uuid.UUID, llm: LLMProvider | None) -> None:
    row = _context(db, answer_id)
    if row is None:
        return
    answer, question, interview, user, profile = row
    if answer.status != ProcessingStatus.DONE or not answer.text or is_complete(find_report(db, answer_id)):
        return
    text, mode, language = answer.text, answer.mode, interview.language
    timings = []
    if mode == "voice":
        timings = db.scalar(select(Transcription.words).join(AudioRecording).where(
            AudioRecording.answer_id == answer_id, AudioRecording.is_final)) or []
    measured = m.measure(text, timings, language)

    result, note = None, None
    if measured["word_count"] < m.MIN_WORDS:
        note = "too_short"
    elif profile.ai_consent_at is None:
        note = "consent_required"
    elif llm is None:
        note = "not_configured"
    elif db.scalar(select(func.count()).select_from(AIRequestLog).where(
            AIRequestLog.user_id == user.id,
            AIRequestLog.created_at >= datetime.now(UTC) - timedelta(days=1))) >= user.daily_ai_limit:
        note = "daily_limit"
    else:
        request = assessment.prompt(
            question=question.text, expected_points=question.expected_points, answer=text, mode=mode,
            job_position=interview.job_position, category=interview.category,
            difficulty=interview.difficulty, answer_language=language,
            explanation_language=profile.explanation_language)
        result, error = _ask_model(db, user.id, llm, request)
        if result:
            result = assessment.verify(result, text)
        else:
            log.warning("Analysis failed: %s", error)
            note = "provider_error"
    _save(db, answer_id, measured, result, note)


def _scores(measured: dict, result, category: str, language: str) -> list[tuple]:
    """(dimension, score or None, source, evidence)"""
    fluency = m.fluency_score(measured, language)
    rows = [(Dimension.FLUENCY, fluency, ScoreSource.MEASURED,
             {k: measured[k] for k in ("words_per_minute", "long_pauses", "fillers") if k in measured})]
    if result is None:
        return rows
    r = result.ratings
    grammar = m.grammar_score(len(result.grammar_errors), measured["word_count"]) if language == "en" else None
    diversity = m.diversity_score(measured["mtld"])
    professional = r.professionalism.score * 25
    knowledge = r.knowledge.score * 25 if category in KNOWLEDGE_CATEGORIES else None
    return rows + [
        (Dimension.RELEVANCE, r.relevance.score * 25, ScoreSource.LLM_RUBRIC, {"quote": r.relevance.evidence}),
        (Dimension.KNOWLEDGE, knowledge, ScoreSource.LLM_RUBRIC, {"quote": r.knowledge.evidence}),
        (Dimension.COMPLETENESS, (r.completeness.score + r.coherence.score) * 12.5, ScoreSource.LLM_RUBRIC,
         {"completeness": r.completeness.score, "coherence": r.coherence.score,
          "sentence_construction": r.sentence_construction.score, "quote": r.completeness.evidence}),
        (Dimension.GRAMMAR, grammar, ScoreSource.COMBINED, {"errors": len(result.grammar_errors)}),
        (Dimension.VOCABULARY, professional if diversity is None else (professional + diversity) / 2,
         ScoreSource.COMBINED, {"mtld": measured["mtld"], "professionalism": r.professionalism.score}),
    ]


def _save(db: Session, answer_id: uuid.UUID, measured: dict, result, note: str | None) -> None:
    """Replace any partial report. The answer row is locked so two workers cannot both insert."""
    if db.get(UserAnswer, answer_id, with_for_update=True) is None:
        return  # deleted while we waited
    if is_complete(find_report(db, answer_id)):
        return
    _, _, interview, user, _ = _context(db, answer_id)
    db.execute(delete(EvaluationReport).where(EvaluationReport.answer_id == answer_id))
    db.execute(delete(GrammarError).where(GrammarError.answer_id == answer_id))
    feedback = {"note": note, "metrics": measured}
    if result:
        feedback |= result.model_dump(exclude={"ratings", "grammar_errors"})
    report = EvaluationReport(answer_id=answer_id, rubric_version="v1", feedback=feedback)
    db.add(report)
    db.flush()
    if note != "too_short":
        rows = _scores(measured, result, interview.category, interview.language)
        report.overall_score = scoring.overall({d: score for d, score, _, _ in rows})
        db.add_all(EvaluationScore(report_id=report.id, dimension=d, score=score, weight=scoring.WEIGHTS[d],
                                   source=source, evidence=evidence) for d, score, source, evidence in rows)
    if result:
        db.add_all(GrammarError(answer_id=answer_id, user_id=user.id, **e.model_dump())
                   for e in result.grammar_errors)
        for item in {v.word.lower(): v for v in result.vocabulary}.values():
            record = db.scalars(select(VocabularyRecord).where(
                VocabularyRecord.user_id == user.id, VocabularyRecord.word == item.word.lower())).first()
            if record:
                record.times_seen, record.suggestion = record.times_seen + 1, item.suggestion
            else:
                db.add(VocabularyRecord(user_id=user.id, word=item.word.lower(), suggestion=item.suggestion))
    db.commit()
