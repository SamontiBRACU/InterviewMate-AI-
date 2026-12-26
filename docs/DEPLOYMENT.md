# Deployment

These steps have not been run against the real services. Free limits change, so check them as you go.

## A. Free-tier demo: Vercel + Render + Neon + Cloudflare R2 + Brevo

1. **GitHub:** push the project with `render.yaml` at the repository root.
2. **Neon:** create a project and copy the **direct** (not pooled) connection string.
3. **Cloudflare R2:** create a private bucket and an S3 API token. Add a lifecycle rule deleting objects after 31 days
   as a backstop. R2 may ask for a payment method.
4. **Brevo:** verify a sender address and create an API key. Render's free services block SMTP ports 25, 465 and 587,
   so the demo sends email over HTTPS.
5. **Render:** New > Blueprint, pick the repository and fill in the values it asks for:
   - `DATABASE_URL` from Neon
   - `APP_URL`, your Vercel address (set it after step 6, then redeploy)
   - `MAIL_FROM` as `InterviewMate AI <your-verified-sender>`, and `BREVO_API_KEY`
   - `S3_ENDPOINT` (`https://<account-id>.r2.cloudflarestorage.com`), `S3_BUCKET`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`
   - `GEMINI_API_KEY`, `GROQ_API_KEY`
6. **Vercel:** edit `frontend/vercel.json` and replace `YOUR-API.onrender.com`, commit, then import the repository with
   **Root Directory** `frontend`.
7. **First admin:** register on the site, then from your computer (free Render services have no shell):

       cd backend
       DATABASE_URL="<neon string>" JWT_SECRET="any-32-characters-or-more-for-this-script" \
         python -m scripts.create_admin you@example.com

8. **Rate limits:** set `LOG_LEVEL=DEBUG` once, make a login attempt and read `x-forwarded-for has N entries` in the
   Render log. Set `TRUSTED_PROXY_HOPS=N`, then set the log level back. Until then all visitors may share one limit.
   The Render address can also be reached directly, with fewer proxies, so a determined caller could forge the address;
   the per-email limits still apply.

**Expect:** the API sleeps when idle and takes about a minute to wake. Queued jobs and rate-limit counts are lost when
it restarts (failed items can be retried). The hourly audio clean-up only runs while awake, so it also runs at start.

## B. One server with Docker

    cp .env.prod.example .env.prod     # fill in every value
    docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build

The site listens on `127.0.0.1:8080`. Put an HTTPS proxy (Caddy, or nginx with a certificate) in front: the login
cookie is only sent over HTTPS. With that extra proxy, make nginx pass on the real client address
(`set_real_ip_from` and `real_ip_header X-Forwarded-For`), or all visitors share one rate limit.

## Migrations, updates, backups
- Migrations run automatically (`migrate` service, or `start-demo.sh`). By hand: `alembic upgrade head`.
- Update: pull, then rebuild. Back up first: `docker compose -f docker-compose.prod.yml exec db pg_dump -U interviewmate interviewmate > backup.sql`
