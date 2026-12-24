#!/usr/bin/env python3
"""Generate hybrid self-hosted SVGs for KrisnaSantosa15's GitHub profile.

Architecture (pure Python 3 stdlib — zero pip dependencies):
- Hero:   Handcrafted Bayer 4x4 pixel-art diorama + live stats card (Option 3)
- Work:   Borderless 2-column editorial project index (Option 4)
- Footer: 52-week contribution cadence sparkline + editorial serif sign-off (Option 4 hero)
          + 5 minimalist monochrome link pills

Palette: Matte Obsidian (#0A0A0C) + Warm Off-White (#ECEAE4) + Brushed Steel (#8FA7BC)
"""

from __future__ import annotations

import base64
import json
import math
import os
import random
import struct
import subprocess
import urllib.request
import zlib
from pathlib import Path
from xml.sax.saxutils import escape

USERNAME = "KrisnaSantosa15"
ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"

# Shared Matte Obsidian + Warm Off-White + Brushed Steel Palette
GH_BG = "#0D1117"
SURFACE = "#0A0A0C"
SURFACE_ALT = "#0E0F12"
BORDER = "#1E2025"
HAIRLINE = "#1A1C21"
OFF_WHITE = "#ECEAE4"
STONE = "#8A8882"
MUTED = "#5F5E5A"
STEEL = "#8FA7BC"
STEEL_HI = "#B4C6D6"

SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
SERIF = "Georgia, 'Times New Roman', Times, serif"
MONO = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace"

SYSTEMS_PROJECTS = [
    {
        "slug": "proj-notch",
        "repo": "notch",
        "desc": "Dynamic Island & Notch for Windows in native Rust (~1 MB binary, 0% idle CPU).",
        "fallback_lang": "Rust",
    },
    {
        "slug": "proj-wharf",
        "repo": "wharf",
        "desc": "Fluid, high-performance desktop dock & companion for Windows.",
        "fallback_lang": "Rust",
    },
    {
        "slug": "proj-search",
        "repo": "search-by-memory",
        "desc": "Local semantic desktop search powered by vector retrieval.",
        "fallback_lang": "Rust",
    },
    {
        "slug": "proj-astryx",
        "repo": "astryx",
        "desc": "Open-source, customizable, agent-ready design system.",
        "fallback_lang": "TypeScript",
    },
]

AI_PROJECTS = [
    {
        "slug": "proj-bisindo",
        "repo": "realtime-bisindo-classification",
        "desc": "Real-time BISINDO sign language classification via hand landmarks.",
        "fallback_lang": "Python",
    },
    {
        "slug": "proj-quralearn",
        "repo": "api-quralearn",
        "desc": "Quran voice & speech recognition API built with Transformers.",
        "fallback_lang": "Python",
    },
    {
        "slug": "proj-sudoku",
        "repo": "sudoku-laya-ai",
        "desc": "Real-time Sudoku solved by Laya decision model (~35ms latency).",
        "fallback_lang": "JavaScript",
    },
    {
        "slug": "proj-wastenet",
        "repo": "wastenet-garbage-classifier",
        "desc": "Deep learning vision model sorting waste into 12 categories.",
        "fallback_lang": "Python",
    },
]


def x(s: str) -> str:
    return escape(str(s), {'"': "&quot;", "'": "&apos;"})


def get_token() -> str:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        return token.strip()
    try:
        return subprocess.check_output(["gh", "auth", "token"], text=True, stderr=subprocess.DEVNULL).strip()
    except Exception as exc:
        raise RuntimeError("No GITHUB_TOKEN found and `gh auth token` failed.") from exc


def graphql(token: str, query: str, variables: dict | None = None) -> dict:
    payload = json.dumps({"query": query, "variables": variables or {}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": f"{USERNAME}-profile-generator",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GraphQL errors: {data['errors']}")
    return data["data"]


def fetch_profile_data(token: str) -> dict:
    all_projects = SYSTEMS_PROJECTS + AI_PROJECTS
    repo_aliases = [
        f'r{i}: repository(owner: "{USERNAME}", name: "{p["repo"]}") {{ '
        "name stargazerCount primaryLanguage { name } }"
        for i, p in enumerate(all_projects)
    ]

    query = f"""
    query($login: String!) {{
      user(login: $login) {{
        followers {{ totalCount }}
        repositories(privacy: PUBLIC, ownerAffiliations: OWNER) {{ totalCount }}
        contributionsCollection {{
          contributionCalendar {{
            totalContributions
            weeks {{
              contributionDays {{
                date
                contributionCount
              }}
            }}
          }}
        }}
      }}
      {' '.join(repo_aliases)}
    }}
    """
    data = graphql(token, query, {"login": USERNAME})

    # Exact total stars across all public repos owned by user
    total_stars = 0
    cursor = None
    while True:
        star_q = """
        query($login: String!, $cursor: String) {
          user(login: $login) {
            repositories(first: 100, after: $cursor, privacy: PUBLIC, ownerAffiliations: OWNER) {
              pageInfo { hasNextPage endCursor }
              nodes { stargazerCount }
            }
          }
        }
        """
        page = graphql(token, star_q, {"login": USERNAME, "cursor": cursor})["user"]["repositories"]
        total_stars += sum(n["stargazerCount"] for n in page["nodes"])
        if not page["pageInfo"]["hasNextPage"]:
            break
        cursor = page["pageInfo"]["endCursor"]

    user = data["user"]
    cal = user["contributionsCollection"]["contributionCalendar"]
    weeks = cal["weeks"]
    days = [d for w in weeks for d in w["contributionDays"]]

    streak = 0
    for i, day in enumerate(reversed(days)):
        if day["contributionCount"] > 0:
            streak += 1
        elif i == 0:
            continue
        else:
            break

    last7 = sum(d["contributionCount"] for d in days[-7:])
    last30 = days[-30:]
    sum30 = sum(d["contributionCount"] for d in last30)
    weekly = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in weeks]

    repo_meta: dict[str, dict] = {}
    for i, p in enumerate(all_projects):
        node = data.get(f"r{i}")
        if node:
            lang = (node.get("primaryLanguage") or {}).get("name") or p["fallback_lang"]
            if lang == "Jupyter Notebook":
                lang = "Python"
            repo_meta[p["repo"]] = {"stars": node.get("stargazerCount", 0), "lang": lang}
        else:
            repo_meta[p["repo"]] = {"stars": 0, "lang": p["fallback_lang"]}

    return {
        "total": cal["totalContributions"],
        "streak": streak,
        "last7": last7,
        "sum30": sum30,
        "weekly": weekly,
        "repos": user["repositories"]["totalCount"],
        "followers": user["followers"]["totalCount"],
        "stars": total_stars,
        "repo_meta": repo_meta,
    }


def encode_rgb_png(width: int, height: int, pixels: list[tuple[int, int, int]]) -> bytes:
    """Minimal pure-stdlib PNG encoder (RGB, 8-bit, no filter)."""
    raw = bytearray()
    for y in range(height):
        raw.append(0)  # filter type 0 (None)
        row_start = y * width
        for r, g, b in pixels[row_start : row_start + width]:
            raw.extend((r, g, b))

    def chunk(ctype: bytes, cdata: bytes) -> bytes:
        crc = zlib.crc32(ctype + cdata) & 0xFFFFFFFF
        return struct.pack(">I", len(cdata)) + ctype + cdata + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    idat = zlib.compress(bytes(raw), level=9)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


def make_pixel_diorama_data_uri() -> str:
    """Generate a crisp Bayer 4x4 ordered-dithered pixel-art accretion horizon (pure stdlib)."""
    w, h = 211, 38
    scale = 4
    bayer = [
        [0, 8, 2, 10],
        [12, 4, 14, 6],
        [3, 11, 1, 9],
        [15, 7, 13, 5],
    ]
    grid = [[(9, 10, 13) for _ in range(w)] for _ in range(h)]
    rng = random.Random(15)

    # Sparse crisp background stars
    for _ in range(95):
        sx = rng.randint(1, w - 2)
        sy = rng.randint(1, h - 2)
        grid[sy][sx] = rng.choice([(46, 52, 62), (76, 88, 102), (143, 167, 188), (226, 224, 218)])

    cx, cy = 84.0, 19.0
    angle = -0.14
    cos_a, sin_a = math.cos(angle), math.sin(angle)

    for py in range(h):
        for px in range(w):
            dx = px - cx
            dy = py - cy
            rx = dx * cos_a - dy * sin_a
            ry = dx * sin_a + dy * cos_a
            r_circ = math.sqrt(dx * dx + dy * dy)

            if r_circ < 6.8:
                grid[py][px] = (7, 8, 10)
                continue

            disk_dist = abs(ry) / (1.0 + abs(rx) * 0.012)
            radial_fade = math.exp(-((rx / 72.0) ** 2))
            disk = math.exp(-((disk_dist / 3.6) ** 2)) * radial_fade
            ring = math.exp(-(((r_circ - 8.2) / 1.45) ** 2)) * 0.95
            sweep = math.exp(-(((py - (20.5 + math.sin(px * 0.045) * 2.2)) / 2.2) ** 2)) * 0.28
            intensity = max(disk * 0.95, ring, sweep)
            threshold = (bayer[py % 4][px % 4] + 0.5) / 16.0

            if intensity > 0.78:
                grid[py][px] = (236, 234, 228)
            elif intensity > 0.56:
                grid[py][px] = (180, 198, 214) if intensity > threshold else (112, 134, 156)
            elif intensity > 0.34:
                grid[py][px] = (143, 167, 188) if intensity > threshold else (62, 74, 86)
            elif intensity > 0.16 and intensity > threshold * 0.72:
                grid[py][px] = (62, 74, 86)
            elif intensity > 0.07 and intensity > threshold * 0.68:
                grid[py][px] = (32, 36, 44)

    # Tiny pixel observatory/beacon silhouette on bottom-right
    bx, by = 186, 28
    beacon = [
        "   #   ",
        "   +   ",
        "  ###  ",
        " ##### ",
        " #o#o# ",
        " ##### ",
        "### ###",
        "#######",
        "#######",
    ]
    for r_idx, line in enumerate(beacon):
        for c_idx, ch in enumerate(line):
            tx, ty = bx + c_idx, by + r_idx
            if 0 <= tx < w and 0 <= ty < h:
                if ch == "#":
                    grid[ty][tx] = (18, 20, 25)
                elif ch == "+":
                    grid[ty][tx] = (236, 234, 228)
                elif ch == "o":
                    grid[ty][tx] = (143, 167, 188)

    # Nearest-neighbor 4x upscale into flat RGB buffer
    sw, sh = w * scale, h * scale
    pixels: list[tuple[int, int, int]] = []
    for sy in range(sh):
        src_row = grid[sy // scale]
        for sx in range(sw):
            pixels.append(src_row[sx // scale])

    b64 = base64.b64encode(encode_rgb_png(sw, sh, pixels)).decode("ascii")
    return f"data:image/png;base64,{b64}"


def render_hero(stats: dict) -> str:
    diorama_uri = make_pixel_diorama_data_uri()
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="880" height="340" viewBox="0 0 880 340" fill="none">
  <defs>
    <clipPath id="dioClip">
      <rect x="18" y="40" width="844" height="152" rx="4"/>
    </clipPath>
  </defs>

  <rect x="0.5" y="0.5" width="879" height="339" rx="8" fill="{SURFACE}" stroke="{BORDER}" stroke-width="1"/>
  <text x="22" y="25" font-family="{MONO}" font-size="11" font-weight="700" fill="{STEEL}">KS</text>
  <text x="44" y="25" font-family="{MONO}" font-size="10.5" fill="{MUTED}">/ krisnasantosa15.github.io</text>
  <text x="858" y="25" text-anchor="end" font-family="{MONO}" font-size="10.5" fill="{STONE}">■ {stats['last7']} commits this week</text>

  <!-- Pixel-Art Bayer-Dithered Horizon -->
  <g clip-path="url(#dioClip)">
    <image href="{diorama_uri}" x="18" y="40" width="844" height="152" preserveAspectRatio="xMidYMid slice" style="image-rendering:pixelated"/>
    <rect x="668" y="60" width="174" height="24" rx="2" fill="#090A0D" fill-opacity="0.88" stroke="#2D333E" stroke-width="1"/>
    <text x="755" y="75.5" text-anchor="middle" font-family="{MONO}" font-size="10" fill="{OFF_WHITE}">{stats['streak']}d streak · locked in</text>
  </g>
  <rect x="18" y="40" width="844" height="152" rx="4" fill="none" stroke="{BORDER}" stroke-width="1"/>

  <!-- Bottom Split -->
  <text x="26" y="246" font-family="{SANS}" font-size="36" font-weight="800" fill="{OFF_WHITE}" letter-spacing="-0.8">Krisna <tspan fill="{STEEL}">Santosa</tspan></text>
  <text x="26" y="276" font-family="{SANS}" font-size="14" fill="{STONE}">I build AI/ML systems for vision &amp; speech,</text>
  <text x="26" y="296" font-family="{SANS}" font-size="14" fill="{STONE}">and fast native Rust desktop tools.</text>
  <text x="26" y="321" font-family="{MONO}" font-size="10.8" fill="{MUTED}">latent space enjoyer · indonesia</text>

  <line x1="548" y1="210" x2="548" y2="322" stroke="{HAIRLINE}" stroke-width="1"/>

  <text x="572" y="232" font-family="{MONO}" font-size="10" fill="{MUTED}" letter-spacing="1.0">CONTRIBUTIONS</text>
  <text x="572" y="246" font-family="{SANS}" font-size="10.5" fill="{STONE}">last 12 months</text>
  <text x="854" y="242" text-anchor="end" font-family="{SANS}" font-size="23" font-weight="800" fill="{STEEL_HI}">{stats['total']:,}</text>
  <line x1="572" y1="256" x2="854" y2="256" stroke="{HAIRLINE}" stroke-width="1"/>

  <text x="572" y="274" font-family="{MONO}" font-size="10" fill="{MUTED}" letter-spacing="1.0">STREAK</text>
  <text x="572" y="288" font-family="{SANS}" font-size="10.5" fill="{STONE}">{stats['sum30']} this month</text>
  <text x="854" y="284" text-anchor="end" font-family="{SANS}" font-size="20" font-weight="700" fill="{OFF_WHITE}">{stats['streak']} days</text>
  <line x1="572" y1="298" x2="854" y2="298" stroke="{HAIRLINE}" stroke-width="1"/>

  <text x="572" y="314" font-family="{MONO}" font-size="10" fill="{MUTED}" letter-spacing="1.0">REPOSITORIES</text>
  <text x="572" y="328" font-family="{SANS}" font-size="10.5" fill="{STONE}">{stats['stars']} stars · {stats['followers']} followers</text>
  <text x="854" y="324" text-anchor="end" font-family="{SANS}" font-size="20" font-weight="700" fill="{OFF_WHITE}">{stats['repos']}</text>
</svg>
"""


def render_col_header(title: str) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="424" height="32" viewBox="0 0 424 32" fill="none">
  <text x="0" y="18" font-family="{MONO}" font-size="10.5" font-weight="600" fill="{STEEL}" letter-spacing="1.5">{x(title)}</text>
  <line x1="0" y1="28" x2="424" y2="28" stroke="{BORDER}" stroke-width="1"/>
</svg>
"""


def render_project_row(name: str, desc: str, lang: str, stars: int, show_divider: bool) -> str:
    meta = f"{lang} · ★ {stars}" if stars > 0 else lang
    if len(desc) > 52:
        cut = desc.rfind(" ", 0, 52)
        l1, l2 = desc[:cut], desc[cut + 1 :]
    else:
        l1, l2 = desc, ""

    divider = f'<line x1="0" y1="76" x2="424" y2="76" stroke="{HAIRLINE}" stroke-width="1"/>' if show_divider else ""
    line2 = f'<text x="0" y="61" font-family="{SANS}" font-size="12.2" fill="{STONE}">{x(l2)}</text>' if l2 else ""

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="424" height="80" viewBox="0 0 424 80" fill="none">
  <text x="0" y="24" font-family="{SANS}" font-size="14" font-weight="600" fill="{OFF_WHITE}">{x(name)}</text>
  <text x="424" y="24" text-anchor="end" font-family="{MONO}" font-size="10.2" fill="{MUTED}">{x(meta)}  <tspan fill="{STEEL}">↗</tspan></text>
  <text x="0" y="45" font-family="{SANS}" font-size="12.2" fill="{STONE}">{x(l1)}</text>
  {line2}
  {divider}
</svg>
"""


def render_footer_cadence(stats: dict) -> str:
    weekly = stats["weekly"]
    w_max = max(weekly) if weekly else 1
    y_base, y_amp = 74.0, 52.0
    pts = []
    for i, val in enumerate(weekly):
        px = (i / max(len(weekly) - 1, 1)) * 880.0
        py = y_base - (val / w_max) * y_amp
        pts.append(f"{px:.1f},{py:.1f}")
    polyline = " ".join(pts)
    polygon = f"0,{y_base:.1f} " + polyline + f" 880,{y_base:.1f}"

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="880" height="198" viewBox="0 0 880 198" fill="none">
  <defs>
    <linearGradient id="sparkFill" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{STEEL}" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="{STEEL}" stop-opacity="0.0"/>
    </linearGradient>
  </defs>

  <!-- Top Hairline Separator -->
  <line x1="0" y1="1" x2="880" y2="1" stroke="{BORDER}" stroke-width="1"/>

  <!-- 52-Week Contribution Cadence Sparkline -->
  <g transform="translate(0, 14)">
    <polygon points="{polygon}" fill="url(#sparkFill)"/>
    <polyline points="{polyline}" stroke="{STEEL}" stroke-width="1.35" stroke-linejoin="round" fill="none"/>
    <line x1="0" y1="74" x2="880" y2="74" stroke="{BORDER}" stroke-width="1"/>
    <text x="0" y="92" font-family="{MONO}" font-size="9.5" fill="{MUTED}">52 weeks ago</text>
    <text x="440" y="92" text-anchor="middle" font-family="{MONO}" font-size="9.5" fill="{STONE}">{stats['sum30']} commits last 30d  ·  {stats['streak']}-day streak  ·  {stats['repos']} public repos</text>
    <text x="880" y="92" text-anchor="end" font-family="{MONO}" font-size="9.5" fill="{STEEL}">Today</text>
  </g>

  <!-- Editorial Serif Sign-off (from Option 4 Hero) -->
  <text x="0" y="156" font-family="{SERIF}" font-size="36" font-weight="400" fill="{OFF_WHITE}" letter-spacing="-0.4">Krisna Santosa</text>
  <text x="880" y="144" text-anchor="end" font-family="{MONO}" font-size="11" fill="{STEEL}">AI/ML &amp; Systems Engineer</text>
  <text x="880" y="160" text-anchor="end" font-family="{MONO}" font-size="10.5" fill="{MUTED}">Indonesia · {stats['total']:,} commits / yr</text>

  <text x="0" y="182" font-family="{SANS}" font-size="13.5" fill="{STONE}">Exploring latent spaces, vector retrieval, and quiet software craft.</text>
</svg>
"""


def render_link_pill(label: str) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="168" height="34" viewBox="0 0 168 34" fill="none">
  <rect x="0.5" y="0.5" width="167" height="33" rx="6" fill="{SURFACE_ALT}" stroke="{BORDER}" stroke-width="1"/>
  <text x="84" y="21" text-anchor="middle" font-family="{MONO}" font-size="10.2" font-weight="600" fill="{OFF_WHITE}" letter-spacing="0.9">{x(label)} <tspan fill="{STEEL}">↗</tspan></text>
</svg>
"""


def write_svg(filename: str, content: str) -> None:
    (ASSETS / filename).write_text(content.strip() + "\n", encoding="utf-8")


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    token = get_token()
    stats = fetch_profile_data(token)

    write_svg("hero.svg", render_hero(stats))
    write_svg("col-systems.svg", render_col_header("SYSTEMS & TOOLING"))
    write_svg("col-ai.svg", render_col_header("AI & MACHINE LEARNING"))

    for idx, p in enumerate(SYSTEMS_PROJECTS):
        meta = stats["repo_meta"][p["repo"]]
        write_svg(f"{p['slug']}.svg", render_project_row(p["repo"], p["desc"], meta["lang"], meta["stars"], idx < len(SYSTEMS_PROJECTS) - 1))

    for idx, p in enumerate(AI_PROJECTS):
        meta = stats["repo_meta"][p["repo"]]
        write_svg(f"{p['slug']}.svg", render_project_row(p["repo"], p["desc"], meta["lang"], meta["stars"], idx < len(AI_PROJECTS) - 1))

    write_svg("footer-cadence.svg", render_footer_cadence(stats))

    for fname, label in [
        ("link-web.svg", "WEBSITE"),
        ("link-linkedin.svg", "LINKEDIN"),
        ("link-instagram.svg", "INSTAGRAM"),
        ("link-email.svg", "EMAIL"),
        ("link-repos.svg", "REPOSITORIES"),
    ]:
        write_svg(fname, render_link_pill(label))

    print(
        f"Generated {len(list(ASSETS.glob('*.svg')))} SVGs | "
        f"total={stats['total']} streak={stats['streak']}d last7={stats['last7']} "
        f"sum30={stats['sum30']} repos={stats['repos']} stars={stats['stars']}"
    )


if __name__ == "__main__":
    main()
