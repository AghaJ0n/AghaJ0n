"""Refresh the profile using only public GitHub REST API data."""
import collections
import datetime as dt
import html
import json
import re
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
USER = "AghaJ0n"
PROFILE = f"{USER}/{USER}"
START = "<!-- MRR:RECENT:START -->"
END = "<!-- MRR:RECENT:END -->"

def fetch_pages(endpoint, max_pages):
    results = []
    for page in range(1, max_pages + 1):
        sep = "&" if "?" in endpoint else "?"
        req = urllib.request.Request(
            f"https://api.github.com/{endpoint}{sep}per_page=100&page={page}",
            headers={"Accept": "application/vnd.github+json",
                     "User-Agent": "MRR-public-profile-refresh",
                     "X-GitHub-Api-Version": "2022-11-28"},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            items = json.load(resp)
            if not isinstance(items, list):
                raise ValueError("Unexpected API response")
            results.extend(items)
            more = 'rel="next"' in resp.headers.get("Link", "")
        if not more:
            break
    return results

def render_activity(events, today):
    days = [today - dt.timedelta(days=i) for i in reversed(range(14))]
    counts = collections.Counter()
    seen = set()
    for e in events:
        if e.get("public") is not True:
            continue
        if e.get("repo", {}).get("name", "").lower() == PROFILE.lower():
            continue
        if e.get("id") in seen:
            continue
        seen.add(e.get("id"))
        day = dt.date.fromisoformat(e["created_at"][:10])
        if day in days:
            counts[day] += 1
    total = sum(counts.values())
    top = max(1, max(counts.values(), default=0))
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="270" viewBox="0 0 1000 270" role="img" aria-labelledby="title desc">',
             '<title id="title">Public GitHub activity</title>',
             f'<desc id="desc">{total} public events returned by the API in the last 14 UTC days; profile repository excluded.</desc>',
             '<style>.panel{fill:#fff6e9;stroke:#e9c9ae}.head{fill:#57263b}.body{fill:#694653}.grid{stroke:#d9b8a7}.zero{fill:#e2cfc0}@media(prefers-color-scheme:dark){.panel{fill:#281e29;stroke:#754354}.head{fill:#ffe6b3}.body{fill:#f1d8ce}.grid{stroke:#754354}.zero{fill:#654553}}</style>',
             '<defs><linearGradient id="warm" x1="0" x2="0" y1="0" y2="1"><stop stop-color="#F6BC65"/><stop offset="1" stop-color="#C54B39"/></linearGradient></defs>',
             '<rect class="panel" x="1" y="1" width="998" height="268" rx="20" stroke-width="2"/>',
             '<g font-family="Arial, Helvetica, sans-serif">',
             '<text class="head" x="35" y="39" font-size="26" font-weight="700">Public activity / 14 days</text>',
             f'<text class="head" x="965" y="39" text-anchor="end" font-size="26" font-weight="700">{total} events</text>',
             '<path class="grid" d="M37 196H963" fill="none"/>']
    for i, day in enumerate(days):
        n = counts[day]
        x = 43 + i * 66
        height = max(4, round(n / top * 105))
        fill = 'fill="url(#warm)"' if n else 'class="zero"'
        parts.append(f'<rect x="{x}" y="{196-height}" width="46" height="{height}" rx="5" {fill}><title>{day.isoformat()}: {n} public events</title></rect>')
        if n:
            parts.append(f'<text class="body" x="{x+23}" y="{188-height}" font-size="15" text-anchor="middle">{n}</text>')
        parts.append(f'<text class="body" x="{x+23}" y="218" font-size="14" text-anchor="middle">{day:%d}</text>')
    parts.append(f'<text class="body" x="35" y="250" font-size="15">{days[0]:%d %b} - {today:%d %b %Y} UTC | API events, not contribution totals | profile excluded</text></g></svg>')
    return "\n".join(parts) + "\n"

def recent_repos(repos):
    eligible = []
    for r in repos:
        name = r.get("name", "")
        if r.get("private") is not False or r.get("visibility") != "public":
            continue
        if r.get("owner", {}).get("login", "").lower() != USER.lower():
            continue
        if name.lower() == USER.lower() or not re.fullmatch(r"[A-Za-z0-9_.-]+", name):
            continue
        eligible.append(r)
    eligible.sort(key=lambda r: r.get("pushed_at") or "", reverse=True)
    lines = []
    for r in eligible[:5]:
        date = r.get("pushed_at")
        date = date[:10] if date and re.fullmatch(r"\d{4}-\d{2}-\d{2}T.*", date) else "not available"
        name = r["name"]
        lines.append(f"- [{name}](https://github.com/{USER}/{name}) — last push: {date}")
    return "\n".join(lines) or "_No other public repositories returned._"

def main():
    events = fetch_pages(f"users/{USER}/events/public", 3)
    repos = fetch_pages(f"users/{USER}/repos?type=owner&sort=pushed&direction=desc", 10)
    readme = ROOT / "README.md"
    content = readme.read_text(encoding="utf-8")
    if content.count(START) != 1 or content.count(END) != 1:
        raise ValueError("Expected exactly one pair of README markers")
    before, remainder = content.split(START, 1)
    _, after = remainder.split(END, 1)
    new_text = before + START + "\n" + recent_repos(repos) + "\n" + END + after
    svg = render_activity(events, dt.datetime.now(dt.timezone.utc).date())
    (ROOT / "assets" / "public-activity.svg").write_text(svg, encoding="utf-8")
    readme.write_text(new_text, encoding="utf-8")

if __name__ == "__main__":
    main()
