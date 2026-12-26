# Test report (26 December 2026)

Run on Ubuntu 24 with Python 3.12, PostgreSQL 16, Redis, Node 22 and Chromium.

| Suite | Result |
|---|---|
| Backend (pytest) | 86 passed; 93% line coverage |
| Frontend (Vitest) | 9 passed |
| Browser (Playwright) | 7 passed against a production-style build (nginx, security headers, demo start script) |
| Lint (ruff), type check and build | passed |
| Dependency audits (pip-audit, npm audit) | no known vulnerabilities |
| Memory of demo API plus worker when idle | about 220 MB (proportional set size) |

## Reproduce

    docker compose up -d --build
    docker compose exec db createdb -U interviewmate interviewmate_test
    cd backend && pip install -r requirements-dev.txt
    TEST_DATABASE_URL=postgresql+psycopg://interviewmate:devpassword@localhost:5432/interviewmate_test \
      pytest --cov=app
    cd ../frontend && npm ci && npm test && npx playwright install chromium && npm run e2e

FFmpeg is needed for the backend tests. The voice browser test is skipped unless a fake speech server is used (README).

## Not tested
- Any Docker image or Compose file, the CI workflow, and the Render, Vercel, Neon, R2 or Brevo setup.
- Real Gemini and Groq calls, so AI feedback quality and transcript accuracy are unverified.
- Firefox, Safari and mobile browsers.
- Response-time targets, load, accessibility audit and penetration testing.
