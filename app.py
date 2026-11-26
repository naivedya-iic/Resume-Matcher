import hmac
import os

import streamlit as st

from matcher import analyze
from matcher.engine import (
    AnalysisError,
    default_model,
    is_cloud,
    list_models,
    resolve_host,
)
from matcher.extract import extract_text
from matcher.report import to_markdown

st.set_page_config(page_title="Resume Matcher", page_icon="📄", layout="wide")


def secret(name: str, default: str = "") -> str:
    """Read a setting from Streamlit secrets, then environment variables."""
    try:
        value = st.secrets[name]
    except Exception:  # no secrets file, or key missing
        value = os.getenv(name, default)
    return str(value).strip() if value else default


st.title("📄 Resume ↔ Job Matcher")

# Optional password gate: set APP_PASSWORD in secrets to keep strangers from using your quota.
app_password = secret("APP_PASSWORD")
if app_password:
    entered = st.text_input("Password", type="password")
    if not entered or not hmac.compare_digest(entered.encode(), app_password.encode()):
        if entered:
            st.error("Wrong password.")
        st.stop()


@st.cache_data(ttl=30, show_spinner=False)
def cached_models(host: str, api_key: str) -> list:
    return list_models(host or None, api_key)


host = secret("OLLAMA_HOST")
owner_key = secret("OLLAMA_API_KEY")

with st.sidebar:
    st.header("Settings")
    user_key = st.text_input(
        "Your Ollama API key (optional)",
        type="password",
        help="Leave empty to use the app's own key or a local Ollama. "
        "Create a key at ollama.com/settings/keys.",
    )
    api_key = user_key.strip() or owner_key
    cloud = is_cloud(resolve_host(host or None, api_key))

    models = cached_models(host, api_key)
    preferred = (secret("MATCHER_CLOUD_MODEL") if cloud else secret("MATCHER_MODEL")) or default_model(
        host or None, api_key
    )
    if models:
        index = next((i for i, m in enumerate(models) if m.startswith(preferred)), 0)
        model = st.selectbox("Model", models, index=index)
    else:
        if cloud:
            st.warning("Couldn't load the model list from Ollama cloud. Check the API key.")
        else:
            st.warning("Can't reach a local Ollama, or no models are installed.")
        model = st.text_input("Model", value=preferred)

    if cloud:
        st.caption("Cloud runs count against your Ollama account's usage limits.")
    else:
        st.caption(
            "Tip: 7-8B models (qwen2.5:7b, llama3.1:8b) score noticeably better "
            "than 3B models if your RAM allows."
        )

if cloud:
    st.caption("☁️ Cloud mode: your resume and job text are sent to Ollama's servers (ollama.com) for analysis.")
else:
    st.caption("Runs fully on your machine with Ollama. Nothing is uploaded anywhere.")

col_a, col_b = st.columns(2)

with col_a:
    st.subheader("Resume")
    resume_file = st.file_uploader("Upload PDF / DOCX / TXT", type=["pdf", "docx", "txt", "md"], key="r")
    resume_paste = st.text_area("...or paste text", height=220, key="rp")

with col_b:
    st.subheader("Job description")
    job_file = st.file_uploader("Upload PDF / DOCX / TXT", type=["pdf", "docx", "txt", "md"], key="j")
    job_paste = st.text_area("...or paste text", height=220, key="jp")


def get_text(file, pasted: str, label: str) -> str:
    if file is not None:
        return extract_text(file.name, file.getvalue())
    if pasted.strip():
        return pasted.strip()
    raise ValueError(f"Please provide the {label}.")


if st.button("Analyze match", type="primary", use_container_width=True):
    try:
        resume = get_text(resume_file, resume_paste, "resume")
        job = get_text(job_file, job_paste, "job description")
        with st.spinner(f"Analyzing with {model} (can take a minute)..."):
            st.session_state["report"] = analyze(
                resume, job, model=model, host=host or None, api_key=api_key
            )
    except (ValueError, AnalysisError) as e:
        st.session_state.pop("report", None)
        st.error(str(e))

report = st.session_state.get("report")
if report:
    st.divider()
    left, right = st.columns([1, 3])
    left.metric("Match score", f"{report.score}/100")
    left.progress(report.score / 100)
    right.subheader(report.band)
    right.write(report.verdict)
    if report.summary:
        right.caption(report.summary)

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("#### ✅ Matched skills")
        st.markdown("\n".join(f"- {s}" for s in report.matched_skills) or "_none_")
        st.markdown("#### 💪 Strengths")
        st.markdown("\n".join(f"- {s}" for s in report.strengths) or "_none_")
    with c2:
        st.markdown("#### ❌ Missing skills")
        st.markdown("\n".join(f"- {s}" for s in report.missing_skills) or "_none_")
        st.markdown("#### ⚠️ Gaps")
        st.markdown("\n".join(f"- {s}" for s in report.gaps) or "_none_")

    if report.keywords_to_add:
        st.markdown("#### 🔑 Keywords to add")
        st.write(", ".join(report.keywords_to_add))

    if report.bullet_rewrites:
        st.markdown("#### ✍️ Suggested bullet rewrites")
        for b in report.bullet_rewrites:
            with st.container(border=True):
                st.markdown(f"**Before:** {b.original}")
                st.markdown(f"**After:** {b.improved}")
                st.caption(b.why)

    st.download_button(
        "Download report (.md)",
        to_markdown(report),
        file_name="resume_match_report.md",
        mime="text/markdown",
    )
    st.info("Review rewrites before using them. The model can only see your text, so check every claim is true.")
