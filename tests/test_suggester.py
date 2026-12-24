import suggester
from suggester import generate_cover_letter, generate_suggestions


def test_no_key_gives_a_message_instead_of_an_error():
    result = generate_suggestions("resume", "job", ["Docker"])
    assert not result.ok
    assert "No OpenAI API key" in result.message
    assert not generate_cover_letter("resume", "job").ok


def test_network_failure_gives_a_message(monkeypatch):
    def broken(**kwargs):
        raise ConnectionError
    monkeypatch.setattr(suggester, "OpenAI", broken)
    result = generate_suggestions("resume", "job", byok_key="test")
    assert not result.ok
    assert "Unexpected problem" in result.message


def test_bullet_markers_are_stripped(monkeypatch):
    reply = "- Add Docker\n\n2) Reword\n* Quantify"
    monkeypatch.setattr(suggester, "_call_llm", lambda *a, **k: (True, reply))
    assert generate_suggestions("resume", "job").suggestions == ["Add Docker", "Reword", "Quantify"]


def test_prompt_carries_the_gaps_and_the_name(monkeypatch):
    prompts = []

    def fake(messages, **kwargs):
        prompts.append(messages[-1]["content"])
        return True, "text"
    monkeypatch.setattr(suggester, "_call_llm", fake)
    generate_suggestions("resume", "job", ["Kubernetes"])
    generate_cover_letter("resume", "job", applicant_name="Jordan Mercer")
    assert "Kubernetes" in prompts[0]
    assert "Jordan Mercer" in prompts[1]
