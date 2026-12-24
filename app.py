"""
app.py
------
The Streamlit UI, styled in the light "Apple glass on neumorphic grey" look.

Same logic as before (parser -> matcher -> suggester, with caching and
session_state). The visual difference is split in two:
  - The header, score card, and skill pills are drawn here as our own HTML,
    so they match the mockup exactly and never break.
  - The native Streamlit widgets (uploader, text boxes, tabs, buttons) get the
    glass look from styles.NATIVE_GLASS_CSS, which is the removable/fragile part.
"""

import hashlib
from html import escape

import streamlit as st

import config
import styles
from matcher import NO_KEY, load_skills, match_resume_to_jd
from parser import MAX_FILE_MB, extract_text
from suggester import check_key, generate_cover_letter, generate_suggestions, has_api_key

st.set_page_config(page_title="Resume Matcher", page_icon=":material/description:", layout="wide")

# Inject the CSS. PAGE_CSS is safe; NATIVE_GLASS_CSS is the fragile block ->
# comment out the second line if a Streamlit upgrade ever breaks the widgets.
st.markdown(styles.PAGE_CSS, unsafe_allow_html=True)
st.markdown(styles.NATIVE_GLASS_CSS, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Cached "load once" resources
# ---------------------------------------------------------------------------
@st.cache_resource
def get_skills():
    return load_skills()


# ---------------------------------------------------------------------------
# Shared glass styling for our own HTML cards
# ---------------------------------------------------------------------------
GLASS_CARD = (
    "background:linear-gradient(160deg,rgba(255,255,255,0.42) 0%,"
    "rgba(255,255,255,0.14) 55%,rgba(255,255,255,0.24) 100%);"
    "backdrop-filter:blur(24px) saturate(1.5);"
    "-webkit-backdrop-filter:blur(24px) saturate(1.5);"
    "border:1px solid rgba(255,255,255,0.7);border-radius:22px;"
    "box-shadow:13px 13px 30px rgba(164,169,178,0.5),"
    "-10px -10px 24px rgba(255,255,255,0.85),"
    "inset 0 1px 0 rgba(255,255,255,0.75);padding:22px 24px;"
)

PILL = (
    "display:inline-block;font-size:13px;padding:8px 16px;border-radius:999px;"
    "margin:0 8px 10px 0;"
    "background:linear-gradient(160deg,rgba(255,255,255,0.5),rgba(255,255,255,0.2));"
    "border:1px solid rgba(255,255,255,0.7);"
    "box-shadow:4px 4px 9px rgba(164,169,178,0.38),"
    "-3px -3px 7px rgba(255,255,255,0.8),inset 0 1px 0 rgba(255,255,255,0.7);"
)


def msym(name: str, size: int = 20, color: str = "#3a4048") -> str:
    """Return inline HTML for a Material Symbols outline icon."""
    return (f'<span class="app-icon" aria-hidden="true" '
            f'style="font-size:{size}px;color:{color};">{name}</span>')


def score_band(score: float):
    """Muted, on-palette colour + label word for the match band."""
    score = round(score, 2)   # as shown, so "70%" is never called moderate
    if score >= 0.70:
        return "#4f6b57", "Strong match"     # muted green
    if score >= 0.40:
        return "#8a7350", "Moderate match"    # muted amber
    return "#84565f", "Weak match"            # muted rose


# ---------------------------------------------------------------------------
# Our own HTML components (glass — robust, version-proof)
# ---------------------------------------------------------------------------
def render_header():
    st.markdown(
        f"""
        <div style="{GLASS_CARD} margin-bottom:1.3rem;">
          <div class="app-title" role="heading" aria-level="1">
            {msym("description", 30, "#3a4048")}
            <span>Resume</span>
            {msym("swap_horiz", 24, "#6b7280")}
            <span>Job Matcher</span>
          </div>
          <div style="color:#5a606b;margin-top:0.35rem;font-size:1.02rem;">
            See how well your resume matches a job — explainable scores,
            a skills gap list, and AI-written suggestions.
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_score(overall: float):
    pct = round(overall * 100)
    color, label = score_band(overall)
    st.markdown(
        f"""
        <div style="{GLASS_CARD} margin-bottom:1rem;">
          <div style="font-size:0.95rem;color:#5a606b;margin-bottom:0.3rem;">
            Overall match
          </div>
          <div style="display:flex;align-items:baseline;gap:0.7rem;">
            <span style="font-size:3rem;font-weight:700;color:{color};">{pct}%</span>
            <span style="font-size:1.05rem;font-weight:600;color:#5a606b;">{label}</span>
          </div>
          <div style="height:16px;border-radius:999px;background:rgba(255,255,255,0.25);
               box-shadow:inset 2px 2px 5px rgba(164,169,178,0.55),
               inset -2px -2px 4px rgba(255,255,255,0.85);
               margin-top:0.6rem;overflow:hidden;">
            <div style="width:{pct}%;height:100%;border-radius:999px;background:{color};"></div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_skill_card(title: str, skills, kind: str, skills_applicable: bool = True):
    if kind == "matched":
        text_color, empty = "#4f6b57", "None of the job's skills were found in the resume."
        head_icon = msym("check_circle", 20, "#4f6b57")
    else:
        text_color = "#84565f"
        head_icon = msym("warning", 20, "#84565f")
        if not skills_applicable:
            empty = "No recognizable skills were detected in this job description."
        else:
            empty = "No gaps — the resume covers every listed skill."

    if skills:
        body = "".join(
            f'<span style="{PILL}color:{text_color};">{escape(s)}</span>' for s in skills
        )
    else:
        body = f'<div style="color:#6b7280;font-size:0.9rem;">{empty}</div>'

    st.markdown(
        f"""
        <div style="{GLASS_CARD} margin-bottom:0.6rem;min-height:120px;">
          <div style="display:flex;align-items:center;gap:8px;font-size:1rem;
               font-weight:600;color:#3a4048;margin-bottom:0.7rem;">
            {head_icon}<span>{title}</span>
          </div>
          <div style="line-height:2.1;">{body}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_suggestions(suggestions):
    """Show the AI's text as plain text.

    Never pass it to st.markdown: a job post can carry hidden instructions for
    the AI, and markdown would turn its answer into real links and images. An
    image address could carry the resume to someone else's server.
    """
    items = "".join(f'<li style="margin-bottom:0.55rem;">{escape(s)}</li>' for s in suggestions)
    st.html(f'<ul style="overflow-wrap:anywhere;margin:0;padding-left:1.3rem;line-height:1.55;">{items}</ul>')


# st.download_button saves the text from the last time the page ran, so an edit made
# just before pressing it would be missing from the file. This button runs in the
# browser instead, and saves what is in the box at that moment.
@st.cache_resource
def letter_button():
    return st.components.v2.component(
        "letter_download",
        html='<button type="button"><span class="app-icon" aria-hidden="true">download</span>'
             'Download as .txt</button>',
        css=styles.DOWNLOAD_CSS,
        js="""
        export default function({ parentElement, data }) {
          parentElement.querySelector("button").onclick = () => {
            const box = document.querySelector(".st-key-letter_text textarea");
            const link = document.createElement("a");
            link.href = URL.createObjectURL(
              new Blob([box ? box.value : data], { type: "text/plain;charset=utf-8" }));
            link.download = "cover_letter.txt";
            link.click();
            setTimeout(() => URL.revokeObjectURL(link.href), 10000);
          };
        }
        """,
    )


def fingerprint(file, jd: str) -> str:
    """Identifies one pair of inputs, to notice when they change after scoring."""
    return hashlib.sha256(f"{getattr(file, 'file_id', '')}\n{jd}".encode("utf-8", "replace")).hexdigest()


def key_status(key: str) -> tuple:
    """Check a pasted key once, and remember the answer for this visitor only."""
    digest = hashlib.sha256(key.encode("utf-8", "replace")).hexdigest()
    if st.session_state.get("key_check", ("",))[0] != digest:
        with st.spinner("Checking the key with OpenAI..."):
            st.session_state["key_check"] = (digest, check_key(key))
    return st.session_state["key_check"][1]


def init_state():
    defaults = {
        "analyzed": False, "resume_text": "", "jd_text": "",
        "match": None, "suggestions": None, "cover_letter": None, "inputs": "",
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


init_state()


# ---------------------------------------------------------------------------
# SIDEBAR
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header(":material/settings: Settings")
    byok_key = st.text_input(
        "OpenAI API key", type="password", placeholder="sk-...",
        help="Used for the semantic score, AI suggestions and the cover letter. "
             "Bring your own key — it is never stored.",
    )
    st.caption(
        ":material/info: Used only for this session and never stored. "
        "You can safely dismiss your browser's save-password prompt."
    )
    byok_key = (byok_key or "").strip()[:300]
    key_ready, key_hint = has_api_key(byok_key), (
        "Add your OpenAI key in the settings to enable this. On a phone, open them with » at the top left.")
    if byok_key:
        status, message = key_status(byok_key)
        if status == "bad":
            key_ready, key_hint = False, "The OpenAI key in the settings doesn't work. Fix it to enable this."
            st.error(message, icon=":material/error:")
        elif status == "unknown":
            st.warning(message, icon=":material/warning:")
        else:
            st.success("API key works", icon=":material/check_circle:")
    elif key_ready:
        st.success("API key added", icon=":material/check_circle:")
    else:
        st.caption("No key yet — AI features are off until you add one.")

    st.divider()
    st.caption(
        ":material/lock: **Privacy:** your resume is processed in memory and never "
        "stored. If you add a key, your resume + job description text are sent to OpenAI."
    )
    st.caption(f"AI model: OpenAI `{config.LLM_MODEL}`")


# ---------------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------------
render_header()

col_left, col_right = st.columns(2, gap="large")
with col_left:
    resume_file = st.file_uploader(
        f"Your resume (PDF or DOCX, up to {MAX_FILE_MB} MB)", type=["pdf", "docx"])
with col_right:
    jd_input = st.text_area(
        "Job description (paste the text)", height=210,
        placeholder="Paste the full job posting here...", max_chars=config.MAX_JD_CHARS,
    )

analyze = st.button("Analyze match", icon=":material/search:",
                    type="primary", width="stretch")


# ---------------------------------------------------------------------------
# Run analysis
# ---------------------------------------------------------------------------
if analyze:
    # The old result goes first, so an error is never shown above a stale score.
    st.session_state.update(analyzed=False, match=None)
    # The browser enforces the length, but a script could skip the browser.
    jd_input = (jd_input or "")[:config.MAX_JD_CHARS]
    if fingerprint(resume_file, jd_input) != st.session_state.inputs:
        # Same resume and job: keep the AI's work, which the visitor paid for and may have edited.
        st.session_state.update(suggestions=None, cover_letter=None)
    if resume_file is None:
        st.error("Please upload a resume (PDF or DOCX) first.")
    elif not jd_input.strip():
        st.error("Please paste a job description first.")
    elif len(jd_input.split()) < 5 and len(jd_input.strip()) < 40:   # Chinese has no spaces
        st.error("That job description is too short to compare. Please paste the full text of the job post.")
    else:
        with st.spinner("Reading your resume..."):
            parsed = extract_text(resume_file, resume_file.name)
        if not parsed.ok:
            st.error(parsed.message)
        else:
            with st.spinner("Scoring the match..."):
                match = match_resume_to_jd(parsed.text, jd_input, get_skills(), byok_key=byok_key)
            st.session_state.resume_text = parsed.text
            st.session_state.jd_text = jd_input
            st.session_state.match = match
            st.session_state.analyzed = True
            st.session_state.inputs = fingerprint(resume_file, jd_input)


# ---------------------------------------------------------------------------
# Results
# ---------------------------------------------------------------------------
if st.session_state.analyzed and st.session_state.match:
    match = st.session_state.match

    st.write("")
    if fingerprint(resume_file, (jd_input or "")[:config.MAX_JD_CHARS]) != st.session_state.inputs:
        st.warning("You changed the resume or the job description. This result is for the earlier "
                   "ones. Click **Analyze match** to update it.", icon=":material/refresh:")
    elif match["semantic_reason"] == NO_KEY and key_ready:
        st.info("Your key can add the semantic score. Click **Analyze match** to include it.",
                icon=":material/refresh:")
    render_score(match["overall"])

    c1, c2 = st.columns(2, gap="large")
    with c1:
        render_skill_card("Matched skills", match["matched_skills"], "matched")
    with c2:
        render_skill_card("Missing skills (gaps)", match["missing_skills"], "missing",
                          skills_applicable=match["skills_applicable"])

    st.write("")
    tab_sugg, tab_cover, tab_raw = st.tabs(
        [":material/lightbulb: AI Suggestions",
         ":material/mail: Cover Letter",
         ":material/bar_chart: Raw Analysis"]
    )

    with tab_sugg:
        st.caption("Specific, gap-focused improvements written by the AI.")
        if st.button("Generate suggestions", icon=":material/auto_awesome:",
                     disabled=not key_ready):
            with st.spinner("Asking the AI for improvements..."):
                res = generate_suggestions(
                    st.session_state.resume_text, st.session_state.jd_text,
                    match["missing_skills"], byok_key=byok_key,
                )
            if res.ok:
                st.session_state.suggestions = res.suggestions
            else:
                st.error(res.message)
        if not key_ready:
            st.info(key_hint)
        if st.session_state.suggestions:
            render_suggestions(st.session_state.suggestions)

    with tab_cover:
        st.caption("A tailored draft using only real details from your resume.")
        name = st.text_input(
            "Your name (optional, for the letter)", max_chars=config.MAX_NAME_CHARS,
            placeholder="Type your name",
        )
        if st.button("Generate cover letter", icon=":material/mail:",
                     disabled=not key_ready):
            with st.spinner("Drafting your cover letter..."):
                res = generate_cover_letter(
                    st.session_state.resume_text, st.session_state.jd_text,
                    applicant_name=name or None, byok_key=byok_key,
                )
            if res.ok:
                st.session_state.cover_letter = res.cover_letter
                st.session_state.letter_text = res.cover_letter
            else:
                st.error(res.message)
        if not key_ready:
            st.info(key_hint)
        if st.session_state.cover_letter:
            letter = st.text_area("Cover letter (editable)", key="letter_text", height=420)
            letter_button()(data=letter, key="letter_download")

    with tab_raw:
        st.caption("The three signals behind the overall score — nothing hidden.")
        m1, m2, m3 = st.columns(3)
        # A skipped signal shows "n/a", not 0%: it was left out of the score.
        def show_signal(column, label, name, score):
            weight = match["weights"].get(name)
            if weight is None:
                column.metric(label, "n/a", help="Skipped, so it doesn't count.")
            else:
                column.metric(label, f"{score * 100:.0f}%", help=f"weight {weight:.0%}")

        show_signal(m1, "Skill coverage", "skills", match["skill_score"])
        show_signal(m2, "Semantic", "semantic", match["semantic_score"])
        show_signal(m3, "Keyword (TF-IDF)", "keyword", match["keyword_score"])

        if not match["semantic_applicable"]:
            st.caption(f":material/info: Semantic signal skipped: {match['semantic_reason'].rstrip('.')}.")
        if not match["skills_applicable"]:
            st.caption(":material/info: Skill signal skipped: no recognized skills "
                       "were found in the job description.")

        st.markdown("**How the overall score is blended:**")
        blend = " + ".join(
            f"{match['weights'][name]:.0%} {name}"
            for name in ("skills", "semantic", "keyword") if name in match["weights"]
        )
        st.markdown(f"`{blend}`")
        if len(match["weights"]) < 3:
            st.caption("Skipped signals are left out and the remaining weights are "
                       "re-scaled to add up to 100%.")
        with st.expander("Skills the job description asked for"):
            st.write(", ".join(match["jd_skills"]) or "(none detected)")

else:
    st.info("Upload a resume, paste a job description, then click "
            "**Analyze match** to begin.", icon=":material/upload:")
