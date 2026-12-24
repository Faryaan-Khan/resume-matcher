"""Runs the real Streamlit page, without a browser."""

from streamlit.testing.v1 import AppTest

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
