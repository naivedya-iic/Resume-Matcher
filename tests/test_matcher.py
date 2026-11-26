import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import ollama

from matcher import config
from matcher import engine
from matcher.engine import AnalysisError, analyze, parse_json
from matcher.extract import extract_text
from matcher.report import to_markdown
from matcher.schema import MatchReport

GOOD = {
    "score": 72,
    "verdict": "Good fit for a junior role.",
    "matched_skills": ["Python", "SQL"],
    "missing_skills": ["Docker", "AWS"],
    "strengths": ["Local LLM project"],
    "gaps": ["No cloud experience"],
    "keywords_to_add": ["scikit-learn models"],
    "bullet_rewrites": [
        {"original": "Made a dashboard", "improved": "Built a sales dashboard", "why": "action verb"}
    ],
    "summary": "Solid base.",
}


def fake_chat(replies):
    it = iter(replies)
    return lambda messages, model: next(it)


@pytest.fixture(autouse=True)
def clean_config(monkeypatch):
    """Tests must not depend on the developer's environment variables."""
    monkeypatch.setattr(config, "OLLAMA_API_KEY", "")
    monkeypatch.setattr(config, "OLLAMA_HOST", "")


# ------------------------------------------------------------------ parsing

def test_parse_plain_json():
    assert parse_json(json.dumps(GOOD))["score"] == 72


def test_parse_fenced_json():
    assert parse_json("```json\n" + json.dumps(GOOD) + "\n```")["score"] == 72


def test_parse_json_with_chatter():
    assert parse_json("Sure! Here you go: " + json.dumps(GOOD) + " hope it helps")["score"] == 72


def test_parse_garbage_raises():
    with pytest.raises(ValueError):
        parse_json("no json here")


# ------------------------------------------------------------------- schema

def test_score_is_clamped_and_coerced():
    assert MatchReport(score=250).score == 100
    assert MatchReport(score=-5).score == 0
    assert MatchReport(score="85").score == 85
    assert MatchReport(score="high").score == 0


def test_band():
    assert MatchReport(score=90).band == "Strong match"
    assert MatchReport(score=65).band == "Good match"
    assert MatchReport(score=45).band == "Partial match"
    assert MatchReport(score=10).band == "Weak match"


# ----------------------------------------------------------------- analysis

def test_analyze_success():
    r = analyze("resume text", "job text", chat_fn=fake_chat([json.dumps(GOOD)]))
    assert r.score == 72 and r.missing_skills == ["Docker", "AWS"]


def test_analyze_retries_then_succeeds():
    r = analyze("r", "j", chat_fn=fake_chat(["oops not json", json.dumps(GOOD)]))
    assert r.score == 72


def test_analyze_gives_up_after_retries():
    with pytest.raises(AnalysisError):
        analyze("r", "j", chat_fn=fake_chat(["bad"] * 10))


def test_analyze_requires_both_inputs():
    with pytest.raises(AnalysisError):
        analyze("", "job", chat_fn=fake_chat([]))


# --------------------------------------------------- local vs cloud selection

def test_host_is_local_without_key():
    assert engine.resolve_host() == config.LOCAL_HOST
    assert not engine.is_cloud(engine.resolve_host())


def test_host_is_cloud_with_key():
    assert engine.resolve_host(api_key="abc") == config.CLOUD_HOST
    assert engine.is_cloud(engine.resolve_host(api_key="abc"))


def test_key_from_config_switches_to_cloud(monkeypatch):
    monkeypatch.setattr(config, "OLLAMA_API_KEY", "envkey")
    assert engine.is_cloud(engine.resolve_host())
    # an explicit empty key means "no key", even if the env var is set
    assert not engine.is_cloud(engine.resolve_host(api_key=""))


def test_explicit_host_wins():
    assert engine.resolve_host("http://myserver:1234/", "abc") == "http://myserver:1234"


def test_is_cloud_is_strict():
    assert engine.is_cloud("https://ollama.com")
    assert not engine.is_cloud("https://ollama.com.evil.example")
    assert not engine.is_cloud("http://localhost:11434")


def test_default_model_follows_mode():
    assert engine.default_model() == config.MODEL
    assert engine.default_model(api_key="abc") == config.CLOUD_MODEL


class FakeClient:
    instances = []

    def __init__(self, host=None, headers=None, **kw):
        self.host, self.headers, self.chat_kwargs = host, headers, None
        FakeClient.instances.append(self)

    def chat(self, **kwargs):
        self.chat_kwargs = kwargs
        return {"message": {"content": json.dumps(GOOD)}}


@pytest.fixture
def fake_client(monkeypatch):
    FakeClient.instances = []
    monkeypatch.setattr(ollama, "Client", FakeClient)
    return FakeClient


def test_cloud_client_sends_bearer_header(fake_client):
    engine.make_client(api_key="secret123")
    c = fake_client.instances[-1]
    assert c.host == config.CLOUD_HOST
    assert c.headers == {"Authorization": "Bearer secret123"}


def test_local_client_has_no_auth_header(fake_client):
    engine.make_client()
    c = fake_client.instances[-1]
    assert c.host == config.LOCAL_HOST and c.headers is None


def test_key_is_never_sent_to_a_non_ollama_host(fake_client):
    engine.make_client(host="http://example.test", api_key="secret123")
    assert fake_client.instances[-1].headers is None


def test_json_mode_only_locally(fake_client):
    engine._ollama_chat([{"role": "user", "content": "x"}], "m", api_key="")
    assert fake_client.instances[-1].chat_kwargs["format"] == "json"
    engine._ollama_chat([{"role": "user", "content": "x"}], "m", api_key="k")
    assert "format" not in fake_client.instances[-1].chat_kwargs


def test_analyze_end_to_end_on_cloud_with_fake_client(fake_client):
    r = analyze("resume text", "job text", api_key="k")
    assert r.score == 72
    assert fake_client.instances[-1].host == config.CLOUD_HOST


@pytest.mark.parametrize(
    "code,expected",
    [(401, "API key"), (403, "API key"), (429, "limit"), (402, "limit"), (404, "not available")],
)
def test_cloud_errors_are_explained(monkeypatch, code, expected):
    class Boom:
        def __init__(self, **kw):
            pass

        def chat(self, **kw):
            raise ollama.ResponseError("nope", code)

    monkeypatch.setattr(ollama, "Client", Boom)
    with pytest.raises(AnalysisError) as e:
        engine._ollama_chat([], "some-model", api_key="k")
    assert expected in str(e.value)


def test_local_missing_model_message(monkeypatch):
    class Boom:
        def __init__(self, **kw):
            pass

        def chat(self, **kw):
            raise ollama.ResponseError("model 'x' not found", 404)

    monkeypatch.setattr(ollama, "Client", Boom)
    with pytest.raises(AnalysisError) as e:
        engine._ollama_chat([], "x", api_key="")
    assert "ollama pull x" in str(e.value)


def test_connection_error_is_explained(monkeypatch):
    class Boom:
        def __init__(self, **kw):
            pass

        def chat(self, **kw):
            raise ConnectionError("refused")

    monkeypatch.setattr(ollama, "Client", Boom)
    with pytest.raises(AnalysisError) as e:
        engine._ollama_chat([], "x", api_key="")
    assert "Could not reach" in str(e.value)


def test_error_message_does_not_leak_key(monkeypatch):
    class Boom:
        def __init__(self, **kw):
            pass

        def chat(self, **kw):
            raise ollama.ResponseError("unauthorized", 401)

    monkeypatch.setattr(ollama, "Client", Boom)
    with pytest.raises(AnalysisError) as e:
        engine._ollama_chat([], "x", api_key="TOPSECRETKEY")
    assert "TOPSECRETKEY" not in str(e.value)


# --------------------------------------------------------------- extraction

def test_extract_txt():
    text = extract_text("a.txt", ("Python developer with SQL experience. " * 3).encode())
    assert "Python" in text


def test_extract_unsupported():
    with pytest.raises(ValueError):
        extract_text("a.exe", b"x" * 100)


def test_extract_too_short():
    with pytest.raises(ValueError):
        extract_text("a.txt", b"hi")


def test_extract_docx_roundtrip(tmp_path):
    from docx import Document

    d = Document()
    d.add_paragraph("Experienced Python engineer with five years of SQL work.")
    p = tmp_path / "r.docx"
    d.save(p)
    assert "Python engineer" in extract_text("r.docx", p.read_bytes())


def test_markdown_report_contains_sections():
    md = to_markdown(MatchReport(**GOOD))
    assert "72/100" in md and "Missing skills" in md and "Before:" in md
