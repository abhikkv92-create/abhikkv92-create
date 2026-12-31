#!/usr/bin/env python3
"""Build blueprint-CAD SVG stats for a public GitHub profile README.

Standard library only. Run from the repository root (or anywhere; paths are
resolved relative to this script): python3 build.py
"""

import datetime as dt
import html
import json
import math
import re
import subprocess
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

WIDTH = 880
LANG_EXCLUDE = {"Dockerfile", "TeX"}
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN",
          "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
CHIPS = [
    "TypeScript", "Laravel", "React", "Node.js", "Django", "Tailwind CSS", "Vite",
    "PostgreSQL", "MySQL", "Docker", "GitHub Actions", "Playwright",
    "Vitest", "Linux", "Proxmox", "Tailscale",
]
THEMES = {
    "dark": {
        "bg": "#0b1f3a",
        "grid": "#16345c",
        "card": "#0f2a4d",
        "line": "#4ea8ff",
        "text": "#eaf4ff",
        "muted": "#8fb6dd",
        "bar": "#38bdf8",
    },
    "light": {
        "bg": "#f3f8ff",
        "grid": "#dbe8fa",
        "card": "#ffffff",
        "line": "#1d5fbf",
        "text": "#0b1f3a",
        "muted": "#4a6890",
        "bar": "#1d6fd6",
    },
}

QUERY = """
query {
  viewer {
    login
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false) {
      pageInfo { hasNextPage }
      nodes {
        name
        isPrivate
        releases { totalCount }
        pullRequests { totalCount }
        defaultBranchRef {
          target {
            ... on Commit {
              history { totalCount }
            }
          }
        }
        languages(first: 20) {
          edges { node { name color } }
        }
      }
    }
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""

STATS_RE = re.compile(r"<!--stats:start-->.*?<!--stats:end-->", re.DOTALL)


def _count(node, *keys):
    cur = node
    for key in keys:
        if not isinstance(cur, dict):
            return 0
        cur = cur.get(key)
    return int(cur) if isinstance(cur, (int, float)) and not isinstance(cur, bool) else 0


def _fmt(value):
    return f"{int(value):,}"


def fetch_viewer():
    cmd = ["gh", "api", "graphql", "-f", f"query={QUERY}"]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    except FileNotFoundError as exc:
        raise SystemExit("gh CLI not found") from exc
    if proc.returncode != 0:
        raise SystemExit(f"gh api graphql failed (exit {proc.returncode})")
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise SystemExit("gh api graphql returned invalid JSON") from exc
    if payload.get("errors"):
        # Never echo raw GraphQL errors; they can contain repository fields.
        raise SystemExit("gh api graphql returned GraphQL errors")
    try:
        return payload["data"]["viewer"]
    except (KeyError, TypeError) as exc:
        raise SystemExit("unexpected GraphQL response shape") from exc


def _month_keys(as_of):
    end = as_of.year * 12 + (as_of.month - 1)
    result = []
    for offset in range(11, -1, -1):
        y, m = divmod(end - offset, 12)
        result.append((y, m + 1))
    return result


def compute_stats(viewer, as_of=None):
    if as_of is None:
        as_of = dt.datetime.now(dt.timezone.utc).date()
    if isinstance(as_of, str):
        as_of = dt.date.fromisoformat(as_of)

    login = viewer.get("login") or ""
    repos_conn = viewer.get("repositories") or {}
    page_info = repos_conn.get("pageInfo") or {}
    assert page_info.get("hasNextPage") is False, (
        "repository pagination incomplete: hasNextPage must be false"
    )
    nodes = repos_conn.get("nodes") or []

    private_repos = 0
    public_repos = 0
    commits = 0
    pull_requests = 0
    releases = 0
    lang_counts = {}
    lang_colors = {}

    for repo in nodes:
        if not isinstance(repo, dict):
            continue
        if repo.get("name") == login:
            continue
        if repo.get("isPrivate"):
            private_repos += 1
        else:
            public_repos += 1
        releases += _count(repo, "releases", "totalCount")
        pull_requests += _count(repo, "pullRequests", "totalCount")
        commits += _count(repo, "defaultBranchRef", "target", "history", "totalCount")

        edges = (repo.get("languages") or {}).get("edges") or []
        seen = set()
        for edge in edges:
            node = (edge or {}).get("node") or {}
            name = node.get("name")
            if not name or name in LANG_EXCLUDE or name in seen:
                continue
            seen.add(name)
            lang_counts[name] = lang_counts.get(name, 0) + 1
            color = node.get("color")
            if color and not lang_colors.get(name):
                lang_colors[name] = color

    ordered = sorted(lang_counts.items(), key=lambda item: (-item[1], item[0].lower(), item[0]))
    languages = [
        {"name": name, "repos": count, "color": lang_colors.get(name)}
        for name, count in ordered[:8]
    ]

    calendar = (
        (viewer.get("contributionsCollection") or {}).get("contributionCalendar") or {}
    )
    day_counts = {}
    for week in calendar.get("weeks") or []:
        for day in (week or {}).get("contributionDays") or []:
            day = day or {}
            date_s = day.get("date")
            if not date_s:
                continue
            try:
                day_date = dt.date.fromisoformat(date_s)
            except ValueError:
                continue
            count = day.get("contributionCount")
            count = int(count) if isinstance(count, (int, float)) and not isinstance(count, bool) else 0
            day_counts[day_date] = max(day_counts.get(day_date, 0), count)

    active_days = sum(1 for count in day_counts.values() if count > 0)
    total_contributions = calendar.get("totalContributions")
    if not isinstance(total_contributions, (int, float)) or isinstance(total_contributions, bool):
        total_contributions = sum(day_counts.values())
    total_contributions = int(total_contributions)

    month_keys = _month_keys(as_of)
    month_totals = {key: 0 for key in month_keys}
    for day_date, count in day_counts.items():
        key = (day_date.year, day_date.month)
        if key in month_totals:
            month_totals[key] += count
    months = [
        (MONTHS[month - 1], month_totals[(year, month)])
        for year, month in month_keys
    ]

    return {
        "as_of": as_of.isoformat(),
        "private_repos": private_repos,
        "public_repos": public_repos,
        "commits": commits,
        "pull_requests": pull_requests,
        "releases": releases,
        "contributions": total_contributions,
        "active_days": active_days,
        "months": months,
        "languages": languages,
    }


def _open_svg(height, theme):
    t = theme
    return "\n".join([
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" '
            f'viewBox="0 0 {WIDTH} {height}" role="img" '
            'font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, '
            '\'Liberation Mono\', \'Courier New\', monospace">'
        ),
        "<style>",
        ".tile, .lang-row { animation: fade-in 480ms ease-out both; }",
        ".bar { transform-box: fill-box; transform-origin: 50% 100%; "
        "animation: grow-up 680ms cubic-bezier(0.2, 0.8, 0.2, 1) both; }",
        "@keyframes fade-in { from { opacity: 0; } to { opacity: 1; } }",
        "@keyframes grow-up { from { transform: scaleY(0.001); } to { transform: scaleY(1); } }",
        "@media (prefers-reduced-motion: reduce) { "
        ".tile, .lang-row, .bar { animation: none !important; } }",
        "</style>",
        "<defs>",
        (
            f'<pattern id="grid" width="20" height="20" patternUnits="userSpaceOnUse">'
            f'<path d="M 20 0 L 0 0 0 20" fill="none" stroke="{t["grid"]}" '
            'stroke-width="0.65"/></pattern>'
        ),
        (
            f'<pattern id="grid-major" width="100" height="100" patternUnits="userSpaceOnUse">'
            f'<path d="M 100 0 L 0 0 0 100" fill="none" stroke="{t["grid"]}" '
            'stroke-width="1"/></pattern>'
        ),
        "</defs>",
        f'<rect width="{WIDTH}" height="{height}" fill="{t["bg"]}"/>',
        f'<rect width="{WIDTH}" height="{height}" fill="url(#grid)"/>',
        f'<rect width="{WIDTH}" height="{height}" fill="url(#grid-major)" opacity="0.6"/>',
    ])


def _frame(height, theme):
    t = theme
    w = WIDTH
    return "\n".join([
        f'<g fill="none" stroke="{t["line"]}" stroke-width="1">',
        f'<rect x="12" y="12" width="{w - 24}" height="{height - 24}" stroke-opacity="0.55"/>',
        (
            f'<path d="M 12 30 L 12 12 L 30 12 M {w - 30} 12 L {w - 12} 12 L {w - 12} 30 '
            f'M 12 {height - 30} L 12 {height - 12} L 30 {height - 12} '
            f'M {w - 30} {height - 12} L {w - 12} {height - 12} L {w - 12} {height - 30}" '
            'stroke-width="1.4"/>'
        ),
        f'<path d="M 28 28 L 40 28 M 28 28 L 28 40 M {w - 40} {height - 28} L {w - 28} {height - 28} '
        f'M {w - 28} {height - 28} L {w - 28} {height - 40}" stroke-opacity="0.5"/>',
        "</g>",
    ])


def _header(title, right_text, theme):
    t = theme
    return "\n".join([
        (
            f'<text x="28" y="46" fill="{t["text"]}" font-size="17" font-weight="700" '
            f'letter-spacing="2.4">{xml_escape(title)}</text>'
        ),
        (
            f'<text x="{WIDTH - 28}" y="46" text-anchor="end" fill="{t["muted"]}" '
            f'font-size="10" letter-spacing="1">{xml_escape(right_text)}</text>'
        ),
        (
            f'<line x1="28" y1="58" x2="{WIDTH - 28}" y2="58" stroke="{t["line"]}" '
            'stroke-opacity="0.35" stroke-width="1"/>'
        ),
    ])


def build_dashboard(stats, theme_name):
    t = THEMES[theme_name]
    height = 440
    parts = [_open_svg(height, t), _frame(height, t)]
    parts.append(_header("ENGINEERING DASHBOARD", f"AS OF {stats['as_of']}", t))

    specs = [
        ("PRIVATE REPOS", _fmt(stats["private_repos"]), None),
        ("PUBLIC REPOS", _fmt(stats["public_repos"]), None),
        ("COMMITS", _fmt(stats["commits"]), None),
        ("PULL REQUESTS", _fmt(stats["pull_requests"]), None),
        ("RELEASES", _fmt(stats["releases"]), None),
        ("CONTRIBUTIONS", _fmt(stats["contributions"]), "/ 1Y"),
        ("ACTIVE DAYS", _fmt(stats["active_days"]), "/ 1Y"),
    ]
    left = 28.0
    gap = 10.0
    tile_w = (WIDTH - 56.0 - gap * 6) / 7.0
    tile_y = 72.0
    tile_h = 82.0
    for i, (label, value, suffix) in enumerate(specs):
        x = left + i * (tile_w + gap)
        fs = 22 if len(value) <= 6 else (19 if len(value) <= 7 else 15.5)
        parts.append(f'<g class="tile" style="animation-delay:{i * 30}ms">')
        parts.append(
            f'<rect x="{x:.2f}" y="{tile_y:.1f}" width="{tile_w:.2f}" height="{tile_h:.1f}" '
            f'rx="2" fill="{t["card"]}" stroke="{t["line"]}" stroke-opacity="0.5" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{x + 10:.2f}" y="{tile_y + 20:.1f}" fill="{t["muted"]}" '
            f'font-size="8.8" letter-spacing="0.55">{xml_escape(label)}</text>'
        )
        if suffix:
            parts.append(
                f'<text x="{x + 10:.2f}" y="{tile_y + 32:.1f}" fill="{t["muted"]}" '
                f'font-size="8" letter-spacing="0.4" opacity="0.85">{xml_escape(suffix)}</text>'
            )
        parts.append(
            f'<text x="{x + 10:.2f}" y="{tile_y + 63:.1f}" fill="{t["text"]}" '
            f'font-size="{fs}" font-weight="700" letter-spacing="0.3">{xml_escape(value)}</text>'
        )
        parts.append("</g>")

    px, py, pw, ph = 28.0, 172.0, 824.0, 240.0
    parts.append(
        f'<rect x="{px}" y="{py}" width="{pw}" height="{ph}" rx="2" fill="{t["card"]}" '
        f'stroke="{t["line"]}" stroke-opacity="0.5" stroke-width="1"/>'
    )
    parts.append(
        f'<text x="{px + 20}" y="{py + 24}" fill="{t["muted"]}" font-size="9.5" '
        'letter-spacing="1.2">CONTRIBUTIONS / LAST 12 MONTHS</text>'
    )
    months = stats["months"]
    max_val = max((value for _, value in months), default=0)
    scale_max = max_val if max_val > 0 else 1
    parts.append(
        f'<text x="{px + pw - 20}" y="{py + 24}" text-anchor="end" fill="{t["muted"]}" '
        f'font-size="9" letter-spacing="0.8">SCALE 0-{_fmt(max_val)}</text>'
    )

    plot_left = 82.0
    plot_right = 836.0
    baseline = 380.0
    max_h = 128.0
    slot = (plot_right - plot_left) / 12.0
    bar_w = min(36.0, slot * 0.56)

    for frac in (0.25, 0.5, 0.75, 1.0):
        gy = baseline - max_h * frac
        parts.append(
            f'<line x1="{plot_left - 4:.1f}" y1="{gy:.2f}" x2="{plot_right + 2:.1f}" '
            f'y2="{gy:.2f}" stroke="{t["line"]}" stroke-opacity="0.16" stroke-width="1" '
            'stroke-dasharray="3 5"/>'
        )
    parts.append(
        f'<line x1="{plot_left - 4:.1f}" y1="{baseline:.1f}" x2="{plot_right + 2:.1f}" '
        f'y2="{baseline:.1f}" stroke="{t["line"]}" stroke-opacity="0.55" stroke-width="1"/>'
    )
    for frac in (0.0, 0.5, 1.0):
        gy = baseline - max_h * frac
        label = "0" if frac == 0.0 else _fmt(round(scale_max * frac))
        parts.append(
            f'<text x="{plot_left - 10:.1f}" y="{gy + 3:.2f}" text-anchor="end" '
            f'fill="{t["muted"]}" font-size="8">{label}</text>'
        )

    for i, (mon, val) in enumerate(months):
        center = plot_left + slot * (i + 0.5)
        bx = center - bar_w / 2.0
        if val > 0:
            bh = max_h * (val / scale_max)
            if bh < 2.0:
                bh = 2.0
        else:
            bh = 0.0
        by = baseline - bh
        if bh > 0:
            parts.append(
                f'<rect class="bar" style="animation-delay:{100 + i * 28}ms" '
                f'x="{bx:.2f}" y="{by:.2f}" width="{bar_w:.2f}" height="{bh:.2f}" '
                f'fill="{t["bar"]}" stroke="{t["line"]}" stroke-opacity="0.35" stroke-width="0.8"/>'
            )
        label_y = by - 6.0
        parts.append(
            f'<text x="{center:.2f}" y="{label_y:.2f}" text-anchor="middle" '
            f'fill="{t["text"]}" font-size="9.5">{_fmt(val)}</text>'
        )
        parts.append(
            f'<text x="{center:.2f}" y="{baseline + 19:.1f}" text-anchor="middle" '
            f'fill="{t["muted"]}" font-size="8.5" letter-spacing="0.6">{xml_escape(mon)}</text>'
        )

    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def _chip_rows(labels, max_width):
    rows = []
    row = []
    x = 0.0
    gap = 8.0
    for label in labels:
        width = max(48.0, float(math.ceil(len(label) * 6.9 + 22.0)))
        if width > max_width:
            width = max_width
        if row and x + width > max_width:
            rows.append(row)
            row = []
            x = 0.0
        row.append((label, width, x))
        x += width + gap
    if row:
        rows.append(row)
    return rows


def build_stack(stats, theme_name):
    t = THEMES[theme_name]
    langs = stats["languages"][:8]
    n = len(langs)

    lang_y = 72.0
    lang_h = (50.0 + n * 30.0) if n else 96.0
    chips_y = lang_y + lang_h + 14.0
    rows = _chip_rows(CHIPS, WIDTH - 56.0 - 40.0)
    chips_h = (44.0 + len(rows) * 34.0) if rows else 74.0
    height = int(round(chips_y + chips_h + 28.0))

    parts = [_open_svg(height, t), _frame(height, t)]
    parts.append(_header("TECH STACK", "LANGUAGES / TOOLING", t))

    parts.append(
        f'<rect x="28" y="{lang_y:.1f}" width="824" height="{lang_h:.1f}" rx="2" '
        f'fill="{t["card"]}" stroke="{t["line"]}" stroke-opacity="0.5" stroke-width="1"/>'
    )
    parts.append(
        f'<text x="48" y="{lang_y + 24:.1f}" fill="{t["muted"]}" font-size="9.5" '
        'letter-spacing="1.2">LANGUAGES / REPOSITORIES USING EACH</text>'
    )
    top_note = f"TOP {n} / BY REPO COUNT" if n else "NO LANGUAGE DATA"
    parts.append(
        f'<text x="836" y="{lang_y + 24:.1f}" text-anchor="end" fill="{t["muted"]}" '
        f'font-size="9" letter-spacing="0.8">{top_note}</text>'
    )

    if langs:
        max_count = max((item["repos"] for item in langs), default=0) or 1
        row_y0 = lang_y + 40.0
        bar_x = 196.0
        bar_max = 560.0
        for i, lang in enumerate(langs):
            cy = row_y0 + i * 30.0 + 15.0
            color = lang.get("color") or t["bar"]
            count = lang["repos"]
            bar_len = bar_max * count / max_count
            if count > 0 and bar_len < 4.0:
                bar_len = 4.0
            parts.append(f'<g class="lang-row" style="animation-delay:{i * 30}ms">')
            parts.append(
                f'<text x="48" y="{cy + 4:.1f}" fill="{t["text"]}" font-size="11" '
                f'letter-spacing="0.4">{xml_escape(lang["name"])}</text>'
            )
            parts.append(
                f'<rect x="{bar_x:.1f}" y="{cy - 6:.1f}" width="{bar_max:.1f}" height="12" '
                f'fill="none" stroke="{t["line"]}" stroke-opacity="0.22" stroke-width="1"/>'
            )
            parts.append(
                f'<rect x="{bar_x:.1f}" y="{cy - 6:.1f}" width="{bar_len:.2f}" height="12" '
                f'fill="{html.escape(str(color), quote=True)}" stroke="{t["line"]}" '
                'stroke-opacity="0.35" stroke-width="0.8"/>'
            )
            count_txt = f"{_fmt(count)} {'REPO' if count == 1 else 'REPOS'}"
            parts.append(
                f'<text x="836" y="{cy + 4:.1f}" text-anchor="end" fill="{t["muted"]}" '
                f'font-size="9.5" letter-spacing="0.3">{count_txt}</text>'
            )
            parts.append("</g>")
    else:
        parts.append(
            f'<text x="48" y="{lang_y + 60:.1f}" fill="{t["muted"]}" font-size="11" '
            'letter-spacing="0.6">NO LANGUAGE DATA</text>'
        )

    parts.append(
        f'<rect x="28" y="{chips_y:.1f}" width="824" height="{chips_h:.1f}" rx="2" '
        f'fill="{t["card"]}" stroke="{t["line"]}" stroke-opacity="0.5" stroke-width="1"/>'
    )
    parts.append(
        f'<text x="48" y="{chips_y + 24:.1f}" fill="{t["muted"]}" font-size="9.5" '
        'letter-spacing="1.2">TOOLING / CORE STACK</text>'
    )
    parts.append(
        f'<text x="836" y="{chips_y + 24:.1f}" text-anchor="end" fill="{t["muted"]}" '
        f'font-size="9" letter-spacing="0.8">{len(CHIPS)} TOOLS</text>'
    )
    chip_top0 = chips_y + 38.0
    for row_index, row in enumerate(rows):
        chip_y = chip_top0 + row_index * 34.0
        for label, chip_w, offset_x in row:
            chip_x = 48.0 + offset_x
            parts.append(
                f'<rect x="{chip_x:.2f}" y="{chip_y:.1f}" width="{chip_w:.2f}" height="26" '
                f'rx="13" ry="13" fill="{t["bg"]}" stroke="{t["line"]}" '
                'stroke-opacity="0.6" stroke-width="1"/>'
            )
            parts.append(
                f'<text x="{chip_x + chip_w / 2.0:.2f}" y="{chip_y + 17:.1f}" '
                f'text-anchor="middle" fill="{t["text"]}" font-size="11">'
                f'{xml_escape(label)}</text>'
            )

    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def dashboard_alt_text(stats):
    months_alt = ", ".join(f"{mon} {_fmt(val)}" for mon, val in stats["months"])
    return (
        f"Engineering dashboard as of {stats['as_of']}: "
        f"{_fmt(stats['private_repos'])} private repos, "
        f"{_fmt(stats['public_repos'])} public repos, "
        f"{_fmt(stats['commits'])} commits, "
        f"{_fmt(stats['pull_requests'])} pull requests, "
        f"{_fmt(stats['releases'])} releases, "
        f"{_fmt(stats['contributions'])} contributions in the last year, "
        f"{_fmt(stats['active_days'])} active days in the last year. "
        f"Monthly contributions: {months_alt}."
    )


def stack_alt_text(stats):
    langs = stats["languages"]
    if langs:
        lang_part = ", ".join(
            f"{item['name']} {_fmt(item['repos'])} "
            f"{'repo' if item['repos'] == 1 else 'repos'}"
            for item in langs
        )
    else:
        lang_part = "no language data"
    return f"Top languages by repository count: {lang_part}. Tools: {', '.join(CHIPS)}."


def build_stats_block(stats):
    dash_alt = html.escape(dashboard_alt_text(stats), quote=True)
    stack_alt = html.escape(stack_alt_text(stats), quote=True)
    return "\n".join([
        "<!--stats:start-->",
        "<p><picture>",
        '  <source media="(prefers-color-scheme: dark)" srcset="assets/dashboard-dark.svg">',
        f'  <img src="assets/dashboard-light.svg" alt="{dash_alt}" width="100%">',
        "</picture></p>",
        "<p><picture>",
        '  <source media="(prefers-color-scheme: dark)" srcset="assets/stack-dark.svg">',
        f'  <img src="assets/stack-light.svg" alt="{stack_alt}" width="100%">',
        "</picture></p>",
        "<!--stats:end-->",
    ])


def update_readme(readme_path, stats):
    path = Path(readme_path)
    text = path.read_text(encoding="utf-8")
    assert text.count("<!--stats:start-->") == 1, "expected exactly one stats:start marker"
    assert text.count("<!--stats:end-->") == 1, "expected exactly one stats:end marker"
    matches = list(STATS_RE.finditer(text))
    assert len(matches) == 1, f"expected exactly one stats block, found {len(matches)}"
    match = matches[0]
    new_text = text[:match.start()] + build_stats_block(stats) + text[match.end():]
    path.write_text(new_text, encoding="utf-8")


def print_totals(stats):
    print(f"AS OF {stats['as_of']}")
    print(f"Private repos: {_fmt(stats['private_repos'])}")
    print(f"Public repos: {_fmt(stats['public_repos'])}")
    print(f"Commits: {_fmt(stats['commits'])}")
    print(f"Pull requests: {_fmt(stats['pull_requests'])}")
    print(f"Releases: {_fmt(stats['releases'])}")
    print(f"Contributions / 1Y: {_fmt(stats['contributions'])}")
    print(f"Active days / 1Y: {_fmt(stats['active_days'])}")
    langs = ", ".join(
        f"{item['name']} ({_fmt(item['repos'])})" for item in stats["languages"]
    ) or "none"
    print(f"Top languages: {langs}")


def main():
    root = Path(__file__).resolve().parent
    viewer = fetch_viewer()
    as_of = dt.datetime.now(dt.timezone.utc).date()
    stats = compute_stats(viewer, as_of)

    assets = root / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    for theme_name in ("dark", "light"):
        (assets / f"dashboard-{theme_name}.svg").write_text(
            build_dashboard(stats, theme_name), encoding="utf-8"
        )
        (assets / f"stack-{theme_name}.svg").write_text(
            build_stack(stats, theme_name), encoding="utf-8"
        )

    update_readme(root / "README.md", stats)
    print_totals(stats)


if __name__ == "__main__":
    main()
