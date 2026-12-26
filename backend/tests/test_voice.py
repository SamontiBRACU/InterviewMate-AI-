import subprocess
import uuid
from datetime import UTC, datetime, timedelta

import boto3
import httpx
import pytest
from conftest import PASSWORD, make_user
from moto import mock_aws
from sqlalchemy import delete, insert, select, update
from sqlalchemy.orm import Session

from app.audio import service as audio
from app.audio import storage
from app.audio.files import BadAudio, sniff, to_wav
from app.interviews import router as interviews_router
from app.models import AudioRecording, Question, Transcription
from app.questions.bank_v1 import rows
from app.speech.stt import STTError, Transcript, WhisperAPI
from app.speech.tasks import process_answer

CODECS = {"webm": ["-c:a", "libopus"], "ogg": ["-c:a", "libopus"], "mp4": ["-c:a", "aac"], "wav": []}


def make_audio(tmp_path, ext="webm", seconds=2) -> bytes:
    path = tmp_path / f"a-{seconds}.{ext}"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=duration={seconds}",
                    *CODECS[ext], str(path)], check=True)
    return path.read_bytes()


@pytest.fixture(autouse=True)
def setup(engine, tmp_path, monkeypatch):
    with Session(engine) as db:
        db.execute(delete(Question))
        db.execute(insert(Question), rows())
        db.commit()
    local = storage.LocalStorage(str(tmp_path / "store"))
    for module in (storage, audio):
        monkeypatch.setattr(module, "get_storage", lambda: local)
    monkeypatch.setattr("app.speech.tasks.get_storage", lambda: local)
    queued = []
    monkeypatch.setattr(interviews_router, "queue_transcription", lambda db, answer_id: queued.append(answer_id))
    return local, queued


class FakeSTT:
    name, model = "fake", "fake-whisper"

    def __init__(self, text="Umm, I am a developer.", error=None):
        self.text, self.error = text, error

    def transcribe(self, wav, language):
        assert sniff(wav)[0] == "audio/wav"
        if self.error:
            raise self.error
        return Transcript(self.text, [{"word": "Umm", "start_ms": 0, "end_ms": 300}], 2)


def start(client, outbox, consent=True):
    email, auth = make_user(client, outbox)
    if consent:
        assert client.post("/api/v1/me/recording-consent", headers=auth).json()["recording_consent"]
    interview = client.post("/api/v1/interviews", headers=auth, json={
        "job_position": "Developer", "industry": "Software", "experience_level": "entry", "difficulty": "beginner",
        "duration_minutes": 9, "language": "en", "category": "hr"}).json()
    state = client.post(f"/api/v1/interviews/{interview['id']}/sessions", headers=auth).json()
    return auth, state


def upload(client, auth, question, data):
    return client.post(f"/api/v1/questions/{question['id']}/recordings", headers=auth,
                       files={"file": ("x.bin", data, "application/octet-stream")})


def submit(client, auth, question, **body):
    return client.post(f"/api/v1/questions/{question['id']}/submit", headers=auth, json=body)


def voice_answer(client, auth, question, tmp_path):
    recording = upload(client, auth, question, make_audio(tmp_path)).json()
    assert submit(client, auth, question, recording_id=recording["id"]).status_code == 200
    return recording["id"]


def test_voice_answer_is_transcribed(client, outbox, engine, setup, tmp_path):
    _, queued = setup
    auth, state = start(client, outbox)
    recording = voice_answer(client, auth, state["current"], tmp_path)
    with Session(engine) as db:
        process_answer(db, queued[-1], FakeSTT())
        process_answer(db, queued[-1], FakeSTT("changed"))  # running twice does nothing
        assert db.scalars(select(Transcription).where(
            Transcription.recording_id == uuid.UUID(recording))).one().words[0]["word"] == "Umm"
    answer = client.get(f"/api/v1/sessions/{state['id']}", headers=auth).json()["answered"][0]
    assert (answer["processing"], answer["answer"]) == ("done", "Umm, I am a developer.")
    assert client.get(f"/api/v1/recordings/{recording}/audio", headers=auth).headers["content-type"] == "audio/webm"


def test_consent_content_and_size_are_checked(client, outbox, tmp_path):
    auth, state = start(client, outbox, consent=False)
    assert upload(client, auth, state["current"], make_audio(tmp_path)).json()["error"]["code"] == "consent_required"
    client.post("/api/v1/me/recording-consent", headers=auth)
    assert upload(client, auth, state["current"], b"<html>not audio</html>").status_code == 415
    assert upload(client, auth, state["current"], b"OggS" + bytes(10 * 1024 * 1024)).status_code == 413


def test_new_take_replaces_old(client, outbox, setup, tmp_path):
    local, _ = setup
    auth, state = start(client, outbox)
    first = upload(client, auth, state["current"], make_audio(tmp_path)).json()["id"]
    upload(client, auth, state["current"], make_audio(tmp_path))
    assert client.get(f"/api/v1/recordings/{first}/audio", headers=auth).status_code == 404
    assert len([p for p in local.root.rglob("*") if p.is_file()]) == 1


def test_failure_can_be_retried_or_typed(client, outbox, engine, setup, tmp_path):
    _, queued = setup
    auth, state = start(client, outbox)
    question = state["current"]
    voice_answer(client, auth, question, tmp_path)
    with Session(engine) as db:
        with pytest.raises(STTError):
            process_answer(db, queued[-1], FakeSTT(error=STTError("http_429", retryable=True)))
        process_answer(db, queued[-1], FakeSTT(error=STTError("http_400")))
    assert client.post(f"/api/v1/questions/{question['id']}/retry", headers=auth).status_code == 200
    with Session(engine) as db:
        process_answer(db, queued[-1], None)
    typed = submit(client, auth, question, text="Typed instead").json()["answered"][0]
    assert (typed["mode"], typed["answer"], typed["processing"]) == ("text", "Typed instead", "done")


def test_recordings_are_private_and_deletable(client, outbox, setup, tmp_path):
    local, _ = setup
    owner, state = start(client, outbox)
    recording = voice_answer(client, owner, state["current"], tmp_path)
    other, _ = start(client, outbox)
    url = f"/api/v1/recordings/{recording}"
    assert client.get(f"{url}/audio", headers=other).status_code == 404
    assert client.delete(url, headers=other).status_code == 404
    assert client.delete(url, headers=owner).status_code == 204
    assert not [p for p in local.root.rglob("*") if p.is_file()]


def test_retention_and_account_deletion_remove_files(client, outbox, engine, setup, tmp_path):
    local, _ = setup
    files = lambda: [p for p in local.root.rglob("*") if p.is_file()]  # noqa: E731
    auth, state = start(client, outbox)
    recording = voice_answer(client, auth, state["current"], tmp_path)
    with Session(engine) as db:
        db.execute(update(AudioRecording).where(AudioRecording.id == uuid.UUID(recording))
                   .values(delete_after=datetime.now(UTC) - timedelta(days=1)))
        db.commit()
        assert audio.purge_expired(db) >= 1
    assert not files()
    auth, state = start(client, outbox)
    voice_answer(client, auth, state["current"], tmp_path)
    client.request("DELETE", "/api/v1/me", headers=auth, json={"password": PASSWORD})
    assert not files()


@pytest.mark.parametrize("ext", list(CODECS))
def test_browser_formats_convert(tmp_path, ext):
    wav, duration = to_wav(make_audio(tmp_path, ext))
    assert sniff(wav)[0] == "audio/wav" and 1900 <= duration <= 2200


def test_long_and_broken_audio_is_rejected(tmp_path):
    with pytest.raises(BadAudio, match="3 minutes"):
        to_wav(make_audio(tmp_path, "ogg", seconds=185))
    with pytest.raises(BadAudio):
        to_wav(b"OggS" + b"junk" * 20)


def test_whisper_request_and_errors():
    seen = {}

    def handler(request):
        seen["body"], seen["url"] = request.read(), str(request.url)
        return httpx.Response(200, json={"text": " hi ", "words": [{"word": "hi", "start": 0.1, "end": 0.4}]})

    api = WhisperAPI("k", "m", "https://example.test/v1", httpx.MockTransport(handler))
    result = api.transcribe(b"RIFF", "en")
    assert result.text == "hi" and result.words[0] == {"word": "hi", "start_ms": 100, "end_ms": 400}
    assert seen["url"] == "https://example.test/v1/audio/transcriptions" and b"verbose_json" in seen["body"]
    busy = WhisperAPI("k", "m", "https://example.test/v1", httpx.MockTransport(lambda _: httpx.Response(429)))
    with pytest.raises(STTError) as error:
        busy.transcribe(b"RIFF", "en")
    assert error.value.retryable


@mock_aws
def test_s3_storage():
    client = boto3.client("s3", region_name="us-east-1")
    client.create_bucket(Bucket="audio-test")
    s3 = storage.S3Storage(client, "audio-test")
    s3.save("u/1", b"data")
    assert s3.read("u/1") == b"data"
    s3.delete("u/1")
    s3.delete("u/1")
