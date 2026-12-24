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
    skills = [s.lower() for s in load_skills()]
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
