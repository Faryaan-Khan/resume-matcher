"""
matcher.py
----------
The matching engine. Three independent signals blended into one score:
  SIGNAL 1: skill coverage + gap analysis
  SIGNAL 2: keyword overlap (TF-IDF)
  SIGNAL 3: semantic similarity (Path B local / Path A OpenAI) — swappable
  BLEND:    combine whichever signals apply, using the weights in config.py
"""

import re
from functools import lru_cache

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

import config


# ===========================================================================
# Loading the curated skills dictionary
# ===========================================================================
def load_skills(path: str = None) -> list:
    """Read data/skills.txt into a list of skill lines ("Name | other name | ...")."""
    path = path or config.SKILLS_FILE
    skills = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            skills.append(line)
    return skills


# ===========================================================================
# Finding which skills appear in a piece of text
# ===========================================================================
# These skills are also ordinary English words, so "we excel at" must not count
# as Excel. They need their capital letter, or to stand alone in a list such as
# "word, excel". The value is what may NOT follow: "Spring 2027" is a date.
AMBIGUOUS = {
    "Go": r"[&-]|\s+(?:to|beyond|above|the|live|out|ahead|further)\b",
    "R": r"\s*[&/]\s*D\b|[-'\u2019]",
    "Excel": r"\s+(?:at|as|within|in\s+(?:a|an|the|your|this|our))\b",
    "Express": (r"\s+(?:interest|your|ideas|yourself|delivery|shipping|checkout|service|lane|written"
                r"|consent)\b"),
    "Spring": r"\s+(?:\d{4}|semester|term|break|intake|internship|season|of|into)\b",
    "React": r"\s+(?:to|quickly|well|calmly|fast)\b",
    "Swift": r"\s+(?:response|action|resolution|delivery|and)\b",
    "Oracle": r"(?!)",
    "Rust": r"(?:-|\s+(?:proof|removal|prevention))",
    "Slack": r"\s+off\b",
    "SEM": r"\s*\d",
    "Node": r"\s+(?:pools?|groups?|failures?|clusters?|names?)\b",
    "Spark": r"\s+(?:joy|ideas|interest|creativity|conversations?)\b",
}

# "Alex R. Tan" is a name, not the language R.
_MIDDLE_INITIAL = re.compile(r"\b([A-Z][a-z]*\.?[ \t]+)R\.(?=[ \t]*[A-Z])")


@lru_cache(maxsize=2048)
def _skill_pattern(skill: str) -> re.Pattern:
    r"""Build a regex that finds a skill, or one of its other names, as a whole token."""
    names = [name.strip() for name in skill.split("|") if name.strip()]
    options = []
    for name in names:
        if name in AMBIGUOUS:
            word, bad = re.escape(name), AMBIGUOUS[name]
            forms = word if len(name) <= 2 else f"{word}|{word.upper()}"
            options.append(rf"(?-i:(?<!&)(?:{forms}))(?!\w|{bad})")
            options.append(rf"(?:^[ \t]*(?:[-*\u2013][ \t]*)?|(?<=[,;/|(:\u2022])[ \t]*)"
                           rf"{word}(?=[ \t]*(?:$|[,;/|)]))")
        else:
            # A space or hyphen in the name also matches a line break, and the
            # other way round: "problem-solving", "machine\nlearning".
            body = r"[\s\-\u2010\u2011]+".join(re.escape(w) for w in re.split(r"[\s\-]+", name))
            # "C++17" and "HTML5" are the skill plus a version.
            options.append(rf"{body}(?:s|\d{{1,2}})?(?!\w)")
    return re.compile(rf"(?<!\w)(?:{'|'.join(options)})", re.IGNORECASE | re.MULTILINE)


# Chinese, Japanese and Korean are written without spaces, also around English
# words, as in "\u7cbe\u901aPython\u548cDocker". A space makes those words stand alone.
_CJK = "\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af"
_CJK_EDGE = re.compile(f"(?<=[{_CJK}])(?=[A-Za-z0-9])|(?<=[A-Za-z0-9+#])(?=[{_CJK}])")


def find_skills_in_text(text: str, skills: list) -> set:
    """Return the set of skills (canonical names) that appear in `text`."""
    text = _MIDDLE_INITIAL.sub(r"\1", _CJK_EDGE.sub(" ", text or ""))
    return {skill.split("|")[0].strip() for skill in skills if _skill_pattern(skill).search(text)}


# ===========================================================================
# SIGNAL 1: Skill coverage + gap analysis
# ===========================================================================
def skill_coverage(resume_text: str, jd_text: str, skills: list = None) -> dict:
    """Measure how many of the JOB'S skills the RESUME actually covers."""
    if skills is None:
        skills = load_skills()

    jd_skills = find_skills_in_text(jd_text, skills)
    resume_skills = find_skills_in_text(resume_text, skills)

    matched = jd_skills & resume_skills
    missing = jd_skills - resume_skills

    score = len(matched) / len(jd_skills) if jd_skills else 0.0

    return {
        "score": score,
        "matched_skills": sorted(matched),
        "missing_skills": sorted(missing),
        "jd_skills": sorted(jd_skills),
        "jd_skill_count": len(jd_skills),
    }


# ===========================================================================
# SIGNAL 2: Keyword overlap (TF-IDF + cosine similarity)
# ===========================================================================
def keyword_overlap(resume_text: str, jd_text: str) -> dict:
    """Measure shared *important* vocabulary between resume and JD."""
    if not resume_text.strip() or not jd_text.strip():
        return {"score": 0.0}

    vectorizer = TfidfVectorizer(stop_words="english", lowercase=True)
    try:
        matrix = vectorizer.fit_transform([resume_text, jd_text])
    except ValueError:
        # Neither text has a single word that counts, for example "to be or not".
        return {"score": 0.0}
    similarity = float(cosine_similarity(matrix[0], matrix[1])[0][0])
    return {"score": max(0.0, min(1.0, similarity))}


# ===========================================================================
# SIGNAL 3: Semantic similarity (SWAPPABLE: Path B local / Path A OpenAI)
# ===========================================================================
# Keep embedding inputs under the model's limit of 8191 tokens. Counting bytes
# rather than letters keeps this safe for Chinese too, which uses more of both.
EMBED_MAX_BYTES = 20_000


def _cap(text: str) -> str:
    text = (text or "").strip()
    return text.encode("utf-8", "ignore")[:EMBED_MAX_BYTES].decode("utf-8", "ignore")


# --- Path B: local sentence-transformers model (loaded once) ---------------
_local_model = None


def _get_local_model():
    """Load the sentence-transformers model once and reuse it (Path B)."""
    global _local_model
    if _local_model is None:
        from sentence_transformers import SentenceTransformer
        _local_model = SentenceTransformer(config.LOCAL_EMBED_MODEL)
    return _local_model


def _semantic_local(resume_text: str, jd_text: str) -> float:
    """PATH B: embed both texts with a LOCAL model and cosine-compare them."""
    model = _get_local_model()
    embeddings = model.encode([resume_text, jd_text])
    return float(cosine_similarity([embeddings[0]], [embeddings[1]])[0][0])


NO_KEY = "no OpenAI key. Add one in the settings, then analyze again"


# --- Path A: OpenAI embeddings (now implemented) ---------------------------
def _semantic_openai(resume_text: str, jd_text: str, byok_key: str = None) -> float:
    """PATH A: embed both texts via the OpenAI API and cosine-compare them.

    Reuses the SAME key loader as the LLM features (BYOK -> st.secrets -> .env),
    so there's still exactly one place keys come from. Raises RuntimeError("no-key")
    when no key is available; the caller turns that into a graceful skip.
    """
    from suggester import get_api_key, make_client  # lazy: only imported when Path A fires

    key = get_api_key(byok_key)
    if not key:
        raise RuntimeError("no-key")

    client = make_client(key)
    # ONE request, TWO inputs -> two vectors back. Cheaper than two calls.
    resp = client.embeddings.create(
        model=config.OPENAI_EMBED_MODEL,
        input=[_cap(resume_text), _cap(jd_text)],
    )
    vec_resume = resp.data[0].embedding
    vec_jd = resp.data[1].embedding
    return float(cosine_similarity([vec_resume], [vec_jd])[0][0])


def semantic_similarity(resume_text: str, jd_text: str, byok_key: str = None) -> dict:
    """Meaning-level match. Returns {"score", "available", "reason"}.

    "available" is False when the signal couldn't be computed (Path A with no
    key, an API hiccup, or — on Path B — a missing local model). The blend step
    then DROPS it and re-weights the rest, so Analyze never crashes over it.
    """
    if not resume_text.strip() or not jd_text.strip():
        return {"score": 0.0, "available": False, "reason": "empty text"}

    try:
        if config.SEMANTIC_BACKEND == "local":
            sim = _semantic_local(resume_text, jd_text)
        elif config.SEMANTIC_BACKEND == "openai":
            sim = _semantic_openai(resume_text, jd_text, byok_key=byok_key)
        else:
            raise ValueError(f"Unknown SEMANTIC_BACKEND: {config.SEMANTIC_BACKEND}")
    except RuntimeError as exc:
        if str(exc) == "no-key":
            return {"score": 0.0, "available": False,
                    "reason": NO_KEY}
        return {"score": 0.0, "available": False, "reason": "semantic unavailable"}
    except Exception as exc:
        # Bad key, no network, model not installed, input too long, etc.
        reason = "semantic unavailable"
        if config.SEMANTIC_BACKEND == "openai":
            from suggester import friendly_error
            reason = friendly_error(exc).rstrip(".")
        return {"score": 0.0, "available": False, "reason": reason}

    sim = max(0.0, min(1.0, sim))
    return {"score": sim, "available": True, "reason": ""}


# ===========================================================================
# BLEND: combine whichever signals apply into one overall match score
# ===========================================================================
def match_resume_to_jd(resume_text: str, jd_text: str,
                       skills: list = None, byok_key: str = None) -> dict:
    """Run all three signals and blend the APPLICABLE ones into one score.

    A signal can be "not applicable":
      - skills:   the JD had no recognized skills
      - semantic: no key / API failure (Path A) or model missing (Path B)
    We blend only the signals that apply, re-normalizing their weights to sum
    to 1.0, so a missing signal never unfairly tanks (or crashes) the score.
    Keyword always applies, so there's always at least one signal.
    """
    if skills is None:
        skills = load_skills()

    cov = skill_coverage(resume_text, jd_text, skills)
    kw = keyword_overlap(resume_text, jd_text)
    sem = semantic_similarity(resume_text, jd_text, byok_key=byok_key)

    skills_applicable = cov["jd_skill_count"] > 0
    semantic_applicable = sem["available"]

    # (score, weight) for each signal that actually applies.
    signals = {"keyword": (kw["score"], config.WEIGHT_KEYWORD)}     # always on
    if skills_applicable:
        signals["skills"] = (cov["score"], config.WEIGHT_SKILLS)
    if semantic_applicable:
        signals["semantic"] = (sem["score"], config.WEIGHT_SEMANTIC)

    # The weights actually used, re-scaled to sum to 1.0. The UI shows these.
    total_weight = sum(w for _, w in signals.values())
    weights = {name: w / total_weight for name, (_, w) in signals.items()}
    overall = sum(s * weights[name] for name, (s, _) in signals.items())

    return {
        "overall": max(0.0, min(1.0, overall)),
        "skill_score": cov["score"],
        "semantic_score": sem["score"],
        "keyword_score": kw["score"],
        "skills_applicable": skills_applicable,
        "semantic_applicable": semantic_applicable,
        "semantic_reason": sem["reason"],
        "weights": weights,
        "matched_skills": cov["matched_skills"],
        "missing_skills": cov["missing_skills"],
        "jd_skills": cov["jd_skills"],
    }
