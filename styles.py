"""
styles.py
---------
All the raw CSS for the glass look lives here, split into two parts:

  PAGE_CSS         -> sets the soft grey page background. Low-risk: it targets
                      `.stApp`, a stable Streamlit selector.

  NATIVE_GLASS_CSS -> the FRAGILE part. It reaches into Streamlit's own widgets
                      (file uploader, text boxes, tabs, buttons, sidebar) to give
                      them the frosted-glass look. These selectors are Streamlit
                      INTERNALS and can change when you upgrade Streamlit. If a
                      future update makes the native widgets look wrong, just stop
                      importing NATIVE_GLASS_CSS in app.py (comment out one line)
                      and the app still works — only the glass on those widgets
                      goes back to default. Your custom cards/header/score are
                      drawn by app.py itself and are NOT affected.

Inject both with st.markdown(..., unsafe_allow_html=True).
"""

# ---------------------------------------------------------------------------
# SAFE: page background (stable selector)
# ---------------------------------------------------------------------------
PAGE_CSS = """
<style>
/* This font ships with Streamlit, so the page asks no other site for anything. */
.app-icon {
  font-family: 'Material Symbols Rounded';
  font-weight: normal;
  font-style: normal;
  line-height: 1;
  vertical-align: -0.18em;
  -webkit-font-feature-settings: 'liga';
  -webkit-font-smoothing: antialiased;
}
.stApp {
  background: linear-gradient(135deg, #ccd0d7 0%, #c1c6ce 100%);
  background-attachment: fixed;
}
[data-testid="stHeader"] { background: transparent; }
.app-title {
  display: flex; align-items: center; gap: 11px; white-space: nowrap;
  font-size: 1.8rem; font-weight: 700; color: #2f343d;
}
@media (max-width: 640px) {
  .app-title { font-size: clamp(1.1rem, 5.6vw, 1.5rem); gap: 7px; }
  /* the buttons at the top stay in place, so the page must not show through them */
  [data-testid="stHeader"] {
    background: rgba(204,208,215,0.8); backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
  }
  [data-testid="stMainBlockContainer"] { padding-top: 4.5rem; }
  [data-testid="stHorizontalBlock"] { gap: 1rem; }
}
</style>
"""

# ===========================================================================
# ====================  FRAGILE NATIVE-WIDGET GLASS  ========================
# ====  Targets Streamlit internals. If an upgrade breaks the look of    ====
# ====  the uploader / text boxes / tabs / buttons, comment out the      ====
# ====  st.markdown(NATIVE_GLASS_CSS, ...) line in app.py to disable it.  ====
# ===========================================================================
NATIVE_GLASS_CSS = """
<style>
/* sidebar */
[data-testid="stSidebar"] {
  background: linear-gradient(160deg, rgba(255,255,255,0.42), rgba(255,255,255,0.16));
  backdrop-filter: blur(20px) saturate(1.4);
  -webkit-backdrop-filter: blur(20px) saturate(1.4);
  border-right: 1px solid rgba(255,255,255,0.5);
}

/* text input + textarea -> frosted glass */
.stTextInput input, .stTextArea textarea {
  background: linear-gradient(160deg, rgba(255,255,255,0.5), rgba(255,255,255,0.2)) !important;
  border: 1px solid rgba(255,255,255,0.7) !important;
  border-radius: 14px !important;
  color: #2f343d !important;
  box-shadow: inset 0 1px 0 rgba(255,255,255,0.7), 4px 4px 10px rgba(164,169,178,0.35) !important;
}

/* every button -> Apple glass capsule */
.stButton > button, .stDownloadButton > button {
  background: linear-gradient(160deg, rgba(255,255,255,0.6), rgba(255,255,255,0.22)) !important;
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  border: 1px solid rgba(255,255,255,0.85) !important;
  border-radius: 999px !important;
  color: #3a4048 !important;
  font-weight: 600 !important;
  box-shadow: 5px 5px 13px rgba(164,169,178,0.45),
              -3px -3px 9px rgba(255,255,255,0.85),
              inset 0 1px 1px rgba(255,255,255,0.9) !important;
  transition: transform 0.06s ease;
}
.stButton > button:hover, .stDownloadButton > button:hover {
  border-color: rgba(255,255,255,1) !important;
}
.stButton > button:active, .stDownloadButton > button:active {
  transform: scale(0.98);
}

/* file uploader dropzone */
[data-testid="stFileUploaderDropzone"] {
  background: linear-gradient(160deg, rgba(255,255,255,0.4), rgba(255,255,255,0.15)) !important;
  border: 1px dashed rgba(255,255,255,0.85) !important;
  border-radius: 16px !important;
}

/* tabs */
.stTabs [role="tablist"] {
  background: rgba(255,255,255,0.25);
  border-radius: 14px;
  padding: 4px;
  gap: 4px;
}
.stTabs [role="tab"] { border-radius: 10px; color: #4a505b; padding: 0 14px; }
.stTabs [aria-selected="true"] {
  background: linear-gradient(160deg, rgba(255,255,255,0.6), rgba(255,255,255,0.25));
  box-shadow: inset 0 1px 0 rgba(255,255,255,0.8);
}

/* expander + metric cards */
[data-testid="stExpander"], [data-testid="stMetric"] {
  background: linear-gradient(160deg, rgba(255,255,255,0.38), rgba(255,255,255,0.14)) !important;
  border: 1px solid rgba(255,255,255,0.6) !important;
  border-radius: 14px !important;
}
[data-testid="stMetric"] { padding: 12px 16px !important; }
</style>
"""
# ===========================  END FRAGILE BLOCK  ===========================

# The cover letter's download button, drawn by app.py to match the buttons above.
DOWNLOAD_CSS = """
button {
  display: inline-flex; align-items: center; gap: 8px;
  padding: 8px 16px; font-size: 1rem; font-weight: 600; font-family: inherit;
  color: #3a4048; cursor: pointer;
  background: linear-gradient(160deg, rgba(255,255,255,0.6), rgba(255,255,255,0.22));
  border: 1px solid rgba(255,255,255,0.85); border-radius: 999px;
  box-shadow: 5px 5px 13px rgba(164,169,178,0.45), -3px -3px 9px rgba(255,255,255,0.85),
              inset 0 1px 1px rgba(255,255,255,0.9);
}
button:hover { border-color: #fff; }
button:active { transform: scale(0.98); }
button:focus-visible { outline: 2px solid #6b7280; outline-offset: 2px; }
.app-icon { font: 400 20px/1 "Material Symbols Rounded"; }
"""
