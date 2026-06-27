"""
matcher.py
----------
The matching engine. Builds three independent "signals" and blends them.

Built up across Phase 2:
  PIECE 1 (now): skill coverage + gap analysis   <-- you are here
  PIECE 2: keyword overlap (TF-IDF)
  PIECE 3: semantic similarity (Path B local / Path A stub)
  PIECE 4: blend into one overall score
"""

import re
import config
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


# ---------------------------------------------------------------------------
# Loading the curated skills dictionary
# ---------------------------------------------------------------------------
def load_skills(path: str = None) -> list:
    """Read data/skills.txt into a list of skill strings.

    Skips blank lines and comment lines (those starting with '#').
    Returns skills in their original casing (nice for display).
    """
    path = path or config.SKILLS_FILE
    skills = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            skills.append(line)
    return skills


# ---------------------------------------------------------------------------
# Finding which skills appear in a piece of text
# ---------------------------------------------------------------------------
def _skill_pattern(skill: str) -> re.Pattern:
    r"""Build a regex that finds `skill` as a whole token inside text.

    Why not just `skill in text`? Naive substring matching is wrong:
      - "R" would match the 'r' inside thousands of words
      - "Java" would match inside "JavaScript"
      - "Go" would match inside "going"
    So we require the skill NOT to be glued to other letters/digits.

    Pieces of the pattern:
      (?<!\w)  -> not preceded by a word char (letter/digit/underscore)
      <skill>  -> the skill itself, regex-escaped so "C++", "C#", "CI/CD",
                  "Node.js" are matched literally, not as regex symbols
      s?       -> allow an optional trailing 's', so "REST API" also matches
                  "REST APIs" (handles simple plurals)
      (?!\w)   -> not followed by a word char
    We match on lowercased text, so it's case-insensitive.
    """
    escaped = re.escape(skill.lower())
    return re.compile(r"(?<!\w)" + escaped + r"s?(?!\w)")


def find_skills_in_text(text: str, skills: list) -> set:
    """Return the set of skills (canonical names) that appear in `text`."""
    text_lower = (text or "").lower()
    found = set()
    for skill in skills:
        if _skill_pattern(skill).search(text_lower):
            found.add(skill)
    return found


# ---------------------------------------------------------------------------
# SIGNAL 1: Skill coverage + gap analysis
# ---------------------------------------------------------------------------
def skill_coverage(resume_text: str, jd_text: str, skills: list = None) -> dict:
    """Measure how many of the JOB'S skills the RESUME actually covers.

    Logic:
      1. Find skills the job description asks for (jd_skills).
      2. Find skills the resume mentions (resume_skills).
      3. matched = in BOTH  (good); missing = in job but NOT resume (gaps).
      4. coverage score = matched / jd_skills   (0.0 to 1.0)

    Returns a dict with the score AND the supporting lists, so the UI can
    show the breakdown — never a black box.
    """
    if skills is None:
        skills = load_skills()

    jd_skills = find_skills_in_text(jd_text, skills)
    resume_skills = find_skills_in_text(resume_text, skills)

    matched = jd_skills & resume_skills      # set intersection (in both)
    missing = jd_skills - resume_skills      # set difference (job has, resume lacks)

    if jd_skills:
        score = len(matched) / len(jd_skills)
    else:
        # Job description had no recognized skills — can't score coverage
        # meaningfully. Report 0 now; we'll handle this edge in the blend step.
        score = 0.0

    return {
        "score": score,                          # 0.0 - 1.0
        "matched_skills": sorted(matched),       # in resume AND job
        "missing_skills": sorted(missing),       # the gaps to improve
        "jd_skills": sorted(jd_skills),          # everything the job asked for
        "jd_skill_count": len(jd_skills),        # to detect the "no skills" case
    }

# ---------------------------------------------------------------------------
# SIGNAL 2: Keyword overlap (TF-IDF + cosine similarity)
# ---------------------------------------------------------------------------
def keyword_overlap(resume_text: str, jd_text: str) -> dict:
    """Measure shared *important* vocabulary between resume and JD.

    How it works:
      1. TfidfVectorizer turns both texts into vectors where each word is
         weighted by TF-IDF (frequent-here AND rare-overall words score high;
         common filler words score low). `stop_words="english"` drops words
         like "the", "and", "of" automatically.
      2. cosine_similarity measures the angle between the two vectors:
         1.0 = identical emphasis, 0.0 = no shared important words.

    This is a SUPPORTING signal (literal words only, no meaning), which is
    why it gets the smallest weight in the blend. Returns a score 0.0-1.0.
    """
    # Guard against empty input (avoids a scikit-learn error on blank text).
    if not resume_text.strip() or not jd_text.strip():
        return {"score": 0.0}

    vectorizer = TfidfVectorizer(stop_words="english", lowercase=True)
    matrix = vectorizer.fit_transform([resume_text, jd_text])

    # matrix[0] = resume vector, matrix[1] = JD vector
    similarity = float(cosine_similarity(matrix[0], matrix[1])[0][0])

    # Clamp into [0, 1] just to be safe against tiny float rounding.
    return {"score": max(0.0, min(1.0, similarity))}

    # ---------------------------------------------------------------------------
# SIGNAL 3: Semantic similarity (SWAPPABLE: Path B local / Path A OpenAI)
# ---------------------------------------------------------------------------
# This is the meaning-level match. ONE public function, semantic_similarity(),
# routes to whichever backend config.SEMANTIC_BACKEND selects. Swapping
# Path B <-> Path A is a one-line change in config.py — nothing else moves.

# We cache the loaded model in a module-level variable so it loads only ONCE,
# not on every call (loading is slow — several seconds). In Phase 4, Streamlit's
# @st.cache_resource will do this caching at the app level too.
_local_model = None


def _get_local_model():
    """Load the sentence-transformers model once and reuse it (Path B)."""
    global _local_model
    if _local_model is None:
        # Imported lazily (inside the function) so the app doesn't pay the
        # cost of importing PyTorch unless Path B is actually used.
        from sentence_transformers import SentenceTransformer
        _local_model = SentenceTransformer(config.LOCAL_EMBED_MODEL)
    return _local_model


def _semantic_local(resume_text: str, jd_text: str) -> float:
    """PATH B: embed both texts with a LOCAL model and cosine-compare them."""
    model = _get_local_model()
    # encode() turns each text into a meaning-vector (a list of ~384 numbers).
    embeddings = model.encode([resume_text, jd_text])
    return float(cosine_similarity([embeddings[0]], [embeddings[1]])[0][0])


def _semantic_openai(resume_text: str, jd_text: str) -> float:
    """PATH A: embed via the OpenAI API. Stubbed until we wire up the key."""
    # We finish this in Phase 3/5, when the OpenAI key enters the app.
    # For now it raises clearly if someone flips the switch early.
    raise NotImplementedError("Path A (OpenAI embeddings) not wired up yet.")


def semantic_similarity(resume_text: str, jd_text: str) -> dict:
    """Meaning-level match between resume and JD. Returns a score 0.0-1.0.

    This is the ONLY semantic function the rest of the app calls. It routes
    to the backend chosen in config.SEMANTIC_BACKEND:
        "local"  -> Path B (sentence-transformers, runs on this machine)
        "openai" -> Path A (OpenAI embeddings API)  [stub for now]
    """
    if not resume_text.strip() or not jd_text.strip():
        return {"score": 0.0}

    if config.SEMANTIC_BACKEND == "local":
        sim = _semantic_local(resume_text, jd_text)
    elif config.SEMANTIC_BACKEND == "openai":
        sim = _semantic_openai(resume_text, jd_text)
    else:
        raise ValueError(f"Unknown SEMANTIC_BACKEND: {config.SEMANTIC_BACKEND}")

    return {"score": max(0.0, min(1.0, sim))}

# ---------------------------------------------------------------------------
# BLEND: combine the three signals into one overall match score
# ---------------------------------------------------------------------------
def match_resume_to_jd(resume_text: str, jd_text: str, skills: list = None) -> dict:
    """Run all three signals and blend them into one overall match score.

    This is the SINGLE function the UI (Phase 4) calls. It returns everything
    needed to render the result: the blended overall %, all three sub-scores,
    and the matched/missing skill lists.

    Blend weights come from config.py (skills 40 / semantic 40 / keyword 20).

    Edge case handled: if the JD has NO recognized skills, the skill signal
    would be a meaningless 0% that unfairly tanks the blend. So in that case
    we DROP the skill signal and re-weight semantic + keyword to still sum to 1.
    """
    if skills is None:
        skills = load_skills()

    cov = skill_coverage(resume_text, jd_text, skills)
    kw = keyword_overlap(resume_text, jd_text)
    sem = semantic_similarity(resume_text, jd_text)

    w_sk = config.WEIGHT_SKILLS
    w_se = config.WEIGHT_SEMANTIC
    w_kw = config.WEIGHT_KEYWORD

    if cov["jd_skill_count"] == 0:
        # No skills found in the JD — score on semantic + keyword only,
        # re-normalized so the two remaining weights still sum to 1.0.
        total = w_se + w_kw
        overall = (sem["score"] * w_se + kw["score"] * w_kw) / total
        skills_applicable = False
    else:
        overall = (
            cov["score"] * w_sk
            + sem["score"] * w_se
            + kw["score"] * w_kw
        )
        skills_applicable = True

    return {
        "overall": max(0.0, min(1.0, overall)),   # blended 0.0-1.0
        # --- the three sub-scores (always shown, for explainability) ---
        "skill_score": cov["score"],
        "semantic_score": sem["score"],
        "keyword_score": kw["score"],
        "skills_applicable": skills_applicable,    # False if JD had no skills
        # --- supporting detail for the UI ---
        "matched_skills": cov["matched_skills"],
        "missing_skills": cov["missing_skills"],   # the gap list
        "jd_skills": cov["jd_skills"],
    }