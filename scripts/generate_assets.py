#!/usr/bin/env python3
"""Generate adaptive Dark & Light mode self-hosted SVGs for KrisnaSantosa15's GitHub profile.

Architecture (pure Python 3 stdlib — zero pip dependencies):
- Hero:   Handcrafted Bayer 4x4 pixel-art black hole diorama (animated) + live stats
- Work:   Borderless 2-column editorial project index with staggered arrow pulses
- Footer: 52-week contribution cadence sparkline (draw-in + scan beam + radar ping)
          + editorial serif sign-off + 5 minimalist link pills

Accessibility:
- Every SVG includes @media (prefers-reduced-motion: reduce) to freeze animations cleanly.
- Outputs 17 Dark SVGs to assets/ and 17 Light SVGs to assets/light/.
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
from datetime import datetime, timedelta, timezone
from pathlib import Path
from xml.sax.saxutils import escape

USERNAME = "KrisnaSantosa15"
ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
ASSETS_LIGHT = ASSETS / "light"

# Always-dark diorama viewport colors (astronomical gallery print inside both Dark & Light cards)
DIO_OFF_WHITE = "#ECEAE4"
DIO_STEEL = "#8FA7BC"
DIO_STEEL_HI = "#B4C6D6"

DARK_THEME = {
    "surface": "#0A0A0C",
    "surface_alt": "#0E0F12",
    "border": "#1E2025",
    "hairline": "#1A1C21",
    "text_primary": "#ECEAE4",
    "text_secondary": "#8A8882",
    "text_muted": "#5F5E5A",
    "accent": "#8FA7BC",
    "accent_hi": "#B4C6D6",
    "spark_fill_opacity": "0.22",
    "scan_opacity": "0.22",
    "ping_core": "#ECEAE4",
    "ping_stroke": "#B4C6D6",
}

LIGHT_THEME = {
    "surface": "#F7F6F2",
    "surface_alt": "#F7F6F2",
    "border": "#DFDDD5",
    "hairline": "#E6E4DC",
    "text_primary": "#14161A",
    "text_secondary": "#575A61",
    "text_muted": "#7A7E87",
    "accent": "#3B5B78",
    "accent_hi": "#2B465F",
    "spark_fill_opacity": "0.14",
    "scan_opacity": "0.16",
    "ping_core": "#14161A",
    "ping_stroke": "#3B5B78",
}

REDUCED_MOTION = "@media (prefers-reduced-motion: reduce) { * { animation: none !important; } }"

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
        raw.append(0)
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

    for _ in range(42):
        sx = rng.randint(1, w - 2)
        sy = rng.randint(1, h - 2)
        grid[sy][sx] = rng.choice([(36, 40, 48), (52, 60, 72)])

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
                    grid[ty][tx] = (32, 36, 44)
                elif ch == "o":
                    grid[ty][tx] = (143, 167, 188)

    sw, sh = w * scale, h * scale
    pixels: list[tuple[int, int, int]] = []
    for sy in range(sh):
        src_row = grid[sy // scale]
        for sx in range(sw):
            pixels.append(src_row[sx // scale])

    b64 = base64.b64encode(encode_rgb_png(sw, sh, pixels)).decode("ascii")
    return f"data:image/png;base64,{b64}"


def render_hero(stats: dict, t: dict, diorama_uri: str) -> str:
    bh_cx, bh_cy = 18 + 84 * 4, 40 + 19 * 4  # (354, 116)
    beacon_x, beacon_y = 18 + (186 + 3) * 4, 40 + (28 + 1) * 4  # (774, 156)

    rng = random.Random(108)
    star_rects = []
    for i in range(28):
        px = rng.randint(3, 207)
        py = rng.randint(2, 35)
        if (px > 158 and py < 14) or (abs(px - 84) < 12 and abs(py - 19) < 10):
            continue
        sx, sy = 18 + px * 4, 40 + py * 4
        col = rng.choice((DIO_OFF_WHITE, DIO_STEEL_HI, DIO_STEEL))
        cls = ("tw-a", "tw-b", "tw-c")[i % 3]
        delay = (i * 0.37) % 4.2
        star_rects.append(
            f'<rect class="{cls}" x="{sx}" y="{sy}" width="4" height="4" fill="{col}" style="animation-delay:{delay:.2f}s"/>'
        )

    ring_pixels = []
    for dy in range(-9, 10):
        for dx in range(-9, 10):
            d = math.sqrt(dx * dx + dy * dy)
            if 7.3 <= d <= 8.5:
                rx = bh_cx + dx * 4
                ry = bh_cy + dy * 4
                col = DIO_OFF_WHITE if (dx - dy) < 2 else DIO_STEEL_HI
                ring_pixels.append(f'<rect x="{rx}" y="{ry}" width="4" height="4" fill="{col}"/>')

    core_pixels = []
    for dy in range(-7, 8):
        for dx in range(-7, 8):
            if math.sqrt(dx * dx + dy * dy) < 6.7:
                core_pixels.append(f'<rect x="{bh_cx + dx * 4}" y="{bh_cy + dy * 4}" width="4" height="4" fill="#07080A"/>')

    back_streaks = [
        (-8, 8, 4, DIO_STEEL, "orb-b1", 0.0),
        (4, 12, 4, DIO_STEEL_HI, "orb-b2", -1.8),
        (-12, 8, 4, DIO_STEEL_HI, "orb-b3", -3.4),
        (8, 8, 4, DIO_STEEL, "orb-b1", -2.9),
        (0, 12, 4, DIO_OFF_WHITE, "orb-b2", -4.6),
        (-4, 8, 4, DIO_STEEL, "orb-b3", -1.1),
    ]
    front_streaks = [
        (0, 12, 4, DIO_OFF_WHITE, "orb-f1", -0.4),
        (4, 8, 4, DIO_STEEL_HI, "orb-f2", -2.1),
        (-4, 8, 4, DIO_OFF_WHITE, "orb-f3", -3.8),
        (8, 12, 4, DIO_STEEL_HI, "orb-f1", -3.2),
        (-8, 8, 4, DIO_STEEL, "orb-f2", -4.9),
        (0, 8, 4, DIO_STEEL_HI, "orb-f3", -1.4),
        (4, 12, 4, DIO_OFF_WHITE, "orb-f1", -1.9),
    ]
    back_svg = "".join(
        f'<rect class="{cls}" x="0" y="{y}" width="{w}" height="{h}" fill="{col}" style="animation-delay:{d:.1f}s"/>'
        for y, w, h, col, cls, d in back_streaks
    )
    front_svg = "".join(
        f'<rect class="{cls}" x="0" y="{y}" width="{w}" height="{h}" fill="{col}" style="animation-delay:{d:.1f}s"/>'
        for y, w, h, col, cls, d in front_streaks
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="880" height="340" viewBox="0 0 880 340" fill="none">
  <defs>
    <clipPath id="dioClip">
      <rect x="18" y="40" width="844" height="152" rx="4"/>
    </clipPath>
  </defs>
  <style>
    @keyframes twinkle {{
      0%, 100% {{ opacity: 0.16; }}
      50% {{ opacity: 0.95; }}
    }}
    @keyframes orbitFront {{
      0%   {{ transform: translateX(-230px); opacity: 0; }}
      14%  {{ opacity: 0.92; }}
      50%  {{ opacity: 1; }}
      86%  {{ opacity: 0.92; }}
      100% {{ transform: translateX(220px); opacity: 0; }}
    }}
    @keyframes orbitBack {{
      0%   {{ transform: translateX(210px); opacity: 0; }}
      18%  {{ opacity: 0.62; }}
      50%  {{ opacity: 0.72; }}
      82%  {{ opacity: 0.62; }}
      100% {{ transform: translateX(-220px); opacity: 0; }}
    }}
    @keyframes photonPulse {{
      0%, 100% {{ opacity: 0.42; }}
      50% {{ opacity: 0.95; }}
    }}
    @keyframes beaconBlink {{
      0%, 49% {{ opacity: 1; }}
      50%, 100% {{ opacity: 0.2; }}
    }}
    @keyframes shootingStar {{
      0%, 10% {{ transform: translate(-40px, -22px); opacity: 0; }}
      14% {{ opacity: 0.95; }}
      24% {{ transform: translate(230px, 56px); opacity: 0; }}
      100% {{ transform: translate(230px, 56px); opacity: 0; }}
    }}
    @keyframes spinRing {{
      0% {{ transform: rotate(0deg); }}
      100% {{ transform: rotate(360deg); }}
    }}
    .tw-a {{ animation: twinkle 3.1s ease-in-out infinite; }}
    .tw-b {{ animation: twinkle 4.3s ease-in-out infinite; }}
    .tw-c {{ animation: twinkle 5.4s ease-in-out infinite; }}
    .orb-f1 {{ animation: orbitFront 5.4s linear infinite; }}
    .orb-f2 {{ animation: orbitFront 6.6s linear infinite; }}
    .orb-f3 {{ animation: orbitFront 4.7s linear infinite; }}
    .orb-b1 {{ animation: orbitBack 6.8s linear infinite; }}
    .orb-b2 {{ animation: orbitBack 5.6s linear infinite; }}
    .orb-b3 {{ animation: orbitBack 7.4s linear infinite; }}
    .photon {{ animation: photonPulse 3.6s ease-in-out infinite; }}
    .ring-spin {{
      transform-origin: {bh_cx}px {bh_cy}px;
      animation: spinRing 9s linear infinite;
    }}
    .meteor {{ animation: shootingStar 9.5s linear infinite; }}
    .beacon {{ animation: beaconBlink 2.2s steps(1, end) infinite; }}
    .status-sq {{ animation: beaconBlink 2.0s steps(1, end) infinite; }}
    .cursor {{ animation: beaconBlink 1.6s steps(1, end) infinite; }}
    {REDUCED_MOTION}
  </style>

  <rect x="0.5" y="0.5" width="879" height="339" rx="8" fill="{t['surface']}" stroke="{t['border']}" stroke-width="1"/>
  <text x="22" y="25" font-family="{MONO}" font-size="11" font-weight="700" fill="{t['accent']}">KS</text>
  <text x="44" y="25" font-family="{MONO}" font-size="10.5" fill="{t['text_muted']}">/ krisnasantosa15.github.io</text>
  <text x="858" y="25" text-anchor="end" font-family="{MONO}" font-size="10.5" fill="{t['text_secondary']}"><tspan class="status-sq" fill="{t['accent_hi']}">■</tspan> {stats['last7']} commits this week</text>

  <!-- Animated Pixel-Art Bayer-Dithered Horizon -->
  <g clip-path="url(#dioClip)">
    <image href="{diorama_uri}" x="18" y="40" width="844" height="152" preserveAspectRatio="xMidYMid slice" style="image-rendering:pixelated"/>
    <g shape-rendering="crispEdges">
      {''.join(star_rects)}
    </g>
    <g class="meteor" transform="translate(80, 56)" shape-rendering="crispEdges">
      <rect x="0" y="0" width="8" height="4" fill="{DIO_STEEL}" opacity="0.45"/>
      <rect x="8" y="4" width="8" height="4" fill="{DIO_STEEL_HI}" opacity="0.78"/>
      <rect x="16" y="8" width="4" height="4" fill="{DIO_OFF_WHITE}"/>
    </g>
    <g transform="translate({bh_cx}, {bh_cy}) rotate(8)" shape-rendering="crispEdges">
      {back_svg}
    </g>
    <g shape-rendering="crispEdges">
      {''.join(core_pixels)}
      <g class="photon">
        {''.join(ring_pixels)}
      </g>
      <g class="ring-spin">
        <rect x="{bh_cx - 2}" y="{bh_cy - 32}" width="4" height="4" fill="{DIO_OFF_WHITE}"/>
        <rect x="{bh_cx - 2}" y="{bh_cy + 28}" width="4" height="4" fill="{DIO_OFF_WHITE}"/>
      </g>
    </g>
    <g transform="translate({bh_cx}, {bh_cy}) rotate(8)" shape-rendering="crispEdges">
      {front_svg}
    </g>
    <rect class="beacon" x="{beacon_x}" y="{beacon_y}" width="4" height="4" fill="{DIO_OFF_WHITE}" shape-rendering="crispEdges"/>
    <rect x="668" y="60" width="174" height="24" rx="2" fill="#090A0D" fill-opacity="0.88" stroke="#2D333E" stroke-width="1"/>
    <text x="755" y="75.5" text-anchor="middle" font-family="{MONO}" font-size="10" fill="{DIO_OFF_WHITE}">{stats['streak']}d streak · locked in</text>
  </g>
  <rect x="18" y="40" width="844" height="152" rx="4" fill="none" stroke="{t['border']}" stroke-width="1"/>

  <!-- Bottom Split -->
  <text x="26" y="246" font-family="{SANS}" font-size="36" font-weight="800" fill="{t['text_primary']}" letter-spacing="-0.8">Krisna <tspan fill="{t['accent']}">Santosa</tspan></text>
  <text x="26" y="276" font-family="{SANS}" font-size="14" fill="{t['text_secondary']}">I build AI/ML systems for vision &amp; speech,</text>
  <text x="26" y="296" font-family="{SANS}" font-size="14" fill="{t['text_secondary']}">and fast native Rust desktop tools.</text>
  <text x="26" y="321" font-family="{MONO}" font-size="10.8" fill="{t['text_muted']}">latent space enjoyer · indonesia <tspan class="cursor" fill="{t['accent']}">_</tspan></text>

  <line x1="548" y1="210" x2="548" y2="322" stroke="{t['hairline']}" stroke-width="1"/>

  <text x="572" y="232" font-family="{MONO}" font-size="10" fill="{t['text_muted']}" letter-spacing="1.0">CONTRIBUTIONS</text>
  <text x="572" y="246" font-family="{SANS}" font-size="10.5" fill="{t['text_secondary']}">last 12 months</text>
  <text x="854" y="242" text-anchor="end" font-family="{SANS}" font-size="23" font-weight="800" fill="{t['accent_hi']}">{stats['total']:,}</text>
  <line x1="572" y1="256" x2="854" y2="256" stroke="{t['hairline']}" stroke-width="1"/>

  <text x="572" y="274" font-family="{MONO}" font-size="10" fill="{t['text_muted']}" letter-spacing="1.0">STREAK</text>
  <text x="572" y="288" font-family="{SANS}" font-size="10.5" fill="{t['text_secondary']}">{stats['sum30']} this month</text>
  <text x="854" y="284" text-anchor="end" font-family="{SANS}" font-size="20" font-weight="700" fill="{t['text_primary']}">{stats['streak']} days</text>
  <line x1="572" y1="298" x2="854" y2="298" stroke="{t['hairline']}" stroke-width="1"/>

  <text x="572" y="314" font-family="{MONO}" font-size="10" fill="{t['text_muted']}" letter-spacing="1.0">REPOSITORIES</text>
  <text x="572" y="328" font-family="{SANS}" font-size="10.5" fill="{t['text_secondary']}">{stats['stars']} stars · {stats['followers']} followers</text>
  <text x="854" y="324" text-anchor="end" font-family="{SANS}" font-size="20" font-weight="700" fill="{t['text_primary']}">{stats['repos']}</text>
</svg>
"""


def render_col_header(title: str, t: dict, delay: float = 0.0) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="424" height="32" viewBox="0 0 424 32" fill="none">
  <defs>
    <linearGradient id="sweepGrad" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{t['accent']}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{t['accent_hi']}" stop-opacity="0.9"/>
      <stop offset="100%" stop-color="{t['accent']}" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="lineClip">
      <rect x="0" y="26" width="424" height="4"/>
    </clipPath>
  </defs>
  <style>
    @keyframes lineSweep {{
      0%   {{ transform: translateX(-80px); opacity: 0; }}
      12%  {{ opacity: 1; }}
      88%  {{ opacity: 1; }}
      100% {{ transform: translateX(460px); opacity: 0; }}
    }}
    .sweep {{ animation: lineSweep 7.5s ease-in-out {delay:.2f}s infinite; }}
    {REDUCED_MOTION}
  </style>
  <text x="0" y="18" font-family="{MONO}" font-size="10.5" font-weight="600" fill="{t['accent']}" letter-spacing="1.5">{x(title)}</text>
  <line x1="0" y1="28" x2="424" y2="28" stroke="{t['border']}" stroke-width="1"/>
  <g clip-path="url(#lineClip)">
    <rect class="sweep" x="0" y="27.5" width="68" height="1.2" fill="url(#sweepGrad)"/>
  </g>
</svg>
"""


def render_project_row(name: str, desc: str, lang: str, stars: int, show_divider: bool, t: dict, row_idx: int = 0) -> str:
    meta = f"{lang} · ★ {stars}" if stars > 0 else lang
    if len(desc) > 52:
        cut = desc.rfind(" ", 0, 52)
        l1, l2 = desc[:cut], desc[cut + 1 :]
    else:
        l1, l2 = desc, ""

    delay = row_idx * 0.7
    divider = f'<line x1="0" y1="76" x2="424" y2="76" stroke="{t["hairline"]}" stroke-width="1"/>' if show_divider else ""
    line2 = f'<text x="0" y="61" font-family="{SANS}" font-size="12.2" fill="{t["text_secondary"]}">{x(l2)}</text>' if l2 else ""

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="424" height="80" viewBox="0 0 424 80" fill="none">
  <style>
    @keyframes arrowBreath {{
      0%, 76%, 100% {{ transform: translate(0px, 0px); opacity: 0.65; }}
      88% {{ transform: translate(1.5px, -1.5px); opacity: 1; }}
    }}
    .arr {{
      transform-box: fill-box;
      transform-origin: center;
      animation: arrowBreath 6.5s ease-in-out {delay:.2f}s infinite;
    }}
    {REDUCED_MOTION}
  </style>
  <text x="0" y="24" font-family="{SANS}" font-size="14" font-weight="600" fill="{t['text_primary']}">{x(name)}</text>
  <text x="411" y="24" text-anchor="end" font-family="{MONO}" font-size="10.2" fill="{t['text_muted']}">{x(meta)}</text>
  <text class="arr" x="424" y="24" text-anchor="end" font-family="{MONO}" font-size="10.5" fill="{t['accent']}">↗</text>
  <text x="0" y="45" font-family="{SANS}" font-size="12.2" fill="{t['text_secondary']}">{x(l1)}</text>
  {line2}
  {divider}
</svg>
"""


def render_footer_cadence(stats: dict, t: dict) -> str:
    weekly = stats["weekly"]
    w_max = max(weekly) if weekly else 1
    y_base, y_amp = 74.0, 52.0
    pts = []
    last_y = y_base
    for i, val in enumerate(weekly):
        px = (i / max(len(weekly) - 1, 1)) * 880.0
        py = y_base - (val / w_max) * y_amp
        pts.append(f"{px:.1f},{py:.1f}")
        last_y = py
    polyline = " ".join(pts)
    polygon = f"0,{y_base:.1f} " + polyline + f" 880,{y_base:.1f}"

    today_wib = datetime.now(timezone(timedelta(hours=7))).strftime("%Y-%m-%d")

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="880" height="198" viewBox="0 0 880 198" fill="none">
  <defs>
    <linearGradient id="sparkFill" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{t['accent']}" stop-opacity="{t['spark_fill_opacity']}"/>
      <stop offset="100%" stop-color="{t['accent']}" stop-opacity="0.0"/>
    </linearGradient>
    <linearGradient id="scanBeam" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{t['accent']}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{t['accent_hi']}" stop-opacity="{t['scan_opacity']}"/>
      <stop offset="100%" stop-color="{t['accent']}" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="sparkClip">
      <rect x="0" y="0" width="880" height="75"/>
    </clipPath>
  </defs>
  <style>
    @keyframes drawLine {{
      from {{ stroke-dashoffset: 1300; }}
      to   {{ stroke-dashoffset: 0; }}
    }}
    @keyframes scanMove {{
      0%   {{ transform: translateX(-30px); opacity: 0; }}
      10%  {{ opacity: 1; }}
      90%  {{ opacity: 1; }}
      100% {{ transform: translateX(890px); opacity: 0; }}
    }}
    @keyframes radarPing {{
      0%   {{ transform: scale(1); opacity: 0.78; }}
      75%, 100% {{ transform: scale(3.6); opacity: 0; }}
    }}
    .spark-line {{
      stroke-dasharray: 1300;
      animation: drawLine 1.8s ease-out forwards;
    }}
    .scanner {{ animation: scanMove 8.5s linear infinite; }}
    .ping {{
      transform-box: fill-box;
      transform-origin: center;
      animation: radarPing 3.2s ease-out infinite;
    }}
    @media (prefers-reduced-motion: reduce) {{
      * {{ animation: none !important; }}
      .spark-line {{ stroke-dashoffset: 0; }}
    }}
  </style>

  <line x1="0" y1="1" x2="880" y2="1" stroke="{t['border']}" stroke-width="1"/>

  <g transform="translate(0, 14)">
    <g clip-path="url(#sparkClip)">
      <polygon points="{polygon}" fill="url(#sparkFill)"/>
      <rect class="scanner" x="0" y="0" width="28" height="74" fill="url(#scanBeam)"/>
    </g>
    <polyline class="spark-line" points="{polyline}" stroke="{t['accent']}" stroke-width="1.35" stroke-linejoin="round" fill="none"/>
    <line x1="0" y1="74" x2="880" y2="74" stroke="{t['border']}" stroke-width="1"/>

    <circle class="ping" cx="876" cy="{last_y:.1f}" r="3.0" fill="none" stroke="{t['ping_stroke']}" stroke-width="1.1"/>
    <circle cx="876" cy="{last_y:.1f}" r="2.6" fill="{t['ping_core']}"/>

    <text x="0" y="92" font-family="{MONO}" font-size="9.5" fill="{t['text_muted']}">52 weeks ago</text>
    <text x="440" y="92" text-anchor="middle" font-family="{MONO}" font-size="9.5" fill="{t['text_secondary']}">{stats['sum30']} commits last 30d  ·  {stats['streak']}-day streak  ·  {stats['repos']} public repos</text>
    <text x="880" y="92" text-anchor="end" font-family="{MONO}" font-size="9.5" fill="{t['accent']}">Today</text>
  </g>

  <text x="0" y="156" font-family="{SERIF}" font-size="36" font-weight="400" fill="{t['text_primary']}" letter-spacing="-0.4">Krisna Santosa</text>
  <text x="880" y="144" text-anchor="end" font-family="{MONO}" font-size="11" fill="{t['accent']}">AI/ML &amp; Systems Engineer</text>
  <text x="880" y="160" text-anchor="end" font-family="{MONO}" font-size="10.5" fill="{t['text_muted']}">Indonesia · {stats['total']:,} commits / yr · {today_wib}</text>

  <text x="0" y="182" font-family="{SANS}" font-size="13.5" fill="{t['text_secondary']}">Exploring latent spaces, vector retrieval, and quiet software craft.</text>
</svg>
"""


def render_link_pill(label: str, t: dict, delay: float = 0.0) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="168" height="34" viewBox="0 0 168 34" fill="none">
  <defs>
    <linearGradient id="sheenGrad" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{t['accent']}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{t['accent_hi']}" stop-opacity="0.85"/>
      <stop offset="100%" stop-color="{t['accent']}" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="pillClip">
      <rect x="6" y="0" width="156" height="3"/>
    </clipPath>
  </defs>
  <style>
    @keyframes pillSheen {{
      0%, 62% {{ transform: translateX(-60px); opacity: 0; }}
      72%     {{ opacity: 0.9; }}
      92%     {{ transform: translateX(180px); opacity: 0; }}
      100%    {{ transform: translateX(180px); opacity: 0; }}
    }}
    .sheen {{ animation: pillSheen 9.0s ease-in-out {delay:.2f}s infinite; }}
    {REDUCED_MOTION}
  </style>
  <rect x="0.5" y="0.5" width="167" height="33" rx="6" fill="{t['surface_alt']}" stroke="{t['border']}" stroke-width="1"/>
  <g clip-path="url(#pillClip)">
    <rect class="sheen" x="0" y="0.2" width="46" height="1.1" fill="url(#sheenGrad)"/>
  </g>
  <text x="84" y="21" text-anchor="middle" font-family="{MONO}" font-size="10.2" font-weight="600" fill="{t['text_primary']}" letter-spacing="0.9">{x(label)} <tspan fill="{t['accent']}">↗</tspan></text>
</svg>
"""


def write_svg(out_dir: Path, filename: str, content: str) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / filename).write_text(content.strip() + "\n", encoding="utf-8")


def generate_variant(out_dir: Path, stats: dict, theme: dict, diorama_uri: str) -> None:
    write_svg(out_dir, "hero.svg", render_hero(stats, theme, diorama_uri))
    write_svg(out_dir, "col-systems.svg", render_col_header("SYSTEMS & TOOLING", theme, delay=0.0))
    write_svg(out_dir, "col-ai.svg", render_col_header("AI & MACHINE LEARNING", theme, delay=1.2))

    for idx, p in enumerate(SYSTEMS_PROJECTS):
        meta = stats["repo_meta"][p["repo"]]
        write_svg(out_dir, f"{p['slug']}.svg", render_project_row(p["repo"], p["desc"], meta["lang"], meta["stars"], idx < len(SYSTEMS_PROJECTS) - 1, theme, row_idx=idx))

    for idx, p in enumerate(AI_PROJECTS):
        meta = stats["repo_meta"][p["repo"]]
        write_svg(out_dir, f"{p['slug']}.svg", render_project_row(p["repo"], p["desc"], meta["lang"], meta["stars"], idx < len(AI_PROJECTS) - 1, theme, row_idx=idx))

    write_svg(out_dir, "footer-cadence.svg", render_footer_cadence(stats, theme))

    for idx, (fname, label) in enumerate([
        ("link-web.svg", "WEBSITE"),
        ("link-linkedin.svg", "LINKEDIN"),
        ("link-instagram.svg", "INSTAGRAM"),
        ("link-email.svg", "EMAIL"),
        ("link-repos.svg", "REPOSITORIES"),
    ]):
        write_svg(out_dir, fname, render_link_pill(label, theme, delay=idx * 0.35))


def main() -> None:
    token = get_token()
    stats = fetch_profile_data(token)
    diorama_uri = make_pixel_diorama_data_uri()

    generate_variant(ASSETS, stats, DARK_THEME, diorama_uri)
    generate_variant(ASSETS_LIGHT, stats, LIGHT_THEME, diorama_uri)

    dark_count = len(list(ASSETS.glob("*.svg")))
    light_count = len(list(ASSETS_LIGHT.glob("*.svg")))
    print(
        f"Generated {dark_count} dark + {light_count} light SVGs | "
        f"total={stats['total']} streak={stats['streak']}d last7={stats['last7']} "
        f"sum30={stats['sum30']} repos={stats['repos']} stars={stats['stars']}"
    )


if __name__ == "__main__":
    main()
