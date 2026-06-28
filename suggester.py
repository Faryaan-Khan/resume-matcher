"""
suggester.py
------------
LLM-powered features for the Resume / Job Matcher:

  1. generate_suggestions()  -> specific, actionable resume improvements,
                                grounded in the real gap list from matcher.py.
  2. generate_cover_letter() -> a tailored draft cover letter (bonus).

Design notes (the three things that keep this maintainable):
- ONE place to get the API key (get_api_key), with a fallback chain that
  works locally (.env) AND on Streamlit Cloud (st.secrets), and also accepts
  a "bring-your-own-key" (BYOK) value pasted into the sidebar.
- ONE place that actually calls OpenAI (_call_llm), so every failure mode
  (bad key, rate limit, no internet) is caught in a single spot and turned
  into a friendly message. An API error NEVER crashes the app.
- Every public function returns an LLMResult object (ok / message / payload),
  mirroring the ParseResult pattern from parser.py so the rest of the app
  always checks results the same way.
"""

from dataclasses import dataclass, field
import os
import re

import openai                 # the package -> gives us the exception classes
from openai import OpenAI     # the client object we actually call
from dotenv import load_dotenv

import config

# Read a local .env file (if one exists) into environment variables, so that
# os.getenv("OPENAI_API_KEY") works during local development. On Streamlit
# Cloud there is no .env -- there we fall back to st.secrets (see get_api_key).
load_dotenv()


# ---------------------------------------------------------------------------
# Result object (consistent with parser.ParseResult)
# ---------------------------------------------------------------------------
@dataclass
class LLMResult:
    ok: bool                                          # True if the model replied
    message: str = ""                                 # friendly error when ok is False
    suggestions: list = field(default_factory=list)   # filled by generate_suggestions
    cover_letter: str = ""                            # filled by generate_cover_letter

    # Lets you write `if result:` instead of `if result.ok:`
    def __bool__(self) -> bool:
        return self.ok


# ---------------------------------------------------------------------------
# API key loading:  BYOK  ->  st.secrets  ->  .env   (works locally AND cloud)
# ---------------------------------------------------------------------------
def get_api_key(byok_key: str = None) -> str:
    """Return an OpenAI API key from the first source that has one.

    Priority order:
      1. byok_key   -> the key the user pasted into the sidebar (BYOK). Highest
                       priority so the PUBLIC app spends the user's money, not
                       yours.
      2. st.secrets -> how secrets work on Streamlit Cloud.
      3. .env / env -> how secrets work locally (loaded above by load_dotenv).

    Returns "" if nothing is found, so callers can show a friendly prompt
    instead of blowing up.
    """
    # 1. Explicit BYOK value from the UI.
    if byok_key and byok_key.strip():
        return byok_key.strip()

    # 2. Streamlit Cloud secrets. Reading st.secrets can raise when there is no
    #    secrets file (e.g. a plain `python test_suggester.py` run), so guard it.
    try:
        import streamlit as st
        if "OPENAI_API_KEY" in st.secrets:
            return str(st.secrets["OPENAI_API_KEY"]).strip()
    except Exception:
        pass

    # 3. Local .env / environment variable.
    return (os.getenv("OPENAI_API_KEY") or "").strip()


def has_api_key(byok_key: str = None) -> bool:
    """Convenience for the UI: is a usable key available from any source?"""
    return bool(get_api_key(byok_key))


# ---------------------------------------------------------------------------
# The single place that talks to OpenAI  (all error handling lives here)
# ---------------------------------------------------------------------------
def _friendly_error(exc: Exception) -> str:
    """Turn an OpenAI/network exception into a calm, human-readable message."""
    if isinstance(exc, openai.AuthenticationError):
        return ("That OpenAI API key was rejected. Check you pasted the whole "
                "key (it starts with 'sk-') and that it is still active.")
    if isinstance(exc, openai.RateLimitError):
        return ("OpenAI is rate-limiting you, or the account is out of credit. "
                "Wait a moment and retry, or check your OpenAI billing.")
    if isinstance(exc, openai.APIConnectionError):
        return ("Couldn't reach OpenAI -- usually a network/internet issue. "
                "Check your connection and try again.")
    if isinstance(exc, openai.BadRequestError):
        return ("OpenAI rejected the request (the input may be too long). "
                "Try a shorter resume or job description.")
    if isinstance(exc, openai.APIError):
        return "OpenAI had a temporary problem. Please try again in a moment."
    # Anything we did not anticipate -- still no crash.
    return f"Unexpected problem contacting OpenAI ({type(exc).__name__})."


def _call_llm(messages: list, byok_key: str = None, temperature: float = 0.4) -> tuple:
    """Send a chat request to OpenAI. Returns (ok, text_or_error_message).

    This is the ONLY function that calls the API, so every failure mode is
    caught here once and converted into a friendly message.
    """
    key = get_api_key(byok_key)
    if not key:
        return False, ("No OpenAI API key found. Paste your key in the sidebar, "
                       "or add OPENAI_API_KEY to your .env file for local runs.")

    try:
        client = OpenAI(api_key=key)
        response = client.chat.completions.create(
            model=config.LLM_MODEL,        # one constant, set in config.py
            messages=messages,
            temperature=temperature,
        )
        return True, (response.choices[0].message.content or "").strip()
    except Exception as exc:               # catch EVERYTHING -> never crash
        return False, _friendly_error(exc)


# ---------------------------------------------------------------------------
# Keep inputs to a sane size (controls cost AND avoids context-length errors)
# ---------------------------------------------------------------------------
MAX_INPUT_CHARS = 6000   # plenty for a resume or JD; trims pathological inputs


def _trim(text: str, limit: int = MAX_INPUT_CHARS) -> str:
    text = (text or "").strip()
    return text if len(text) <= limit else text[:limit] + " ...[truncated]"


# ---------------------------------------------------------------------------
# FEATURE 1: Resume improvement suggestions (grounded in the gap list)
# ---------------------------------------------------------------------------
def generate_suggestions(resume_text, jd_text, missing_skills=None, byok_key=None) -> LLMResult:
    """Ask the LLM for specific, actionable resume improvements.

    We feed it the resume, the job description, AND the missing-skills list
    from the matcher, then ask for plain bullet lines that are easy to parse.
    """
    missing_skills = missing_skills or []
    gap_text = ", ".join(missing_skills) if missing_skills else "(none detected)"

    system = (
        "You are a concise, practical career coach. You give specific, honest "
        "resume feedback. You never invent experience the candidate doesn't "
        "have; instead you suggest how to surface real, relevant experience."
    )
    user = (
        "Improve this resume for the target job. Focus especially on the "
        "MISSING SKILLS gap list.\n\n"
        f"=== TARGET JOB DESCRIPTION ===\n{_trim(jd_text)}\n\n"
        f"=== CANDIDATE RESUME ===\n{_trim(resume_text)}\n\n"
        f"=== MISSING SKILLS (gaps) ===\n{gap_text}\n\n"
        "Give 5-7 concrete, actionable improvements. Each must be a single line "
        "starting with '- '. No intro, no numbering, no closing remarks. Where a "
        "missing skill is genuinely relevant, say exactly how to address it (add "
        "it, reword a bullet to show it, or flag a real gap to close)."
    )

    ok, text = _call_llm(
        [{"role": "system", "content": system},
         {"role": "user", "content": user}],
        byok_key=byok_key,
        temperature=0.4,
    )
    if not ok:
        return LLMResult(ok=False, message=text)

    bullets = _parse_bullets(text)
    if not bullets:
        # Model replied but not as bullets -- show the raw text as one item
        # rather than returning an empty (confusing) list.
        bullets = [text]
    return LLMResult(ok=True, suggestions=bullets)


def _parse_bullets(text: str) -> list:
    """Turn the model's reply into a clean list of bullet strings.

    Strips a leading marker from each line: '-', '*', '•', or '1.' / '2)'
    numbering, so the UI gets plain sentences it can render however it likes.
    """
    bullets = []
    for line in (text or "").splitlines():
        line = line.strip()
        if not line:
            continue
        line = re.sub(r"^\s*(?:[-*\u2022]|\d+[.)])\s*", "", line)
        if line:
            bullets.append(line)
    return bullets


# ---------------------------------------------------------------------------
# FEATURE 2 (bonus): Cover letter generator
# ---------------------------------------------------------------------------
def generate_cover_letter(resume_text, jd_text, applicant_name=None, byok_key=None) -> LLMResult:
    """Draft a short, tailored cover letter from the resume + JD."""
    if applicant_name:
        name_line = (
            f"IMPORTANT: Sign the letter with EXACTLY this name: {applicant_name}. "
            f"Use it verbatim even if it differs from any name in the resume, and "
            f"do not correct, replace, or comment on it. "
        )
    else:
        name_line = ""

    system = (
        "You write clear, professional cover letters in a warm but concise "
        "tone. You only use facts present in the candidate's resume -- you "
        "never fabricate employers, titles, or skills."
    )
    user = (
        f"{name_line}Write a tailored cover letter (about 250-320 words, 3-4 "
        "short paragraphs) for this job, drawing on the resume. Connect the "
        "candidate's real experience to the role's needs. Plain text only; "
        "avoid placeholders like [Company] unless the info is truly missing.\n\n"
        f"=== TARGET JOB DESCRIPTION ===\n{_trim(jd_text)}\n\n"
        f"=== CANDIDATE RESUME ===\n{_trim(resume_text)}"
    )

    ok, text = _call_llm(
        [{"role": "system", "content": system},
         {"role": "user", "content": user}],
        byok_key=byok_key,
        temperature=0.6,
    )
    if not ok:
        return LLMResult(ok=False, message=text)
    return LLMResult(ok=True, cover_letter=text)