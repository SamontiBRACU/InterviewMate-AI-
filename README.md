# InterviewMate AI

Interview and English speaking practice: mock interviews by voice or text, feedback that quotes your answer,
reports, speaking exercises, a progress dashboard and an admin panel. English and Bengali interviews.

**Stack:** React, TypeScript, Tailwind, FastAPI, SQLAlchemy, PostgreSQL, Redis, Celery, Gemini, Groq Whisper, Docker.

**Docs:** [Architecture](docs/ARCHITECTURE.md) · [Deployment](docs/DEPLOYMENT.md) ·
[Security](docs/SECURITY.md) · [Test report](docs/TEST_REPORT.md)

## Not included
- No pronunciation, phoneme or word-stress scoring. Spoken exercises only check which words were recognised.
- The interface is in English. Bengali covers interviews, explanations and exercise notes.
- Status updates use polling, not WebSockets or server-sent events.
- Only Gemini is implemented for text AI, and Groq (or another OpenAI-compatible service) for speech.
- No payments; "limits" are daily AI quotas.

## Run everything (Docker)

    cp .env.example .env
    docker compose up --build

- App: http://localhost:5173
- API docs: http://localhost:8000/api/docs
- Health: http://localhost:8000/api/v1/health/ready
- Test mailbox: http://localhost:8025

Stop with `docker compose down`. Adding `-v` also deletes the database.

## Accounts

Register at http://localhost:5173/register, then open the verification email at http://localhost:8025.
To make a verified user an administrator:

    docker compose exec api python -m scripts.create_admin you@example.com

## AI questions (optional)

Put a Gemini key in `.env` as `GEMINI_API_KEY`, then `docker compose up -d`. Without a key, or if the call fails
or the daily limit is reached, questions come from the built-in bank. Each question is labelled with its source.
On the free tier Google may use what is sent to improve its products: the interview setup fields are sent, so do not
type private information into them.

## Voice answers

Put a Groq key in `.env` as `GROQ_API_KEY`, then `docker compose up -d`. Without it you can still record and play
back, and you are asked to type the answer. Recordings are sent to Groq for transcription.

The microphone only works on `http://localhost` or over HTTPS, not on a LAN IP address.
Recordings are deleted after the number of days set in your profile (a change applies to new recordings).
The AI voice is your browser's own speech voice; Bengali needs a Bengali voice installed on the device.

Running without Docker needs FFmpeg on the PATH, and the worker plus `celery -A app.worker.celery_app:celery beat`.

The voice browser test is skipped unless a fake speech server is used. Run this with the backend outside Docker:

    python backend/scripts/fake_stt.py     # leave running
    # start the API and worker with GROQ_API_KEY=fake and STT_BASE_URL=http://127.0.0.1:8099
    cd frontend && E2E_FAKE_STT=1 npm run e2e

## Feedback

Each answer gets measured results (words, pace, pauses, fillers) without any AI service. Ratings, corrections and an
improved answer need `GEMINI_API_KEY` and the learner's permission, because the text is sent to Google.
Formulas are in `backend/app/analysis/metrics.py`; the model's instructions are in `backend/app/analysis/llm.py`.

Check the real model before trusting the scores (12 requests):

    docker compose exec api python -m scripts.benchmark_analysis

## Report

Finish an interview and open **View report**. It is calculated from the stored answer scores, with no extra AI call:
each dimension is the mean over the answers that have it, and the overall score is the weighted mean of those
(weights in `backend/app/evaluation/scoring.py`). Unanswered and too-short answers are not scored as zero; the report
says how many answers it is based on. Without AI ratings there is no overall score.

## Practice

**Practice** in the menu has a daily set and 48 exercises at three levels. Choice exercises are marked by the server.
Spoken exercises need `GROQ_API_KEY` and show which words were recognised. **This is not a pronunciation score:**
speech recognition often guesses the intended word even when it was said unclearly. Word stress and sounds are
practised by listening and comparing. Phoneme-level scoring would need a service such as Azure Speech.

## Dashboard

Totals, speaking time, weekly activity, trends, repeated mistakes and a five-exercise weekly plan. Trends compare only
interviews with the same category, difficulty, language and rubric. Questions still differ between interviews, so a
change is not proof of improvement. The plan follows fixed rules in `backend/app/learning/service.py`.
Days and weeks follow UTC.

## Administration

Make yourself an admin (see **Accounts**), reload, and open **Admin**: usage, users and daily AI limits, the question
bank, the AI request log and learners' feedback. Admins cannot read learners' answers or play their recordings.
Accounts can be deactivated but only their owner can delete them. Admin changes are written to the API log.

## End-to-end test (stack running)

    cd frontend
    npm ci
    npx playwright install chromium
    npm run e2e

## Tests

Backend (Python 3.11+, with `docker compose up -d db redis` running):

    docker compose exec db createdb -U interviewmate interviewmate_test   # once
    cd backend
    python -m venv .venv
    source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
    pip install -r requirements-dev.txt
    export TEST_DATABASE_URL=postgresql+psycopg://interviewmate:devpassword@localhost:5432/interviewmate_test
    ruff check .
    pytest

In PowerShell use `$env:TEST_DATABASE_URL="..."` instead of `export`.

Frontend (Node 22):

    cd frontend
    npm ci
    npm test
    npm run build

## Check the worker

    docker compose exec worker celery -A app.worker.celery_app:celery call system.ping
    docker compose logs worker

The log should show the task returning `pong`.

## Common problems

- **Feedback stays "Analysing…":** check `docker compose logs worker`.
- **"column ai_consent_at does not exist":** run `docker compose run --rm migrate`.
- **Answer stays "Transcribing…":** check `docker compose logs worker`. After 5 minutes a Retry button appears.
- **Speech service busy / `http_429`:** the Groq free limit was reached; retry later or type the answer.
- **Permission denied on /data/audio:** `docker compose down`, then `docker volume rm interviewmate_audio` (deletes recordings).
- **Questions always say "question bank":** check the key, then `docker compose logs api` for `Question generation failed`.
  `http_429` is a rate limit; `http_404` means the model name in `GEMINI_MODEL` is not available to your key.
- **"No questions are available":** run `docker compose run --rm migrate` to load the question bank.
- **Set JWT_SECRET:** your `.env` is from an older phase. Add the new lines from `.env.example`.
- **ModuleNotFoundError: jwt / argon2:** rebuild with `docker compose up --build`.
- **"Cannot find package react-router-dom" in the web container:** run `docker compose up --build -V web`.
- **No email arrives:** check `docker compose logs worker`.
- **429 Too many attempts:** wait, or in development run `docker compose exec redis redis-cli flushdb` (also empties the job queue).
- **Port already in use (5432, 6379, 8000, 5173):** stop the other program or change the left-hand port in `docker-compose.yml`.
- **`migrate` fails on password:** the volume keeps the first password. `docker compose down -v` resets it and deletes local data.
- **`tables already exist` during migration:** the database was filled by something other than Alembic. Reset it as above.
- **Page does not reload on save (Windows):** keep the project inside the WSL filesystem.
- **New npm package not found in the container:** run `docker compose up --build -V web`.
