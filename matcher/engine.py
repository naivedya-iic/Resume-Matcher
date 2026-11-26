import json
import re
from typing import Callable, List, Optional
from urllib.parse import urlparse

from pydantic import ValidationError

from . import config
from .prompts import SYSTEM, user_prompt
from .schema import MatchReport


class AnalysisError(RuntimeError):
    pass


def _truncate(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[:limit] + "\n[...truncated...]"


def parse_json(raw: str) -> dict:
    """Pull a JSON object out of a model reply, tolerating code fences and chatter."""
    raw = raw.strip()
    raw = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.MULTILINE).strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass
    start, end = raw.find("{"), raw.rfind("}")
    if start != -1 and end > start:
        return json.loads(raw[start : end + 1])
    raise ValueError("No JSON object found in model output")


# ---------------------------------------------------------------- connection

def effective_key(api_key: Optional[str] = None) -> str:
    """None means 'use the OLLAMA_API_KEY environment variable'; '' means 'no key'."""
    return (config.OLLAMA_API_KEY if api_key is None else api_key).strip()


def resolve_host(host: Optional[str] = None, api_key: Optional[str] = None) -> str:
    host = (host or config.OLLAMA_HOST or "").strip().rstrip("/")
    if host:
        return host
    return config.CLOUD_HOST if effective_key(api_key) else config.LOCAL_HOST


def is_cloud(host: str) -> bool:
    return (urlparse(host).hostname or "").lower() in ("ollama.com", "www.ollama.com")


def default_model(host: Optional[str] = None, api_key: Optional[str] = None) -> str:
    return config.CLOUD_MODEL if is_cloud(resolve_host(host, api_key)) else config.MODEL


def make_client(host: Optional[str] = None, api_key: Optional[str] = None):
    """Build an Ollama client. The API key is only ever sent to ollama.com."""
    import ollama

    key = effective_key(api_key)
    url = resolve_host(host, key)
    headers = {"Authorization": f"Bearer {key}"} if key and is_cloud(url) else None
    return ollama.Client(host=url, headers=headers)


def list_models(host: Optional[str] = None, api_key: Optional[str] = None) -> List[str]:
    """Models available on the chosen Ollama (installed locally, or offered by the cloud)."""
    try:
        data = make_client(host, api_key).list()
        models = data["models"] if isinstance(data, dict) else data.models
        return sorted(m["model"] if isinstance(m, dict) else m.model for m in models)
    except Exception:
        return []


def _explain(code: int, detail: str, model: str, cloud: bool) -> str:
    if code in (401, 403):
        return (
            "Ollama rejected the API key. Check that it is correct and not revoked "
            "(ollama.com/settings/keys)."
        )
    if code in (402, 429):
        return (
            "Ollama cloud usage limit reached, or this model needs a paid plan. "
            "Wait a while, pick a smaller model, or run a local model."
        )
    if code == 404 or "not found" in detail.lower():
        if cloud:
            return (
                f"Model '{model}' is not available on Ollama cloud for your account. "
                "Pick another model in the sidebar."
            )
        return f"Model '{model}' is not installed. Run: ollama pull {model}"
    return f"Ollama returned an error ({code}): {detail}"


def _ollama_chat(
    messages: list,
    model: str,
    host: Optional[str] = None,
    api_key: Optional[str] = None,
) -> str:
    import ollama

    key = effective_key(api_key)
    url = resolve_host(host, key)
    cloud = is_cloud(url)

    kwargs = {
        "model": model,
        "messages": messages,
        "options": {"temperature": config.TEMPERATURE},
    }
    # Ollama's docs say cloud models don't support structured outputs, so JSON mode
    # is only requested locally. On the cloud we rely on the prompt + retry logic.
    if not cloud:
        kwargs["format"] = "json"

    try:
        resp = make_client(host, key).chat(**kwargs)
    except ollama.ResponseError as e:
        raise AnalysisError(
            _explain(e.status_code, str(getattr(e, "error", e)), model, cloud)
        ) from e
    except Exception as e:  # connection refused, DNS failure, timeout ...
        where = (
            "Ollama cloud (check your internet connection)"
            if cloud
            else f"Ollama at {url}. Is it running?"
        )
        raise AnalysisError(f"Could not reach {where} ({e})") from e
    return resp["message"]["content"]


# ------------------------------------------------------------------ analysis

def analyze(
    resume: str,
    job: str,
    model: Optional[str] = None,
    chat_fn: Optional[Callable[[list, str], str]] = None,
    host: Optional[str] = None,
    api_key: Optional[str] = None,
) -> MatchReport:
    """Compare a resume to a job description. chat_fn is injectable for tests."""
    model = model or default_model(host, api_key)
    chat_fn = chat_fn or (lambda messages, m: _ollama_chat(messages, m, host, api_key))

    if not resume.strip() or not job.strip():
        raise AnalysisError("Both a resume and a job description are required.")

    messages = [
        {"role": "system", "content": SYSTEM},
        {
            "role": "user",
            "content": user_prompt(
                _truncate(resume, config.MAX_CHARS),
                _truncate(job, config.MAX_CHARS),
            ),
        },
    ]

    last_err: Exception = RuntimeError("unknown")
    for _ in range(config.MAX_RETRIES + 1):
        raw = chat_fn(messages, model)
        try:
            return MatchReport(**parse_json(raw))
        except (ValueError, ValidationError, TypeError) as e:
            last_err = e
            messages.append({"role": "assistant", "content": raw})
            messages.append(
                {
                    "role": "user",
                    "content": "That was not valid JSON in the required shape. "
                    "Reply again with ONLY the JSON object.",
                }
            )
    raise AnalysisError(f"Model did not return valid JSON: {last_err}")
