# Resume ↔ Job Matcher (Ollama)

Upload a resume and a job description. An LLM running in Ollama scores the fit, lists
matched and missing skills, and suggests stronger bullet points.

It runs in two modes:

| Mode | When | Where your text goes |
|---|---|---|
| **Local** | no API key set | stays on your computer (Ollama on port 11434) |
| **Cloud** | `OLLAMA_API_KEY` set, or a key typed into the sidebar | sent to Ollama's servers (ollama.com) |

## Quick start (Windows, easiest)
1. Install Python 3.10-3.13 from python.org (tick "Add python.exe to PATH").
2. Extract the zip (right-click, **Extract All**).
3. Open the extracted folder and **double-click `run.bat`**. It sets everything up and starts the app.
4. When asked, paste your Ollama API key for cloud mode, or just press Enter for local Ollama.

No PowerShell commands needed. The manual steps below are only for people who prefer them.

## Requirements
- Python 3.10+ (tick "Add to PATH" when installing)
- Local mode: [Ollama for Windows](https://ollama.com) and a model such as `llama3.2`
- Cloud mode: an Ollama account and an API key (see "Use Ollama cloud" below)

## Setup (PowerShell)
Run these one line at a time, and extract the zip first.
```
ollama pull llama3.2
cd C:\path\to\resume-matcher
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

### If something goes wrong
| Problem | Fix |
|---|---|
| `running scripts is disabled on this system` | Run `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned` once (answer `Y`). Or skip `activate` and use `venv\Scripts\python.exe -m pip install -r requirements.txt` and `venv\Scripts\python.exe -m streamlit run app.py`. |
| `accepts 1 arg(s), received 2` | Two commands ended up on one line. Run each command separately. |
| `Could not find ... requirements.txt` | You are in the wrong folder. `cd` into the project folder first. |
| `Could not reach Ollama at ...` | Local mode: start Ollama from the Start menu, then check `ollama list`. |
| `Model '...' is not installed` | Run `ollama pull <model>` using the name shown in the error. |
| `Ollama rejected the API key` | The key is wrong or revoked. Create a new one at ollama.com/settings/keys. |
| `usage limit reached, or this model needs a paid plan` | Wait, pick a smaller model in the sidebar, or switch to a local model. |
| `Model '...' is not available on Ollama cloud` | Pick another model from the sidebar list, which shows what your key can use. |

## Run the web app
```
streamlit run app.py
```
It opens at http://localhost:8501. Pick a model in the sidebar, add a resume and a job
description (upload or paste), then click **Analyze match**.

## Run from the terminal
```
python cli.py sample\resume.txt sample\job.txt
python cli.py resume.pdf job.pdf --model qwen2.5:7b --out report.md
```

## Use Ollama cloud (API key)
1. Sign in at ollama.com and create a key at https://ollama.com/settings/keys.
2. Try it locally first. In PowerShell, in the project folder:
   ```
   $env:OLLAMA_API_KEY="paste-your-key"
   streamlit run app.py
   ```
   The page now says "Cloud mode", and the sidebar lists the models your key can use.
3. Pricing and free allowances change. Check https://ollama.com/pricing and your usage
   at https://ollama.com/settings before relying on it.

The key is only ever sent to ollama.com, and only in an `Authorization` header.
Ollama says cloud models don't support structured outputs, so in cloud mode the app
does not force JSON mode. It asks for JSON in the prompt, parses the reply tolerantly,
and retries if the reply is broken. A bigger model usually gives cleaner results.

## Deploy online with GitHub + Streamlit Community Cloud
Streamlit Community Cloud hosts apps straight from a GitHub repository.
A hosted app has no local Ollama, so it uses cloud mode with your API key.

### 1. Put the code on GitHub
Never commit your key. `.gitignore` already excludes `.streamlit/secrets.toml` and `.env`.

1. Create a GitHub account, then a new **empty** repository named `resume-matcher`
   (no README, no .gitignore) at https://github.com/new
2. Install [Git for Windows](https://git-scm.com), then in PowerShell inside the project folder:
   ```
   git config --global user.name "Your Name"
   git config --global user.email "you@example.com"
   git init
   git add .
   git status
   ```
   `git status` must NOT list `secrets.toml` or a `venv` folder. Then:
   ```
   git commit -m "Resume matcher"
   git branch -M main
   git remote add origin https://github.com/YOUR_USERNAME/resume-matcher.git
   git push -u origin main
   ```
   GitHub asks you to sign in the first time you push.
   (No Git? You can also use the upload-files option on the repository page, but do not
   upload `secrets.toml`.)

### 2. Deploy
1. Go to https://share.streamlit.io and sign in with GitHub.
2. Click **Create app**, choose **Yup, I have an app**.
3. Pick your repository, branch `main`, and entrypoint file `app.py`.
4. Open **Advanced settings**. Python 3.12 (the default) is fine. In the **Secrets** box paste:
   ```
   OLLAMA_API_KEY = "paste-your-key"
   APP_PASSWORD = "choose-a-password"
   ```
5. Click **Deploy**. It usually takes a few minutes. You get a `streamlit.app` link.

To change secrets later, open the app's settings on Streamlit Community Cloud.

### Before you share the link
- **Your quota is the app's quota.** Anyone with the link can run analyses on your key.
  `APP_PASSWORD` makes the app ask for a password first. Without it, visitors can still
  type their own key in the sidebar, but the owner key is used when they don't.
- **Privacy.** In cloud mode, resumes are sent to Ollama's servers. The app says so on screen.
  Don't use real personal data in a public demo.
- **If a key leaks**, revoke it at ollama.com/settings/keys and make a new one.

## Settings (environment variables or Streamlit secrets, optional)
| Variable | Default | Meaning |
|---|---|---|
| `OLLAMA_API_KEY` | (none) | turns on cloud mode |
| `MATCHER_CLOUD_MODEL` | `gpt-oss:120b` | default model in cloud mode |
| `MATCHER_MODEL` | `llama3.2` | default model in local mode |
| `OLLAMA_HOST` | automatic | override the server URL (the key is only sent to ollama.com) |
| `APP_PASSWORD` | (none) | asks visitors for this password (Streamlit secrets) |
| `MATCHER_MAX_CHARS` | `12000` | max characters read from each text |
| `MATCHER_TEMPERATURE` | `0.2` | lower = more consistent scores |
| `MATCHER_RETRIES` | `2` | re-asks when the model returns bad JSON |

PowerShell example: `$env:MATCHER_MODEL="qwen2.5:7b"; streamlit run app.py`

## Tests
```
pip install -r requirements-dev.txt
pytest -q
```
Tests use a fake model and fake client, so neither Ollama nor an API key is needed.

## How it works
1. `matcher/extract.py` reads PDF / DOCX / TXT into text.
2. `matcher/prompts.py` builds a prompt that demands JSON in a fixed shape.
3. `matcher/engine.py` picks local or cloud, calls Ollama (JSON mode only locally),
   validates the reply with pydantic (`matcher/schema.py`), and retries if the JSON is broken.
4. `app.py` / `cli.py` display the report; `matcher/report.py` exports Markdown.

## Notes and limits
- Scanned (image-only) PDFs have no text to read. Export a text PDF or paste the text.
- Models can be inconsistent. Treat the score as a guide, not a verdict.
- Always check rewrites are true before putting them on a resume.

## Ideas to extend
- Cover-letter generator from the same report
- Compare one resume against several jobs and rank them
- Add an "ATS keyword coverage" score computed without the LLM
