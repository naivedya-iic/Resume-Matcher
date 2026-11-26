import os

LOCAL_HOST = "http://localhost:11434"
CLOUD_HOST = "https://ollama.com"

# Default models. Override with environment variables, e.g. MATCHER_MODEL=qwen2.5:7b
MODEL = os.getenv("MATCHER_MODEL", "llama3.2")  # used with a local Ollama
CLOUD_MODEL = os.getenv("MATCHER_CLOUD_MODEL", "gpt-oss:120b")  # used with Ollama cloud

# If OLLAMA_API_KEY is set, the app talks to Ollama cloud (https://ollama.com).
# Create a key at https://ollama.com/settings/keys. Never commit it to GitHub.
OLLAMA_API_KEY = os.getenv("OLLAMA_API_KEY", "")

# Empty means automatic: cloud when a key is set, otherwise the local Ollama.
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "")

# Long texts are truncated to this many characters.
MAX_CHARS = int(os.getenv("MATCHER_MAX_CHARS", "12000"))

# Low temperature keeps scoring stable between runs.
TEMPERATURE = float(os.getenv("MATCHER_TEMPERATURE", "0.2"))

# How many times to re-ask the model if its JSON is invalid.
MAX_RETRIES = int(os.getenv("MATCHER_RETRIES", "2"))
