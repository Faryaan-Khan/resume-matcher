"""
config.py
---------
Central place for every "knob" in the app. Keeping these here (instead of
scattered through the code) means you can tune behavior — weights, which
model, which backend — by editing ONE file.
"""

# ---------------------------------------------------------------------------
# SCORING WEIGHTS
# ---------------------------------------------------------------------------
# The three sub-scores get blended into one overall match %.
# These weights decide how much each signal counts. They MUST sum to 1.0.
# Starting point per the plan: skills 40% / semantic 40% / keyword 20%.
# We'll sanity-check these against the sample files and adjust if needed.
WEIGHT_SKILLS = 0.40      # how many required skills the resume covers
WEIGHT_SEMANTIC = 0.40    # meaning-level similarity (embeddings)
WEIGHT_KEYWORD = 0.20     # shared important vocabulary (TF-IDF)

# A tiny safety check: if these ever stop summing to 1.0, the app should
# complain loudly rather than silently produce weird scores.
_total = WEIGHT_SKILLS + WEIGHT_SEMANTIC + WEIGHT_KEYWORD
assert abs(_total - 1.0) < 1e-9, f"Scoring weights must sum to 1.0 (got {_total})"

# ---------------------------------------------------------------------------
# SEMANTIC SIMILARITY BACKEND  (the swappable Path A / Path B switch)
# ---------------------------------------------------------------------------
# "local" = Path B  -> sentence-transformers running on this machine
# "openai" = Path A -> OpenAI embeddings API (deploy-safe fallback)
# Changing THIS ONE LINE swaps the whole semantic backend.
SEMANTIC_BACKEND = "openai"  # "local" (Path B) or "openai" (Path A)

# Path B: the local embedding model. Small (~80 MB) and fits in memory.
LOCAL_EMBED_MODEL = "all-MiniLM-L6-v2"

# Path A: the OpenAI embedding model (cheap, deploy-friendly).
OPENAI_EMBED_MODEL = "text-embedding-3-small"

# ---------------------------------------------------------------------------
# LLM MODEL (used later in Phase 3 for suggestions + cover letter)
# ---------------------------------------------------------------------------
# Per the plan: a current, cheap model — NOT legacy GPT-4o.
# One constant so it's trivial to change everywhere.
LLM_MODEL = "gpt-4o-mini"

# ---------------------------------------------------------------------------
# FILE PATHS
# ---------------------------------------------------------------------------
SKILLS_FILE = "data/skills.txt"   # curated skills dictionary
