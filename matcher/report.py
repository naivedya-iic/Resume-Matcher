from .schema import MatchReport


def to_markdown(r: MatchReport) -> str:
    def bullets(items):
        return "\n".join(f"- {i}" for i in items) if items else "- (none)"

    out = [
        f"# Resume match report",
        f"**Score: {r.score}/100 ({r.band})**",
        "",
        r.verdict,
        "",
        "## Summary",
        r.summary or "-",
        "",
        "## Matched skills",
        bullets(r.matched_skills),
        "",
        "## Missing skills",
        bullets(r.missing_skills),
        "",
        "## Strengths",
        bullets(r.strengths),
        "",
        "## Gaps",
        bullets(r.gaps),
        "",
        "## Keywords to add",
        bullets(r.keywords_to_add),
        "",
        "## Suggested bullet rewrites",
    ]
    if r.bullet_rewrites:
        for i, b in enumerate(r.bullet_rewrites, 1):
            out += [
                f"### {i}",
                f"- **Before:** {b.original}",
                f"- **After:** {b.improved}",
                f"- **Why:** {b.why}",
                "",
            ]
    else:
        out.append("- (none)")
    return "\n".join(out)
