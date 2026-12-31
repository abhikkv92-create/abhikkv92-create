#!/usr/bin/env python3
"""Redraw the night-city profile. Run: python3 night.py  (needs `gh auth login`). Totals only for private repos."""

import base64, datetime, html, json, math, random, subprocess, textwrap, urllib.request
from pathlib import Path

QUERY = (
    "query{viewer{login name avatarUrl(size:240) followers{totalCount} "
    "repositories(first:100,ownerAffiliations:OWNER,isFork:false){pageInfo{hasNextPage} "
    "nodes{name description isPrivate url primaryLanguage{name color} releases{totalCount} "
    "pullRequests{totalCount} defaultBranchRef{target{... on Commit{history{totalCount}}}} "
    "languages(first:20){edges{node{name color}}}}} "
    "contributionsCollection{contributionCalendar{totalContributions "
    "weeks{contributionDays{date contributionCount weekday}}}}}}"
)
CHIPS = [
    "TypeScript", "Laravel", "React", "Node.js", "Django", "Tailwind CSS", "Vite",
    "PostgreSQL", "MySQL", "Docker", "GitHub Actions", "Playwright", "Linux", "Proxmox", "Tailscale",
]
SKIP_LANGS, NEON = {"Dockerfile", "TeX"}, ("#22d3ee", "#2dd4bf", "#a855f7")
CSS = (
    ".h{font-family:system-ui,-apple-system,Segoe UI,sans-serif}.m{font-family:ui-monospace,SFMono-Regular,Menlo,monospace}"
    "@keyframes tw{0%,100%{opacity:.95}50%{opacity:.35}}@keyframes bk{0%,100%{opacity:1}50%{opacity:.3}}"
    ".tw{animation:tw 3.4s ease-in-out infinite}.tw2{animation:tw 4.9s ease-in-out infinite}.bk{animation:bk 1.8s ease-in-out infinite}"
    "@media(prefers-reduced-motion:reduce){.tw,.tw2,.bk{animation:none}}"
)

esc = lambda s: html.escape(str(s), True)
txt = lambda x, y, s, cls="h", sz=14, fill="#ffffff", ex="": f'<text x="{x:.1f}" y="{y:.1f}" class="{cls}" font-size="{sz}" fill="{fill}"{ex}>{esc(s)}</text>'

def fetch_viewer():
    return json.loads(subprocess.check_output(["gh", "api", "graphql", "-f", f"query={QUERY}"], text=True))["data"]["viewer"]

def fetch_avatar_uri(url):
    with urllib.request.urlopen(url, timeout=20) as r:
        return f"data:{r.headers.get_content_type() or 'image/png'};base64,{base64.b64encode(r.read()).decode('ascii')}"

def wrap_lines(text, width=39, max_lines=3):
    clean = " ".join((text or "").split())
    lines = textwrap.wrap(clean, width=width, break_long_words=True) if clean else []
    return lines if len(lines) <= max_lines else lines[: max_lines - 1] + [lines[max_lines - 1][: width - 1].rstrip(" .,;:-") + "…"]

def svg_doc(w, h, body, extra_defs=""):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}"><defs>'
        '<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#0a0420"/><stop offset="100%" stop-color="#2a1158"/></linearGradient>'
        f'<clipPath id="card"><rect width="{w}" height="{h}" rx="16"/></clipPath>'
        '<filter id="gl" x="-40%" y="-40%" width="180%" height="180%"><feGaussianBlur stdDeviation="3" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>'
        f'{extra_defs}</defs><style>{CSS}</style><g clip-path="url(#card)"><rect width="{w}" height="{h}" rx="16" fill="url(#sky)"/>{body}</g>'
        f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="16" fill="none" stroke="#a855f7" stroke-opacity=".35"/></svg>'
    )

def stars(w, h, count, seed, y_max=None):
    rng, limit, out = random.Random(seed), y_max or int(h * 0.72), []
    for i in range(count):
        x, y, r = rng.uniform(14, w - 14), rng.uniform(12, limit), rng.choice((0.7, 0.9, 1.1, 1.3))
        col = "#fde68a" if i % 9 == 0 else ("#b9a8ff" if i % 4 == 0 else "#ffffff")
        cls = f' class="{"tw" if i % 2 == 0 else "tw2"}" style="animation-delay:{rng.uniform(0, 4):.1f}s"' if i % 3 == 0 else ""
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{col}" fill-opacity=".8"{cls}/>')
    return "".join(out)

def iso_box(cx, cy, rx, ry, h, top_col, rng, beacon=False, win_cols=2):
    lx, rxp, ty = cx - rx, cx + rx, cy - h
    parts = [
        f'<polygon points="{lx:.1f},{ty:.1f} {cx:.1f},{ty + ry:.1f} {cx:.1f},{cy + ry:.1f} {lx:.1f},{cy:.1f}" fill="#24135a"/>'
        f'<polygon points="{cx:.1f},{ty + ry:.1f} {rxp:.1f},{ty:.1f} {rxp:.1f},{cy:.1f} {cx:.1f},{cy + ry:.1f}" fill="#170b3d"/>'
        f'<polygon points="{cx:.1f},{ty - ry:.1f} {rxp:.1f},{ty:.1f} {cx:.1f},{ty + ry:.1f} {lx:.1f},{ty:.1f}" fill="{top_col}"/>'
    ]
    rows, wr = int((h - 6) // 9), max(1.1, min(1.8, rx * 0.11))
    for ri in range(rows if win_cols > 0 else 0):
        v = (ri + 0.65) / (rows + 0.35)
        for ci in range(win_cols):
            u = (ci + 0.5) / win_cols
            for side in (0, 1):
                if rng.random() >= 0.45:
                    wx, wy = (lx if side == 0 else cx) + u * rx, (ty + u * ry if side == 0 else ty + ry - u * ry) + v * h
                    cls = f' class="tw" style="animation-delay:{rng.uniform(0, 3.5):.1f}s"' if rng.random() < 0.28 else ""
                    parts.append(f'<rect x="{wx - wr:.1f}" y="{wy - wr:.1f}" width="{wr * 2:.1f}" height="{wr * 2:.1f}" rx=".4" fill="#fde68a"{cls}/>')
    if beacon:
        by = ty - ry - 7
        parts.append(f'<line x1="{cx:.1f}" y1="{ty - ry:.1f}" x2="{cx:.1f}" y2="{by:.1f}" stroke="#b9a8ff" stroke-width="1"/><circle cx="{cx:.1f}" cy="{by:.1f}" r="2.5" fill="#fb3b64" filter="url(#gl)" class="bk" style="animation-delay:{rng.uniform(0, 1.8):.1f}s"/>')
    return "".join(parts)

def make_hero(login, name, avatar_uri):
    rng, mx, my, mr = random.Random(101), 752, 108, 54
    defs = (
        '<radialGradient id="mh"><stop offset="0%" stop-color="#fde68a" stop-opacity=".5"/><stop offset="55%" stop-color="#22d3ee" stop-opacity=".2"/>'
        f'<stop offset="100%" stop-color="#22d3ee" stop-opacity="0"/></radialGradient><clipPath id="av"><circle cx="{mx}" cy="{my}" r="{mr}"/></clipPath>'
    )
    specs = [
        (72, 290, 18, 7, 50, 2), (186, 290, 20, 8, 62, 1), (312, 290, 18, 7, 58, 0), (450, 290, 20, 8, 74, 2),
        (592, 290, 20, 8, 114, 1), (730, 290, 20, 8, 86, 2), (42, 296, 20, 8, 56, 0), (96, 299, 18, 7, 42, 1),
        (154, 297, 22, 9, 64, 2), (216, 300, 18, 7, 46, 0), (278, 298, 20, 8, 54, 1), (344, 297, 22, 9, 66, 2),
        (414, 300, 20, 8, 52, 0), (484, 297, 24, 10, 82, 1), (558, 296, 22, 9, 104, 0), (626, 299, 24, 10, 118, 2),
        (696, 300, 22, 9, 90, 1), (764, 299, 24, 10, 72, 0), (830, 297, 22, 9, 96, 2),
    ]
    skyline = "".join(iso_box(cx, cy, rx, ry, h, NEON[ci], rng, beacon=h >= 96, win_cols=3) for cx, cy, rx, ry, h, ci in sorted(specs, key=lambda b: b[1]))
    body = (
        stars(880, 300, 62, 11, 210) + f'<circle cx="{mx}" cy="{my}" r="102" fill="url(#mh)"/>'
        + f'<circle cx="{mx}" cy="{my}" r="{mr + 3}" fill="none" stroke="#fde68a" stroke-width="2.5" filter="url(#gl)"/>'
        + f'<image href="{esc(avatar_uri)}" x="{mx - mr}" y="{my - mr}" width="{mr * 2}" height="{mr * 2}" clip-path="url(#av)" preserveAspectRatio="xMidYMid slice"/>'
        + skyline + txt(44, 66, f"@{login}", "m", 16, "#22d3ee")
        + txt(44, 118, name, "h", 44, "#ffffff", ' font-weight="800"')
        + txt(44, 156, "I turn everyday problems into working software", "h", 18, "#ffffff")
        + txt(44, 186, "School ERP · Housing-society software · AI agent tooling", "m", 13, "#b9a8ff")
    )
    return svg_doc(880, 300, body, defs)

def make_city(weeks, total_contrib):
    first = next((i for i, w in enumerate(weeks) if any(d["contributionCount"] for d in w["contributionDays"])), 0)
    weeks = weeks[max(0, min(first - 1, len(weeks) - 20)):]
    since = datetime.date.fromisoformat(weeks[0]["contributionDays"][0]["date"]).strftime("%b %Y")
    rng, n_w, n_d, max_h, ratio = random.Random(202), len(weeks), 7, 105.0, 0.45
    span = max(1, (n_w - 1) + (n_d - 1))
    sx = min((880 - 64) / (span + 2), (440 - 48 - max_h) / ((span + 2) * ratio))
    sy, rx, ry = sx * ratio, sx * 0.86, sx * ratio * 0.86
    ox, oy = (880 - (span * sx + 2 * rx)) / 2 + rx, 440 - 24 - (n_d - 1) * sy - ry
    max_c = max((d["contributionCount"] for w in weeks for d in w["contributionDays"]), default=0) or 1
    cells = []
    for wi in range(n_w - 1, -1, -1):
        for day in sorted(weeks[wi]["contributionDays"], key=lambda d: d["weekday"]):
            wd, c, cx, cy = day["weekday"], day["contributionCount"], ox + (wi + day["weekday"]) * sx, oy + (day["weekday"] - wi) * sy
            if c <= 0:
                cells.append(f'<polygon points="{cx:.1f},{cy - ry:.1f} {cx + rx:.1f},{cy:.1f} {cx:.1f},{cy + ry:.1f} {cx - rx:.1f},{cy:.1f}" fill="#140933" stroke="#2c1668" stroke-width=".6"/>')
            else:
                frac = math.sqrt(c) / math.sqrt(max_c)
                h, col = 8 + frac * (max_h - 8), (NEON[0] if frac >= 0.45 else (NEON[1] if frac >= 0.24 else NEON[2]))
                cells.append(iso_box(cx, cy, rx, ry, h, col, rng, beacon=frac >= 0.85, win_cols=1 if h >= 22 else 0))
    return svg_doc(880, 440, stars(880, 440, 70, 22, 300)
        + txt(36, 46, "A YEAR OF CONTRIBUTIONS AS A NIGHT CITY", "h", 20, "#ffffff", ' font-weight="800"')
        + txt(36, 68, f"every tower is a day · since {since}", "m", 13, "#b9a8ff") + "".join(cells)
        + txt(844, 422, f"{total_contrib:,} contributions", "m", 12, "#b9a8ff", ' text-anchor="end"'))

def make_stats(stats, as_of):
    items = [
        ("private repos", stats["priv"]), ("public repos", stats["pub"]), ("commits", stats["commits"]), ("pull requests", stats["prs"]),
        ("releases", stats["releases"]), ("contributions (1y)", stats["contrib"]), ("longest streak (days)", stats["streak"]), ("active days", stats["active"]),
    ]
    tiles = "".join(
        f'<rect x="{32 + (i % 4) * 208}" y="{74 + (i // 4) * 90}" width="192" height="74" rx="12" fill="#130833" fill-opacity=".86" stroke="{NEON[i % 3]}" stroke-width="1.4"/>'
        + txt(48 + (i % 4) * 208, 112 + (i // 4) * 90, f"{val:,}", "h", 26, "#ffffff", ' font-weight="800"')
        + txt(48 + (i % 4) * 208, 133 + (i // 4) * 90, label, "m", 11.5, "#b9a8ff")
        for i, (label, val) in enumerate(items)
    )
    return svg_doc(880, 266, stars(880, 266, 36, 33, 240) + txt(32, 48, "AFTER HOURS", "h", 22, "#ffffff", ' font-weight="800"')
        + txt(848, 48, f"as of {as_of}", "m", 12, "#b9a8ff", ' text-anchor="end"') + tiles)

def make_stack(top_langs):
    rng, max_lc, step = random.Random(404), max((c for _, c in top_langs), default=1) or 1, 816 / max(1, len(top_langs))
    bldgs = "".join(
        iso_box(32 + step * (i + 0.5), 188, 20, 8, 20 + (cnt / max_lc) * 80, NEON[i % 3], rng, beacon=(i == 0), win_cols=2)
        + txt(32 + step * (i + 0.5), 214, lang if len(lang) <= 12 else lang[:11] + "…", "h", 12, "#ffffff", ' text-anchor="middle" font-weight="700"')
        + txt(32 + step * (i + 0.5), 230, f'{cnt} repo{"s" if cnt != 1 else ""}', "m", 11, "#b9a8ff", ' text-anchor="middle"')
        for i, (lang, cnt) in enumerate(top_langs)
    )
    chips, cx, cy = [], 32.0, 256.0
    for i, chip in enumerate(CHIPS):
        cw = len(chip) * 7.2 + 24
        if cx + cw > 848:
            cx, cy = 32.0, cy + 36
        chips.append(f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{cw:.1f}" height="26" rx="13" fill="#130833" stroke="{NEON[i % 3]}" stroke-width="1.2"/>'
            + txt(cx + cw / 2, cy + 17, chip, "m", 11.5, "#ffffff", ' text-anchor="middle"'))
        cx += cw + 10
    return svg_doc(880, 338, stars(880, 338, 44, 44, 240) + txt(32, 46, "BUILT WITH", "h", 22, "#ffffff", ' font-weight="800"') + bldgs + "".join(chips))

def make_repo(repo, idx):
    rng, lang = random.Random(500 + idx), repo.get("primaryLanguage") or {}
    name = repo["name"] if len(repo["name"]) <= 30 else repo["name"][:29] + "…"
    lname, lcol = lang.get("name") or "", lang.get("color") or "#22d3ee"
    mini = (
        iso_box(336, 166, 13, 5, 34 + (idx * 7) % 18, NEON[(idx + 2) % 3], rng, win_cols=2)
        + iso_box(398, 166, 14, 5.5, 40 + (idx * 5) % 20, NEON[(idx + 1) % 3], rng, win_cols=2)
        + iso_box(366, 169, 15, 6, 52 + (idx * 11) % 24, NEON[idx % 3], rng, beacon=True, win_cols=2)
    )
    dsvg = "".join(txt(24, 70 + i * 20, ln, "h", 13, "#b9a8ff") for i, ln in enumerate(wrap_lines(repo.get("description") or "")))
    lsvg = (f'<circle cx="30" cy="144" r="5" fill="{esc(lcol)}"/>' + txt(42, 148, lname, "m", 12, "#ffffff")) if lname else ""
    return svg_doc(432, 170, stars(432, 170, 22, 500 + idx, 108) + mini + txt(24, 42, name, "h", 19, "#ffffff", ' font-weight="800"') + dsvg + lsvg)

def collect(viewer):
    login, rconn = viewer["login"], viewer["repositories"]
    assert not rconn["pageInfo"]["hasNextPage"], "repositories pagination required"
    repos = [r for r in rconn["nodes"] if r["name"].lower() != login.lower()]
    commits = lambda r: (((r.get("defaultBranchRef") or {}).get("target") or {}).get("history") or {}).get("totalCount", 0)
    pub = sorted((r for r in repos if not r["isPrivate"]), key=lambda r: (-commits(r), r["name"].lower()))
    lang_counts = {}
    for r in repos:
        for lg in {e["node"]["name"] for e in (r.get("languages") or {}).get("edges", [])} - SKIP_LANGS:
            lang_counts[lg] = lang_counts.get(lg, 0) + 1
    top_langs = sorted(lang_counts.items(), key=lambda x: (-x[1], x[0].lower()))[:8]
    cal = viewer["contributionsCollection"]["contributionCalendar"]
    days = sorted((d for w in cal["weeks"] for d in w["contributionDays"]), key=lambda d: d["date"])
    streak = cur = active = 0
    for d in days:
        active, cur = (active + 1, cur + 1) if d["contributionCount"] > 0 else (active, 0)
        streak = max(streak, cur)
    stats = {
        "priv": sum(1 for r in repos if r["isPrivate"]), "pub": len(pub), "commits": sum(commits(r) for r in repos),
        "prs": sum((r.get("pullRequests") or {}).get("totalCount", 0) for r in repos),
        "releases": sum((r.get("releases") or {}).get("totalCount", 0) for r in repos),
        "contrib": cal["totalContributions"], "streak": streak, "active": active,
    }
    return stats, top_langs, pub, cal["weeks"], (days[-1]["date"] if days else datetime.date.today().isoformat())

def main():
    viewer = fetch_viewer()
    login, name = viewer["login"], viewer.get("name") or viewer["login"]
    stats, top_langs, pub, weeks, as_of = collect(viewer)
    avatar_uri, assets = fetch_avatar_uri(viewer["avatarUrl"]), Path("assets")
    assets.mkdir(exist_ok=True)
    for old in assets.glob("*.svg"):
        old.unlink()
    for fname, content in [
        ("hero.svg", make_hero(login, name, avatar_uri)), ("city.svg", make_city(weeks, stats["contrib"])),
        ("stats.svg", make_stats(stats, as_of)), ("stack.svg", make_stack(top_langs)),
        *((f"repo-{i}.svg", make_repo(r, i)) for i, r in enumerate(pub)),
    ]:
        (assets / fname).write_text(content, "utf-8")
    flw, top_str = (viewer.get("followers") or {}).get("totalCount", 0), ", ".join(f"{lg} ({c})" for lg, c in top_langs)
    cards = "\n".join(f'<a href="{esc(r["url"])}"><img src="assets/repo-{i}.svg" width="49%" alt="{esc(r["name"])}"></a>' for i, r in enumerate(pub))
    readme = "\n\n".join(filter(None, [
        f'<p><img src="assets/hero.svg" width="100%" alt="{esc(name)} (@{esc(login)}) — {flw} followers, {stats["pub"]} public repos"></p>',
        f'<p><img src="assets/city.svg" width="100%" alt="{stats["contrib"]} contributions in the last year, {stats["active"]} active days, {stats["streak"]}-day longest streak"></p>',
        f'<p><img src="assets/stats.svg" width="100%" alt="After hours: {stats["priv"]} private repos, {stats["pub"]} public repos, {stats["commits"]} commits, {stats["prs"]} pull requests, {stats["releases"]} releases"></p>',
        f'<p><img src="assets/stack.svg" width="100%" alt="Built with: {esc(top_str)}; {esc(', '.join(CHIPS))}"></p>',
        "## Skyline landmarks", f"<p>\n{cards}\n</p>" if cards else "", "<sub>Night city drawn from my own GitHub data</sub>",
    ])) + "\n"
    Path("README.md").write_text(readme, "utf-8")
    print(f"@{login}: {stats}")

if __name__ == "__main__":
    main()
