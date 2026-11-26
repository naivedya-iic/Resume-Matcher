"""Command-line version.

Usage:
    python cli.py resume.pdf job.txt
    python cli.py resume.docx job.pdf --model qwen2.5:7b --out report.md

If the OLLAMA_API_KEY environment variable is set, the analysis runs on Ollama cloud;
otherwise it uses the local Ollama.
"""
import argparse
import sys
from pathlib import Path

from matcher import analyze
from matcher.engine import AnalysisError, default_model, is_cloud, resolve_host
from matcher.extract import extract_text
from matcher.report import to_markdown


def main() -> int:
    p = argparse.ArgumentParser(description="Match a resume against a job description (Ollama).")
    p.add_argument("resume", help="resume file (.pdf, .docx, .txt)")
    p.add_argument("job", help="job description file (.pdf, .docx, .txt)")
    p.add_argument("--model", help="model name (default depends on local vs cloud)")
    p.add_argument("--out", help="save the report to this .md file")
    args = p.parse_args()

    try:
        resume = extract_text(args.resume, Path(args.resume).read_bytes())
        job = extract_text(args.job, Path(args.job).read_bytes())
        model = args.model or default_model()
        where = "Ollama cloud" if is_cloud(resolve_host()) else "local Ollama"
        print(f"Analyzing with {model} on {where} ...", file=sys.stderr)
        report = analyze(resume, job, model=model)
    except (OSError, ValueError, AnalysisError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1

    md = to_markdown(report)
    if args.out:
        Path(args.out).write_text(md, encoding="utf-8")
        print(f"Saved to {args.out}", file=sys.stderr)
    print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
