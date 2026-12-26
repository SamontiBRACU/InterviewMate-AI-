from enum import StrEnum


class Role(StrEnum):
    LEARNER = "learner"
    ADMIN = "admin"


class TokenType(StrEnum):
    REFRESH = "refresh"
    VERIFY_EMAIL = "verify_email"
    RESET_PASSWORD = "reset_password"


class Language(StrEnum):
    EN = "en"
    BN = "bn"


class Level(StrEnum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"


class Category(StrEnum):
    HR = "hr"
    TECHNICAL = "technical"
    BEHAVIORAL = "behavioral"
    COMMUNICATION = "communication"
    ACADEMIC = "academic"
    ADMISSION = "admission"


class SessionStatus(StrEnum):
    IN_PROGRESS = "in_progress"
    PAUSED = "paused"
    EVALUATING = "evaluating"
    COMPLETED = "completed"
    FAILED = "failed"
    ABANDONED = "abandoned"


class AnswerMode(StrEnum):
    VOICE = "voice"
    TEXT = "text"


class ProcessingStatus(StrEnum):
    DRAFT = "draft"
    QUEUED = "queued"
    PROCESSING = "processing"
    DONE = "done"
    FAILED = "failed"


class Dimension(StrEnum):
    RELEVANCE = "relevance"
    KNOWLEDGE = "knowledge"
    COMPLETENESS = "completeness"
    GRAMMAR = "grammar"
    FLUENCY = "fluency"
    VOCABULARY = "vocabulary"
    PRONUNCIATION = "pronunciation"


class ScoreSource(StrEnum):
    MEASURED = "measured"
    LLM_RUBRIC = "llm_rubric"
    COMBINED = "combined"


class ExerciseType(StrEnum):
    READ_ALOUD = "read_aloud"
    REPETITION = "repetition"
    MINIMAL_PAIR = "minimal_pair"
    PHONEME = "phoneme"
    WORD_STRESS = "word_stress"
    VOCABULARY = "vocabulary"
    GRAMMAR = "grammar"
    LISTEN_SPEAK = "listen_speak"


class ItemStatus(StrEnum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    DONE = "done"
