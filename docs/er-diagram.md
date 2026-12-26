# Entity relationship diagram

```mermaid
erDiagram
    practice_exercises {
        enum exercise_type
        enum level
        string title
        jsonb content
        text explanation_bn
        boolean is_active
        uuid id PK
        datetime created_at
        datetime updated_at
    }
    users {
        string email
        string password_hash
        string full_name
        enum role
        datetime email_verified_at
        boolean is_active
        integer daily_ai_limit
        uuid id PK
        datetime created_at
        datetime updated_at
    }
    ai_request_logs {
        uuid user_id FK
        string operation
        string provider
        string model
        integer latency_ms
        integer input_units
        integer output_units
        boolean succeeded
        string error_code
        uuid id PK
        datetime created_at
        datetime updated_at
    }
    auth_tokens {
        uuid user_id FK
        enum token_type
        string token_hash
        uuid family_id
        datetime expires_at
        datetime used_at
        datetime revoked_at
        uuid id PK
        datetime created_at
        datetime updated_at
    }
    exercise_attempts {
        uuid user_id FK
        uuid exercise_id FK
        enum status
        text response_text
        jsonb result
        numeric score
        uuid id PK
        datetime created_at
        datetime updated_at
    }
    feedback_items {
        uuid user_id FK
        string subject
        text message
        enum status
        text admin_note
        uuid id PK
        datetime created_at
        datetime updated_at
    }
    interviews {
        uuid user_id FK
        string job_position
        string industry
        string experience_level
        enum difficulty
        integer duration_minutes
        enum language
        enum category
        uuid id PK
        datetime created_at
        datetime updated_at
    }
    questions {
        text text
        enum category
        enum difficulty
        enum language
        string job_role
        jsonb expected_points
        boolean is_active
        uuid created_by FK
        uuid id PK
        datetime created_at
        datetime updated_at
    }
    user_profiles {
        uuid user_id FK
        string target_role
        enum level
        enum explanation_language
        datetime recording_consent_at
        integer audio_retention_days
        uuid id PK
        datetime created_at
        datetime updated_at
    }
    user_recommendations {
        uuid user_id FK
        uuid exercise_id FK
        date week_start
        text reason
        enum status
        uuid id PK
        datetime created_at
        datetime updated_at
    }
    vocabulary_records {
        uuid user_id FK
        string word
        string suggestion
        integer times_seen
        uuid id PK
        datetime created_at
        datetime updated_at
    }
    interview_sessions {
        uuid interview_id FK
        uuid user_id FK
        enum status
        string rubric_version
        datetime started_at
        datetime finished_at
        uuid id PK
        datetime created_at
        datetime updated_at
    }
    interview_questions {
        uuid session_id FK
        uuid question_id FK
        uuid parent_id FK
        integer position
        text text
        jsonb expected_points
        uuid id PK
        datetime created_at
        datetime updated_at
    }
    learning_progress {
        uuid user_id FK
        uuid session_id FK
        string metric
        numeric value
        date measured_on
        string rubric_version
        enum category
        enum difficulty
        uuid id PK
        datetime created_at
        datetime updated_at
    }
    user_answers {
        uuid interview_question_id FK
        enum mode
        text text
        enum status
        string error_message
        datetime submitted_at
        uuid id PK
        datetime created_at
        datetime updated_at
    }
    audio_recordings {
        uuid answer_id FK
        uuid attempt_id FK
        string storage_key
        string mime_type
        integer size_bytes
        integer duration_ms
        boolean is_final
        datetime delete_after
        datetime deleted_at
        uuid id PK
        datetime created_at
        datetime updated_at
    }
    evaluation_reports {
        uuid session_id FK
        uuid answer_id FK
        string rubric_version
        numeric overall_score
        jsonb feedback
        uuid id PK
        datetime created_at
        datetime updated_at
    }
    grammar_errors {
        uuid answer_id FK
        uuid user_id FK
        string error_type
        text original
        text correction
        text explanation
        uuid id PK
        datetime created_at
        datetime updated_at
    }
    evaluation_scores {
        uuid report_id FK
        enum dimension
        numeric score
        numeric weight
        enum source
        jsonb evidence
        uuid id PK
        datetime created_at
        datetime updated_at
    }
    transcriptions {
        uuid recording_id FK
        text text
        jsonb words
        string provider
        string model
        uuid id PK
        datetime created_at
        datetime updated_at
    }
    users |o--o{ ai_request_logs : "user_id"
    users ||--o{ auth_tokens : "user_id"
    practice_exercises ||--o{ exercise_attempts : "exercise_id"
    users ||--o{ exercise_attempts : "user_id"
    users ||--o{ feedback_items : "user_id"
    users ||--o{ interviews : "user_id"
    users |o--o{ questions : "created_by"
    users ||--o{ user_profiles : "user_id"
    practice_exercises |o--o{ user_recommendations : "exercise_id"
    users ||--o{ user_recommendations : "user_id"
    users ||--o{ vocabulary_records : "user_id"
    interviews ||--o{ interview_sessions : "interview_id"
    users ||--o{ interview_sessions : "user_id"
    interview_questions |o--o{ interview_questions : "parent_id"
    questions |o--o{ interview_questions : "question_id"
    interview_sessions ||--o{ interview_questions : "session_id"
    interview_sessions |o--o{ learning_progress : "session_id"
    users ||--o{ learning_progress : "user_id"
    interview_questions ||--o{ user_answers : "interview_question_id"
    user_answers |o--o{ audio_recordings : "answer_id"
    exercise_attempts |o--o{ audio_recordings : "attempt_id"
    user_answers |o--o{ evaluation_reports : "answer_id"
    interview_sessions |o--o{ evaluation_reports : "session_id"
    user_answers ||--o{ grammar_errors : "answer_id"
    users ||--o{ grammar_errors : "user_id"
    evaluation_reports ||--o{ evaluation_scores : "report_id"
    audio_recordings ||--o{ transcriptions : "recording_id"
```
