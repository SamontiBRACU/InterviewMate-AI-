"""Import every model so Base.metadata is complete for Alembic and tests."""
from app.db.base import Base
from app.models.interview import Interview, InterviewQuestion, InterviewSession, Question, UserAnswer
from app.models.media import AudioRecording, Transcription
from app.models.practice import ExerciseAttempt, LearningProgress, PracticeExercise, UserRecommendation
from app.models.report import EvaluationReport, EvaluationScore, GrammarError, VocabularyRecord
from app.models.system import AIRequestLog, FeedbackItem
from app.models.user import AuthToken, User, UserProfile
