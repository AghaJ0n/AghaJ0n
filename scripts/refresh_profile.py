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
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="482" viewBox="0 0 1000 482" role="img" aria-labelledby="title desc">',
             '<title id="title">Public GitHub activity</title>',
             f'<desc id="desc">{total} public events returned by the API in the last 14 UTC days; profile repository excluded.</desc>',
             '<style>.panel{fill:#fff6e9;stroke:#e9c9ae}.head{fill:#57263b}.body{fill:#694653}.grid{stroke:#d9b8a7}.zero{fill:#e2cfc0}@media(prefers-color-scheme:dark){.panel{fill:#281e29;stroke:#754354}.head{fill:#ffe6b3}.body{fill:#f1d8ce}.grid{stroke:#754354}.zero{fill:#654553}}</style>',
             '<defs><linearGradient id="warm" x1="0" x2="0" y1="0" y2="1"><stop stop-color="#F6BC65"/><stop offset="1" stop-color="#C54B39"/></linearGradient></defs>',
             '<rect class="panel" x="1" y="1" width="998" height="480" rx="20" stroke-width="2"/>',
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
    total = sum(counts[d] for d in days)
    mood = "Quiet mode" if total == 0 else ("Warming up" if total < 5 else "Active trail")
    scale = 1 if total < 5 else 1.12
    duration = 20 if total == 0 else (18 if total < 5 else 15)
    parts = ['<g font-family="Arial, Helvetica, sans-serif">',
             '<text class="head" x="35" y="289" font-size="24" font-weight="700">AghaTrail</text>',
             f'<text class="body" x="965" y="289" font-size="17" text-anchor="end">{mood} | {total} public events</text>']
    peak = max(1, max((counts[d] for d in days), default=0))
    for i, day in enumerate(days):
        row, col = divmod(i, 7)
        if row:
            col = 6 - col
        x, y = 55 + col * 130, 328 + row * 68
        n = counts[day]
        fill = 'class="zero"' if not n else f'fill="{("#F6BC65" if n / peak < .5 else "#C54B39")}"'
        parts.append(f'<rect x="{x}" y="{y}" width="96" height="40" rx="8" {fill}><title>{day.isoformat()}: {n} public events</title></rect>')
        text_fill = 'class="body"' if not n else ('fill="#37182C"' if n / peak < .5 else 'fill="#FFFFFF"')
        parts.append(f'<text x="{x+48}" y="{y+25}" font-size="15" text-anchor="middle" {text_fill}>{day:%d} / {n}</text>')
    route = "M103 316 H883 Q912 316 912 344 V356 Q912 384 883 384 H103 Q74 384 74 356 V344 Q74 316 103 316 Z"
    parts.append('<defs><linearGradient id="aghaBody" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#FFE7A0"/><stop offset="1" stop-color="#F6A34B"/></linearGradient><linearGradient id="aghaHead" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#FFF1C2"/><stop offset="1" stop-color="#FFB64E"/></linearGradient></defs>')
    parts.append(f'<path d="{route}" fill="none" stroke="#E4A36B" stroke-width="2" stroke-dasharray="3 7" opacity=".45"/>')
    parts.append('<style>.agha-still{display:none}@media(prefers-reduced-motion:reduce){.agha-moving{display:none}.agha-still{display:inline}}</style>')
    head = ('<circle r="16" fill="url(#aghaHead)" stroke="#783844" stroke-width="1.7"/>'
            '<path d="M-5 -14 Q-9 -21 -13 -18 M5 -14 Q9 -21 13 -18" fill="none" stroke="#783844" stroke-width="1.7" stroke-linecap="round"/>'
            '<circle cx="-13" cy="-18" r="2.5" fill="#F6BC65"/><circle cx="13" cy="-18" r="2.5" fill="#F6BC65"/>'
            '<ellipse cx="-5.5" cy="-3" rx="2.7" ry="3.5" fill="#482438"/><ellipse cx="5.5" cy="-3" rx="2.7" ry="3.5" fill="#482438"/>'
            '<circle cx="-6" cy="-4" r=".9" fill="#FFF6E6"/><circle cx="5" cy="-4" r=".9" fill="#FFF6E6"/>'
            '<ellipse cx="-10" cy="4" rx="3.1" ry="2" fill="#EF795D" opacity=".8"/><ellipse cx="10" cy="4" rx="3.1" ry="2" fill="#EF795D" opacity=".8"/>'
            '<path d="M-4 5 Q0 10 4 5" fill="none" stroke="#783844" stroke-width="1.7" stroke-linecap="round"/>')
    if total >= 5:
        head = '<circle r="21" fill="none" stroke="#F6BC65" stroke-width="2" opacity=".65"/>' + head
    parts.append('<g class="agha-moving" pointer-events="none">')
    # Each segment follows the same closed path with a time offset.
    for i, radius in enumerate((6, 8, 10, 12)):
        delay = (i + 1) * duration / 110
        parts.append(f'<g><circle r="{radius}" fill="url(#aghaBody)" stroke="#783844" stroke-width="1.4"/><circle cx="-2" cy="-3" r="2" fill="#FFF1C2" opacity=".7"/><animateMotion path="{route}" dur="{duration}s" begin="-{delay:.3f}s" repeatCount="indefinite" calcMode="paced"/></g>')
    parts.append(f'<g><g transform="scale({scale})">{head}<animateTransform attributeName="transform" type="translate" values="0 0;0 -2;0 0" dur="1.4s" repeatCount="indefinite" additive="sum"/></g><animateMotion path="{route}" dur="{duration}s" begin="-{5 * duration / 110:.3f}s" repeatCount="indefinite" calcMode="paced"/></g></g>')
    parts.append(f'<g class="agha-still" transform="translate(200 316)" pointer-events="none"><circle cx="-42" r="6" fill="url(#aghaBody)"/><circle cx="-30" r="8" fill="url(#aghaBody)"/><circle cx="-16" r="10" fill="url(#aghaBody)"/>{head}</g>')
    parts.append('<text class="body" x="35" y="462" font-size="14">Day / event count | AghaTrail is a decorative mascot, not extra activity</text></g>')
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
