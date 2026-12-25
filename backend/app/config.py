"""Every tuning number in SETU, in one place."""

# Learner model
CORRECT_STEP = 0.15  # added after a correct answer
WRONG_STEP = 0.20  # subtracted after a wrong answer
STRONG_AFTER = 3  # answers on a term before its score counts as "strong"
WEAK_SUBJECT = 0.4  # subject_score below this -> the sentence's Explain button glows
DEFAULT_SCORE = 0.3  # starting subject and english score for every term
NO_TERM_LEVEL = 4  # target level for a sentence with no glossary terms

# All numbers here mirror the frontend's src/lib/learner.ts. Change both together.

# English score of the weakest term -> target level.
# Only levels 2, 4, 5 and 6 are targets (the higher level inside each band);
# levels 1 and 3 are reached only by one-step moves or by tapping "easier".
L6_ABOVE = 0.85  # english_score > this AND english_attempts >= STRONG_AFTER -> L6
L5_ABOVE = 0.60  # english_score > this -> L5
L4_FROM = 0.30  # english_score >= this -> L4, else L2

# Placement quiz: every term starts at DEFAULT_SCORE, then each placement
# answer is applied to its term_id like a normal answer.

# English independence: a sentence read at this level or above counts as "in English"
INDEPENDENCE_MIN_LEVEL = 5

# Gamification
XP_CORRECT = 10

# Content
DEFAULT_CHAPTER = "phy11_laws_of_motion"

# ---- GenAI (Gemini) -------------------------------------------------------------
import os as _os

# Tried in order; the first model that answers wins. Override with GEMINI_MODELS.
GEMINI_MODELS = [
    m.strip() for m in _os.environ.get("GEMINI_MODELS", "gemini-3.5-flash-lite,gemini-3.6-flash").split(",") if m.strip()
]
AI_TIMEOUT_S = float(_os.environ.get("AI_TIMEOUT_S", "20"))  # explain / write
SCAN_TIMEOUT_S = float(_os.environ.get("SCAN_TIMEOUT_S", "40"))  # each scan step
AI_TEMPERATURE = 0.2

# Abuse / quota protection for the Gemini endpoints, per student
AI_CALLS_PER_MINUTE = int(_os.environ.get("AI_CALLS_PER_MINUTE", "12"))
MAX_IMAGE_BYTES = 8 * 1024 * 1024
MAX_ANSWER_CHARS = 2000

# Comma-separated origins allowed by CORS, e.g. https://setu.vercel.app ("*" = any)
ALLOWED_ORIGINS = [o.strip() for o in _os.environ.get("ALLOWED_ORIGINS", "*").split(",") if o.strip()]

# Streak days are counted in Indian time
STREAK_TZ = "Asia/Kolkata"
