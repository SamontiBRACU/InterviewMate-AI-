import pytest
from conftest import make_user
from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session
from test_analysis import ANSWER, FakeLLM, analyze, answer, start

from app.db.enums import Dimension as D
from app.evaluation import scoring
from app.models import EvaluationReport, LearningProgress, Question
from app.questions.bank_v1 import rows


@pytest.fixture(autouse=True)
def bank(engine):
    with Session(engine) as db:
        db.execute(delete(Question))
        db.execute(insert(Question), rows())
        db.commit()


def run_interview(client, outbox, engine, texts, consent=True, analyse=True):
    _, auth, state = start(client, outbox, consent)
    ids = []
    for text in texts:
        state, item = answer(client, auth, state["current"], text)
        ids.append(item["answer_id"])
    if analyse:
        for answer_id in ids:
            analyze(engine, answer_id, FakeLLM())
    return auth, state, ids


def get_report(client, auth, state):
    return client.get(f"/api/v1/sessions/{state['id']}/report", headers=auth)


def saved(engine, session_id):
    with Session(engine) as db:
        reports = db.scalars(select(EvaluationReport).where(EvaluationReport.session_id == session_id)).all()
        progress = db.scalars(select(LearningProgress).where(LearningProgress.session_id == session_id)).all()
        return reports, progress


def test_formulas():
    scores = {D.RELEVANCE: 100, D.COMPLETENESS: 50, D.GRAMMAR: None, D.VOCABULARY: 0}
    assert scoring.overall(scores) == round((25 + 10) / 0.55, 2)
    assert scoring.overall({D.FLUENCY: 100}) is None
    means, counts = scoring.combine([{D.RELEVANCE: 50}, {D.RELEVANCE: 100}, {}])
    assert means[D.RELEVANCE] == 75 and counts[D.RELEVANCE] == 2 and means[D.GRAMMAR] is None


def test_report_is_reproducible_from_stored_scores(client, outbox, engine):
    auth, state, _ = run_interview(client, outbox, engine, [ANSWER, ANSWER + " It went well.", "Too short."])
    report = get_report(client, auth, state).json()
    assert (report["status"], report["answered"], report["scored"]) == ("ready", 3, 2)
    means = {D(d["dimension"]): d["score"] for d in report["dimensions"]}
    assert report["overall"] == scoring.overall(means) and report["technical"] is None
    assert report["answers"][2]["state"] == "too_short" and report["answers"][2]["overall"] is None
    assert len(report["strongest"]) == 1 and report["strongest"] != report["weakest"]
    assert report["practice_topics"] == ["Agreement"] and report["grammar_patterns"] == {"agreement": 2}
    assert get_report(client, auth, state).json() == report
    reports, progress = saved(engine, state["id"])
    assert len(reports) == 1 and float(reports[0].overall_score) == report["overall"]
    assert [p.metric for p in progress].count("overall") == 1


def test_waiting_then_ready(client, outbox, engine):
    auth, state, ids = run_interview(client, outbox, engine, [ANSWER] * 3, analyse=False)
    assert get_report(client, auth, state).json()["status"] == "waiting"
    assert saved(engine, state["id"]) == ([], [])
    for answer_id in ids:
        analyze(engine, answer_id, FakeLLM())
    assert get_report(client, auth, state).json()["status"] == "ready"


def test_without_ai_there_is_no_overall_score(client, outbox, engine):
    auth, state, _ = run_interview(client, outbox, engine, [ANSWER] * 3, consent=False)
    report = get_report(client, auth, state).json()
    assert report["status"] == "partial" and report["overall"] is None
    assert not saved(engine, state["id"])[1]


def test_follow_up_removes_the_saved_report(client, outbox, engine):
    auth, state, _ = run_interview(client, outbox, engine, [ANSWER] * 3)
    report = get_report(client, auth, state).json()
    assert saved(engine, state["id"])[0]
    first = client.get(f"/api/v1/sessions/{state['id']}", headers=auth).json()["answered"][0]
    client.post(f"/api/v1/questions/{first['id']}/follow-up", headers=auth)
    assert saved(engine, state["id"]) == ([], [])
    assert get_report(client, auth, state).status_code == 409 and report["overall"] is not None


def test_report_is_private_and_needs_completion(client, outbox, engine):
    _, owner, state = start(client, outbox)
    assert get_report(client, owner, state).status_code == 409
    _, other = make_user(client, outbox)
    assert get_report(client, other, state).status_code == 404
