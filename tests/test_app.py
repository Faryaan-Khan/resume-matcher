"""Runs the real Streamlit page, without a browser."""

import tomllib

from streamlit.testing.v1 import AppTest

import parser
from matcher import match_resume_to_jd


def test_page_opens():
    app = AppTest.from_file("../app.py", default_timeout=30).run()
    assert not app.exception
    assert app.button[0].label == "Analyze match"


def test_analyze_without_a_resume_asks_for_one():
    app = AppTest.from_file("../app.py", default_timeout=30).run()
    app.button[0].click().run()
    assert not app.exception
    assert "upload a resume" in app.error[0].value


def test_results_show_the_weights_really_used(resume, job):
    app = AppTest.from_file("../app.py", default_timeout=30)
    text = resume("resume_software_engineer.docx").text
    app.session_state["analyzed"] = True
    app.session_state["match"] = match_resume_to_jd(text, job("jd_backend_engineer.txt"))
    app.run()
    assert not app.exception
    assert {m.label: m.value for m in app.metric}["Semantic"] == "n/a"
    assert any("67% skills + 33% keyword" in m.value for m in app.markdown)


def test_ai_text_is_never_shown_as_markup(resume, job):
    app = AppTest.from_file("../app.py", default_timeout=30)
    text = resume("resume_software_engineer.docx").text
    app.session_state["analyzed"] = True
    app.session_state["match"] = match_resume_to_jd(text, job("jd_backend_engineer.txt"))
    app.session_state["suggestions"] = [
        "![x](https://evil.example/?q=resume)", "<img src=x onerror=alert(1)>"]
    app.run()
    assert not app.exception
    assert not any("evil.example" in m.value for m in app.markdown)
    shown = "".join(str(h.proto) for h in app.get("html"))
    assert "&lt;img" in shown
    assert "<img" not in shown


def test_upload_limit_matches_the_parser():
    with open(".streamlit/config.toml", "rb") as f:
        assert tomllib.load(f)["server"]["maxUploadSize"] == parser.MAX_FILE_MB


def test_a_wrong_key_shows_a_red_error_and_keeps_ai_off(resume, job):
    app = AppTest.from_file("../app.py", default_timeout=30)
    text = resume("resume_software_engineer.docx").text
    app.session_state["analyzed"] = True
    app.session_state["match"] = match_resume_to_jd(text, job("jd_backend_engineer.txt"))
    app.run()
    app.sidebar.text_input[0].set_value("ab").run()
    assert not app.exception
    assert "isn't an OpenAI key" in app.sidebar.error[0].value
    assert not app.sidebar.success
    assert all(b.disabled for b in app.button if b.label.startswith("Generate"))
