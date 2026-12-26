# Architecture

## System
```mermaid
flowchart LR
  B[Browser: React] -->|/api over HTTPS| P[nginx or Vercel rewrite]
  P --> A[FastAPI]
  A --> DB[(PostgreSQL)]
  A --> R[(Redis: queue, rate limits)]
  A --> S[(Audio: disk or S3)]
  R --> W[Celery worker + beat]
  W --> DB
  W --> S
  W --> STT[Groq Whisper]
  W --> LLM[Gemini]
  W --> M[SMTP or Brevo]
  A --> LLM
```
The API calls Gemini directly only to generate questions.

## A voice answer
```mermaid
sequenceDiagram
  participant B as Browser
  participant A as API
  participant W as Worker
  B->>A: upload recording
  B->>A: submit
  A->>W: queue transcription
  A-->>B: next question
  W->>W: FFmpeg, speech-to-text
  W->>W: metrics, then AI rating if consented
  loop every 2 s while pending
    B->>A: read session
  end
```

## Backend modules (`backend/app`)
| Module | Does |
|---|---|
| auth, users | Sign-up, tokens, profile, consent, deletion |
| questions, interviews, llm | Question choice and interview flow |
| audio, speech | Upload checks, storage, transcription |
| analysis, evaluation | Metrics, AI ratings, reports |
| practice, learning, analytics | Exercises, weekly plan, dashboard |
| admin, feedback, notifications | Administration, issues, email |

The column-level data model is in [er-diagram.md](er-diagram.md).
