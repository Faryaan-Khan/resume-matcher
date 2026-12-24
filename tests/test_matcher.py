import time

import pytest

import matcher
from matcher import find_skills_in_text, load_skills, match_resume_to_jd, skill_coverage

SWE = "resume_software_engineer.docx"
BACKEND = "jd_backend_engineer.txt"


def test_skills_match_whole_words_only():
    skills = ["Java", "JavaScript", "R", "REST API"]
    assert find_skills_in_text("I write JavaScript for research", skills) == {"JavaScript"}
    assert find_skills_in_text("Built REST APIs in R", skills) == {"R", "REST API"}


def test_skill_list_has_no_duplicates():
    skills = [name.strip().lower() for line in load_skills() for name in line.split("|")]
    assert skills
    assert len(skills) == len(set(skills))


def test_gap_list_for_the_backend_sample(resume, job):
    result = skill_coverage(resume(SWE).text, job(BACKEND))
    assert result["missing_skills"] == ["Microservices"]
    assert result["score"] == pytest.approx(12 / 13)


def test_matching_job_scores_far_above_unrelated_job(resume, job):
    text = resume(SWE).text
    good = match_resume_to_jd(text, job(BACKEND))["overall"]
    bad = match_resume_to_jd(text, job("jd_marketing_manager.txt"))["overall"]
    assert good > 0.7
    assert bad < 0.1


def test_without_a_key_the_semantic_signal_is_dropped(resume, job):
    result = match_resume_to_jd(resume(SWE).text, job(BACKEND))
    assert not result["semantic_applicable"]
    assert result["weights"] == pytest.approx({"skills": 2 / 3, "keyword": 1 / 3})
    expected = result["skill_score"] * 2 / 3 + result["keyword_score"] / 3
    assert result["overall"] == pytest.approx(expected)


def test_all_three_signals_use_the_configured_weights(monkeypatch, resume, job):
    monkeypatch.setattr(matcher, "_semantic_openai", lambda *args, **kwargs: 0.5)
    result = match_resume_to_jd(resume(SWE).text, job(BACKEND), byok_key="test")
    assert result["weights"] == pytest.approx({"skills": 0.4, "semantic": 0.4, "keyword": 0.2})


def test_semantic_failure_does_not_crash_the_score(monkeypatch, resume, job):
    def broken(*args, **kwargs):
        raise ConnectionError
    monkeypatch.setattr(matcher, "_semantic_openai", broken)
    result = match_resume_to_jd(resume(SWE).text, job(BACKEND), byok_key="test")
    assert not result["semantic_applicable"]
    assert result["overall"] > 0.7


def test_job_without_known_skills_falls_back_to_keywords(resume):
    result = match_resume_to_jd(resume(SWE).text, "We need a friendly person to water plants.")
    assert not result["skills_applicable"]
    assert result["weights"] == {"keyword": 1.0}


@pytest.mark.parametrize("text", [
    "We excel at R&D and have a go-to-market plan",
    "Salary Rs 50,000. Go to our site to express interest",
    "Spring 2027 intake. React quickly, with a swift response",
    "Contact: Alex R. Tan",
    "Spring into action, don't slack off. Slack off elsewhere. Express checkout for Sem 1 students",
])
def test_everyday_words_are_not_skills(text):
    assert find_skills_in_text(text, load_skills()) == set()


@pytest.mark.parametrize("text, expected", [
    ("Python & R, Go, MS Excel", {"Python", "R", "Go", "Excel"}),
    ("word, excel, powerpoint", {"Excel", "PowerPoint"}),
    ("machine\nlearning and problem-solving", {"Machine Learning", "Problem Solving"}),
    ("NodeJS, ReactJS, Postgres, K8s, GCP", {"Node.js", "React", "PostgreSQL", "Kubernetes", "Google Cloud"}),
    ("C++17, HTML5, CSS3, Golang", {"C++", "HTML", "CSS", "Go"}),
    ("natural language processing", {"NLP"}),
    ("\u7cbe\u901aPython\u548cDocker\uff0c\u719f\u6089C++\u7f16\u7a0b", {"Python", "Docker", "C++"}),
    ("- rust\n- go\n* spark", {"Rust", "Go", "Spark"}),
    ("ASP.NET, Node, team player", {".NET", "Node.js", "Teamwork"}),
])
def test_other_spellings_count(text, expected):
    assert find_skills_in_text(text, load_skills()) == expected


def test_texts_without_real_words_do_not_crash():
    assert match_resume_to_jd("to be or not to be", "the and of it")["overall"] == 0


def test_a_huge_hostile_text_is_scored_quickly():
    start = time.monotonic()
    for text in ("R. " * 7000, "\n" * 20_000, "- " * 10_000, "machine-" * 2500,
                 "excel, " * 3000, " " * 20_000, "machine " * 2500, "&" * 20_000):
        match_resume_to_jd(text * 3, text)
    assert time.monotonic() - start < 10


def test_a_rejected_key_is_explained():
    result = match_resume_to_jd("resume text", "job text", byok_key="not a key")
    assert "rejected" in result["semantic_reason"]


def test_long_texts_reach_the_semantic_model_within_its_limit():
    assert matcher._cap("word " * 3000) == ("word " * 3000).strip()
    assert len(matcher._cap("\u6c49" * 20_000).encode()) <= matcher.EMBED_MAX_BYTES
