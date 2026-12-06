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
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="438" viewBox="0 0 1000 438" role="img" aria-labelledby="title desc">',
             '<title id="title">Public GitHub activity</title>',
             f'<desc id="desc">{total} public events returned by the API in the last 14 UTC days; profile repository excluded.</desc>',
             '<style>.panel{fill:#fff6e9;stroke:#e9c9ae}.head{fill:#57263b}.body{fill:#694653}.grid{stroke:#d9b8a7}.zero{fill:#e2cfc0}@media(prefers-color-scheme:dark){.panel{fill:#281e29;stroke:#754354}.head{fill:#ffe6b3}.body{fill:#f1d8ce}.grid{stroke:#754354}.zero{fill:#654553}}</style>',
             '<defs><linearGradient id="warm" x1="0" x2="0" y1="0" y2="1"><stop stop-color="#F6BC65"/><stop offset="1" stop-color="#C54B39"/></linearGradient></defs>',
             '<rect class="panel" x="1" y="1" width="998" height="436" rx="20" stroke-width="2"/>',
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
    parts.append(f'<text class="body" x="35" y="250" font-size="15">{days[0]:%d %b} - {today:%d %b %Y} UTC | API events, not contribution totals | profile excluded</text></g>')
    parts.append(activity_trail(days, counts))
    parts.append("</svg>")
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

def eligible_projects(repos):
    return [r for r in repos
            if r.get("private") is False and r.get("visibility") == "public"
            and r.get("owner", {}).get("login", "").lower() == USER.lower()
            and r.get("name", "").lower() != USER.lower()
            and re.fullmatch(r"[A-Za-z0-9_.-]+", r.get("name", ""))]

def project_stats(repos):
    projects = eligible_projects(repos)
    stars = sum(int(r.get("stargazers_count") or 0) for r in projects)
    languages = sorted({r["language"] for r in projects if r.get("language")})
    lang_text = ", ".join(html.escape(x) for x in languages) or "Not reported"
    return (f"**Public projects:** {len(projects)} &nbsp; | &nbsp; "
            f"**Stars:** {stars} &nbsp; | &nbsp; **Primary languages:** {lang_text}\n"
            "\n<sub>Public owned repositories only; profile repository excluded. "
            "Languages are each repository's primary language, not a complete language inventory.</sub>")

def download_stats(repos):
    projects = eligible_projects(repos)
    projects.sort(key=lambda r: r["name"].lower())
    lines = ["| Project | Latest stable release | Release asset downloads |",
             "| --- | --- | ---: |"]
    total = 0
    scope = projects[:12]
    for r in scope:
        name = r["name"]
        releases = fetch_pages(f"repos/{USER}/{name}/releases", 2)
        published = [x for x in releases if not x.get("draft") and x.get("published_at")]
        stable = [x for x in published if not x.get("prerelease")]
        stable.sort(key=lambda x: x["published_at"], reverse=True)
        count = sum(int(asset.get("download_count") or 0)
                    for release in published for asset in release.get("assets", []))
        total += count
        repo_url = f"https://github.com/{USER}/{name}/releases"
        label = "No stable release"
        if stable:
            tag = html.escape(str(stable[0].get("tag_name", "release"))).replace("|", "&#124;")
            tag = tag.replace("[", "&#91;").replace("]", "&#93;").replace("\n", " ")
            label = f"[{tag}]({repo_url}/latest)"
        elif published:
            label = f"[Pre-releases]({repo_url})"
        lines.append(f"| [{name}]({repo_url}) | {label} | {count} |")
    if not scope:
        return "_No public project releases found._"
    return "\n".join(lines) + (f"\n\n**Downloads in reported releases:** {total} "
                              "(up to 12 public projects, up to 200 releases per project; draft releases excluded).")

def update_block(content, name, value):
    start, end = f"<!-- MRR:{name}:START -->", f"<!-- MRR:{name}:END -->"
    if content.count(start) != 1 or content.count(end) != 1:
        raise ValueError(f"Expected one pair of {name} markers")
    before, remainder = content.split(start, 1)
    _, after = remainder.split(end, 1)
    return before + start + "\n" + value + "\n" + end + after

def activity_trail(days, counts):
    parts = ['<g font-family="Arial, Helvetica, sans-serif">',
             '<text class="head" x="35" y="289" font-size="21" font-weight="700">MRR activity trail</text>',
             '<text class="body" x="965" y="289" font-size="15" text-anchor="end">Public events only</text>']
    coords = []
    peak = max(1, max((counts[d] for d in days), default=0))
    for i, day in enumerate(days):
        row, col = divmod(i, 7)
        if row:
            col = 6 - col
        x, y = 55 + col * 130, 304 + row * 50
        coords.append((x + 48, y + 20))
        n = counts[day]
        fill = 'class="zero"' if not n else f'fill="{("#F6BC65" if n / peak < .5 else "#C54B39")}"'
        parts.append(f'<rect x="{x}" y="{y}" width="96" height="40" rx="8" {fill}><title>{day.isoformat()}: {n} public events</title></rect>')
        text_fill = 'class="body"' if not n else ('fill="#37182C"' if n / peak < .5 else 'fill="#FFFFFF"')
        parts.append(f'<text x="{x+48}" y="{y+25}" font-size="15" text-anchor="middle" {text_fill}>{day:%d} / {n}</text>')
    route = "M" + " L".join(f"{x} {y}" for x, y in coords)
    parts.append('<style>@media(prefers-reduced-motion:reduce){.mrr-trail-motion{display:none}}</style>')
    parts.append('<g class="mrr-trail-motion" pointer-events="none">')
    parts.append('<g><circle cx="-24" cy="0" r="5" fill="#F4773D" stroke="#37182C" stroke-width="1"/><circle cx="-13" cy="0" r="6" fill="#F6BC65" stroke="#37182C" stroke-width="1"/><circle cx="0" cy="0" r="8" fill="#FFE7A0" stroke="#37182C" stroke-width="2"/><circle cx="3" cy="-2" r="1.5" fill="#37182C"/>')
    parts.append(f'<animateMotion path="{route}" dur="16s" repeatCount="indefinite" rotate="auto" calcMode="linear" keyPoints="0;1;0" keyTimes="0;.5;1"/></g></g>')
    parts.append('<text class="body" x="35" y="418" font-size="14">Day / event count • animated trail is decorative, not extra activity</text></g>')
    return "\n".join(parts)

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
    new_text = update_block(new_text, "STATS", project_stats(repos))
    new_text = update_block(new_text, "DOWNLOADS", download_stats(repos))
    svg = render_activity(events, dt.datetime.now(dt.timezone.utc).date())
    (ROOT / "assets" / "public-activity.svg").write_text(svg, encoding="utf-8")
    readme.write_text(new_text, encoding="utf-8")

if __name__ == "__main__":
    main()
