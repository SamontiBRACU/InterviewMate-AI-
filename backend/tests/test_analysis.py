import uuid

import pytest
from conftest import make_user
from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session

from app.analysis import metrics as m
from app.analysis.service import analyze_answer
from app.llm.provider import LLMError, LLMResult
from app.models import GrammarError, Question, User, VocabularyRecord
from app.questions.bank_v1 import rows

ANSWER = ("Umm, I has worked on a web project with my team for six months and you know we deliver it on time "
          "because we planned every week carefully.")


@pytest.fixture(autouse=True)
def bank(engine):
    with Session(engine) as db:
        db.execute(delete(Question))
        db.execute(insert(Question), rows())
        db.commit()


def assessment_data():
    rating = {"score": 3, "evidence": "web project"}
    names = ("relevance", "knowledge", "completeness", "coherence", "sentence_construction", "professionalism")
    return {
        "ratings": {n: dict(rating) for n in names},
        "grammar_errors": [
            {"original": "I has worked", "correction": "I have worked", "error_type": "agreement",
             "explanation": "Use have with I."},
            {"original": "she go home", "correction": "she goes home", "error_type": "made up", "explanation": "-"},
            {"original": "on time", "correction": "on time.", "error_type": "punctuation", "explanation": "-"},
        ],
        "vocabulary": [{"word": "deliver", "suggestion": "shipped", "reason": "-"}],
        "phrasing": [], "tips": ["Give a result."], "practice_topics": ["Agreement"],
        "improved_answer": "I worked on a web project.", "follow_up_question": "What was your own part in it?",
    }


class FakeLLM:
    name, model = "fake", "fake-1"

    def __init__(self, error=None):
        self.error, self.calls = error, 0

    def generate_json(self, system, prompt, schema):
        self.calls += 1
        if self.error:
            raise LLMError(self.error)
        return LLMResult(assessment_data(), 5, 6)


def start(client, outbox, consent=True):
    email, auth = make_user(client, outbox)
    if consent:
        assert client.post("/api/v1/me/ai-consent", headers=auth).json()["ai_consent"]
    interview = client.post("/api/v1/interviews", headers=auth, json={
        "job_position": "Developer", "industry": "Software", "experience_level": "entry", "difficulty": "beginner",
        "duration_minutes": 9, "language": "en", "category": "hr"}).json()
    state = client.post(f"/api/v1/interviews/{interview['id']}/sessions", headers=auth).json()
    return email, auth, state


def answer(client, auth, question, text=ANSWER):
    state = client.post(f"/api/v1/questions/{question['id']}/submit", headers=auth, json={"text": text}).json()
    return state, next(q for q in state["answered"] if q["id"] == question["id"])


def analyze(engine, answer_id, llm):
    with Session(engine) as db:
        analyze_answer(db, uuid.UUID(answer_id), llm)


def get(client, auth, answer_id):
    return client.get(f"/api/v1/answers/{answer_id}/analysis", headers=auth).json()


def test_measured_metrics():
    assert m.words("আমি দলে কাজ করি।") == ["আমি", "দলে", "কাজ", "করি"]
    timings = [{"start_ms": 0, "end_ms": 400}, {"start_ms": 3000, "end_ms": 30000}]
    result = m.measure("um you know it works", timings, "en")
    assert result["fillers"] == {"um": 1, "you know": 1}
    assert (result["words_per_minute"], result["long_pauses"]) == (4, 1)
    assert m.fluency_score(m.measure("typed", [], "en"), "en") is None
    assert m.mtld(["a"] * 20) is None and m.mtld(["a"] * 60) < m.mtld([str(i) for i in range(60)])
    assert m.grammar_score(1, 100) == 92 and m.grammar_score(50, 100) == 0


def test_feedback_is_verified_and_scored(client, outbox, engine, queued_analysis):
    email, auth, state = start(client, outbox)
    _, item = answer(client, auth, state["current"])
    assert str(queued_analysis[-1]) == item["answer_id"]
    assert get(client, auth, item["answer_id"])["status"] == "pending"
    llm = FakeLLM()
    analyze(engine, item["answer_id"], llm)
    analyze(engine, item["answer_id"], llm)  # a complete report is not paid for twice
    report = get(client, auth, item["answer_id"])
    scores = {s["dimension"]: s["score"] for s in report["scores"]}
    assert llm.calls == 1 and [e["original"] for e in report["grammar_errors"]] == ["I has worked"]
    assert scores["relevance"] == 75 and scores["knowledge"] is None and scores["fluency"] is None
    assert 0 < scores["grammar"] < 100 and report["feedback"]["note"] is None
    with Session(engine) as db:
        user = db.scalars(select(User).where(User.email == email)).one()
        assert db.scalars(select(VocabularyRecord).where(VocabularyRecord.user_id == user.id)).one().times_seen == 1
        assert len(db.scalars(select(GrammarError).where(GrammarError.user_id == user.id)).all()) == 1


def test_nothing_is_sent_without_consent_then_report_is_completed(client, outbox, engine):
    _, auth, state = start(client, outbox, consent=False)
    _, item = answer(client, auth, state["current"])
    llm = FakeLLM()
    analyze(engine, item["answer_id"], llm)
    report = get(client, auth, item["answer_id"])
    assert llm.calls == 0 and report["feedback"]["note"] == "consent_required"
    assert report["feedback"]["metrics"]["fillers"]
    client.post("/api/v1/me/ai-consent", headers=auth)
    analyze(engine, item["answer_id"], llm)
    assert get(client, auth, item["answer_id"])["feedback"]["note"] is None


@pytest.mark.parametrize(("text", "llm", "note"), [
    ("Too short.", FakeLLM(), "too_short"), (ANSWER, None, "not_configured"),
    (ANSWER, FakeLLM(error="http_429"), "provider_error")])
def test_partial_reports(client, outbox, engine, text, llm, note):
    _, auth, state = start(client, outbox)
    _, item = answer(client, auth, state["current"], text)
    analyze(engine, item["answer_id"], llm)
    assert get(client, auth, item["answer_id"])["feedback"]["note"] == note


def test_follow_ups(client, outbox, engine):
    _, auth, state = start(client, outbox)
    first = state["current"]
    state, item = answer(client, auth, first)
    second = state["current"]
    url = f"/api/v1/questions/{first['id']}/follow-up"
    assert client.post(url, headers=auth).json()["error"]["code"] == "no_follow_up"
    analyze(engine, item["answer_id"], FakeLLM())
    state = client.post(url, headers=auth).json()
    assert state["total"] == 4 and state["current"]["is_follow_up"] and state["current"]["position"] == 2
    assert client.post(url, headers=auth).json()["total"] == 4  # repeating adds nothing
    state, _ = answer(client, auth, state["current"])
    assert state["current"]["id"] == second["id"] and state["current"]["position"] == 3


def test_follow_up_reopens_a_finished_interview(client, outbox, engine):
    _, auth, state = start(client, outbox)
    while state["current"]:
        question = state["current"]
        state, item = answer(client, auth, question)
    analyze(engine, item["answer_id"], FakeLLM())
    state = client.post(f"/api/v1/questions/{question['id']}/follow-up", headers=auth).json()
    assert state["status"] == "in_progress" and state["current"]["position"] == 4


def test_feedback_is_private(client, outbox, engine):
    _, owner, state = start(client, outbox)
    _, item = answer(client, owner, state["current"])
    _, other = make_user(client, outbox)
    url = f"/api/v1/answers/{item['answer_id']}"
    assert client.get(f"{url}/analysis", headers=other).status_code == 404
    assert client.post(f"{url}/analyze", headers=other).status_code == 404
