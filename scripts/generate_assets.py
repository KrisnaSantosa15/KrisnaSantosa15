#!/usr/bin/env python3
"""Generate self-hosted Bento dashboard SVGs for KrisnaSantosa15's GitHub profile.

Uses only the Python 3 standard library. Reads live data from GitHub's GraphQL API
via GITHUB_TOKEN (or `gh auth token` when run locally).
"""

from __future__ import annotations

import json
import math
import os
import subprocess
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

USERNAME = "KrisnaSantosa15"
ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"

# Design system tokens (Steel Blue / Slate Cyan on Obsidian Dark)
BG = "#0D1117"
CARD_TOP = "#131923"
CARD_BOT = "#0F141C"
BORDER = "#212B38"
DIVIDER_LINE = "#1E2733"
TILE_BG = "#161F2C"
TILE_BORDER = "#263447"
STEEL = "#6E9BC0"
CYAN = "#58A6FF"
SKY = "#7DD3FC"
TEXT_PRIMARY = "#F0F6FC"
TEXT_SECONDARY = "#8B949E"
TEXT_MUTED = "#6E7681"
PILL_TEXT = "#9EC5E5"

SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace"

AI_PROJECTS = [
    {
        "slug": "card-bisindo",
        "repo": "realtime-bisindo-classification",
        "title": "BISINDO Sign AI",
        "desc": "Real-time Indonesian sign language via hand landmarks.",
        "fallback_lang": "Jupyter",
        "icon": "hand",
    },
    {
        "slug": "card-quralearn",
        "repo": "api-quralearn",
        "title": "QuraLearn API",
        "desc": "Quran voice & speech recognition API with Transformers.",
        "fallback_lang": "Python",
        "icon": "wave",
    },
    {
        "slug": "card-sudoku",
        "repo": "sudoku-laya-ai",
        "title": "Sudoku Laya AI",
        "desc": "Real-time Sudoku solved by Laya model (~35ms latency).",
        "fallback_lang": "JavaScript",
        "icon": "grid",
    },
    {
        "slug": "card-wastenet",
        "repo": "wastenet-garbage-classifier",
        "title": "WasteNet Vision",
        "desc": "Deep learning vision model sorting 12 waste categories.",
        "fallback_lang": "Jupyter",
        "icon": "leaf",
    },
]

SYSTEMS_PROJECTS = [
    {
        "slug": "card-notch",
        "repo": "notch",
        "title": "Notch",
        "desc": "Dynamic Island for Windows in native Rust (~1 MB bin).",
        "fallback_lang": "Rust",
        "icon": "notch",
    },
    {
        "slug": "card-wharf",
        "repo": "wharf",
        "title": "Wharf",
        "desc": "High-performance desktop dock & companion in Rust.",
        "fallback_lang": "Rust",
        "icon": "dock",
    },
    {
        "slug": "card-search",
        "repo": "search-by-memory",
        "title": "Search by Memory",
        "desc": "Local semantic desktop search with vector retrieval.",
        "fallback_lang": "Rust",
        "icon": "search",
    },
    {
        "slug": "card-astryx",
        "repo": "astryx",
        "title": "Astryx",
        "desc": "Customizable, agent-ready design system in TypeScript.",
        "fallback_lang": "TypeScript",
        "icon": "layers",
    },
]

CORE_STACK = [
    "Python",
    "PyTorch",
    "Transformers",
    "Rust",
    "TypeScript",
    "Next.js",
    "FastAPI",
    "Docker",
]


def get_token() -> str:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        return token.strip()
    try:
        out = subprocess.check_output(["gh", "auth", "token"], text=True, stderr=subprocess.DEVNULL)
        return out.strip()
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
    repo_aliases = []
    all_projects = AI_PROJECTS + SYSTEMS_PROJECTS
    for idx, p in enumerate(all_projects):
        repo_aliases.append(
            f'r{idx}: repository(owner: "{USERNAME}", name: "{p["repo"]}") {{ '
            "name stargazerCount primaryLanguage { name } }"
        )

    query = f"""
    query($login: String!) {{
      user(login: $login) {{
        followers {{ totalCount }}
        repositories(privacy: PUBLIC, ownerAffiliations: OWNER) {{
          totalCount
        }}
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

    # Paginate all public repos owned by user to compute exact total stars
    total_stars = 0
    cursor = None
    while True:
        star_query = """
        query($login: String!, $cursor: String) {
          user(login: $login) {
            repositories(first: 100, after: $cursor, privacy: PUBLIC, ownerAffiliations: OWNER) {
              pageInfo { hasNextPage endCursor }
              nodes { stargazerCount }
            }
          }
        }
        """
        page = graphql(token, star_query, {"login": USERNAME, "cursor": cursor})["user"]["repositories"]
        total_stars += sum(n["stargazerCount"] for n in page["nodes"])
        if not page["pageInfo"]["hasNextPage"]:
            break
        cursor = page["pageInfo"]["endCursor"]

    user = data["user"]
    cal = user["contributionsCollection"]["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]]

    # Current streak (count backwards; tolerate today being 0 if yesterday > 0)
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
    best30 = max((d["contributionCount"] for d in last30), default=0)
    avg30 = sum30 / len(last30) if last30 else 0.0

    repo_meta: dict[str, dict] = {}
    for idx, p in enumerate(all_projects):
        node = data.get(f"r{idx}")
        if node:
            lang = (node.get("primaryLanguage") or {}).get("name") or p["fallback_lang"]
            if lang == "Jupyter Notebook":
                lang = "Jupyter"
            repo_meta[p["repo"]] = {
                "stars": node.get("stargazerCount", 0),
                "lang": lang,
            }
        else:
            repo_meta[p["repo"]] = {
                "stars": 0,
                "lang": p["fallback_lang"],
            }

    return {
        "total_contributions": cal["totalContributions"],
        "streak": streak,
        "last7": last7,
        "last30": last30,
        "sum30": sum30,
        "best30": best30,
        "avg30": avg30,
        "public_repos": user["repositories"]["totalCount"],
        "followers": user["followers"]["totalCount"],
        "total_stars": total_stars,
        "repo_meta": repo_meta,
    }


def x(text: str) -> str:
    return escape(str(text), {'"': "&quot;", "'": "&apos;"})


def card_defs(grad_id: str = "cardBg") -> str:
    return f"""
    <linearGradient id="{grad_id}" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{CARD_TOP}"/>
      <stop offset="100%" stop-color="{CARD_BOT}"/>
    </linearGradient>
    <linearGradient id="accentGrad" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{STEEL}"/>
      <stop offset="100%" stop-color="{CYAN}"/>
    </linearGradient>
    <linearGradient id="skyGrad" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{SKY}"/>
      <stop offset="50%" stop-color="{CYAN}"/>
      <stop offset="100%" stop-color="{STEEL}"/>
    </linearGradient>
    """


def render_hero(stats: dict) -> str:
    total_contribs = f"{stats['total_contributions']:,}"
    streak = stats["streak"]
    last7 = stats["last7"]
    repos = stats["public_repos"]
    stars = stats["total_stars"]
    followers = stats["followers"]

    # Deterministic perspective dot grid inside banner (y=42..188, x=18..862)
    dots = []
    for row in range(6):
        y = 58 + row * 24
        opacity = 0.08 + row * 0.025
        for col in range(28):
            cx = 36 + col * 30 + (row % 2) * 14
            if cx > 848:
                continue
            r = 1.0 if row < 3 else 1.25
            dots.append(f'<circle cx="{cx}" cy="{y}" r="{r}" fill="{STEEL}" opacity="{opacity:.2f}"/>')

    # Latent space constellation nodes
    nodes = [
        (110, 88, 3.0, "d1"),
        (178, 128, 2.5, "d2"),
        (246, 76, 3.2, "d3"),
        (312, 118, 2.6, "d1"),
        (225, 152, 2.2, "d2"),
        (382, 86, 2.8, "d3"),
        (498, 92, 2.6, "d2"),
        (556, 134, 3.1, "d1"),
        (612, 78, 2.4, "d3"),
        (670, 118, 2.2, "d2"),
        (74, 140, 2.0, "d3"),
        (146, 66, 1.9, "d1"),
    ]
    edges = [
        (0, 1), (0, 11), (1, 4), (1, 2), (2, 3), (3, 5),
        (2, 11), (0, 10), (4, 10), (6, 7), (6, 8), (7, 9), (8, 9),
    ]
    edge_svg = []
    for a, b in edges:
        x1, y1 = nodes[a][0], nodes[a][1]
        x2, y2 = nodes[b][0], nodes[b][1]
        edge_svg.append(
            f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{STEEL}" stroke-opacity="0.28" stroke-width="1"/>'
        )
    # Faint links toward singularity center (440, 115)
    for idx in (3, 5, 6):
        nx, ny = nodes[idx][0], nodes[idx][1]
        edge_svg.append(
            f'<line x1="{nx}" y1="{ny}" x2="440" y2="115" stroke="{CYAN}" stroke-opacity="0.18" stroke-width="1" stroke-dasharray="3 4"/>'
        )

    node_svg = []
    for nx, ny, r, cls in nodes:
        node_svg.append(
            f'<circle class="node {cls}" cx="{nx}" cy="{ny}" r="{r}" fill="{SKY}" opacity="0.85"/>'
        )

    bubble_text = f"latent space · {last7} commits this week"

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="880" height="340" viewBox="0 0 880 340" fill="none">
  <defs>
    {card_defs()}
    <radialGradient id="bannerGlow" cx="50%" cy="50%" r="52%">
      <stop offset="0%" stop-color="#1E3A5F" stop-opacity="0.72"/>
      <stop offset="45%" stop-color="#13233A" stop-opacity="0.35"/>
      <stop offset="100%" stop-color="#0B1018" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="coreGlow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{SKY}" stop-opacity="0.95"/>
      <stop offset="28%" stop-color="{CYAN}" stop-opacity="0.45"/>
      <stop offset="68%" stop-color="{STEEL}" stop-opacity="0.10"/>
      <stop offset="100%" stop-color="{STEEL}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="bannerBg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#090E16"/>
      <stop offset="50%" stop-color="#0D1624"/>
      <stop offset="100%" stop-color="#090E16"/>
    </linearGradient>
    <clipPath id="bannerClip">
      <rect x="18" y="42" width="844" height="146" rx="10"/>
    </clipPath>
    <filter id="softGlow" x="-40%" y="-40%" width="180%" height="180%">
      <feGaussianBlur stdDeviation="4" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
  </defs>
  <style>
    @keyframes pulseDot {{
      0%, 100% {{ opacity: 1; transform: scale(1); }}
      50% {{ opacity: 0.4; transform: scale(0.85); }}
    }}
    @keyframes floatSlow {{
      0%, 100% {{ transform: translateY(0px); }}
      50% {{ transform: translateY(-4px); }}
    }}
    @keyframes ringPulse {{
      0%, 100% {{ opacity: 0.55; stroke-dashoffset: 0; }}
      50% {{ opacity: 0.95; stroke-dashoffset: -18; }}
    }}
    @keyframes nodeBlink {{
      0%, 100% {{ opacity: 0.42; }}
      50% {{ opacity: 1; }}
    }}
    .live-dot {{
      transform-box: fill-box;
      transform-origin: center;
      animation: pulseDot 2.2s ease-in-out infinite;
    }}
    .probe {{
      animation: floatSlow 3.8s ease-in-out infinite;
    }}
    .orbit-ring {{
      animation: ringPulse 7s linear infinite;
    }}
    .node.d1 {{ animation: nodeBlink 3.1s ease-in-out infinite; }}
    .node.d2 {{ animation: nodeBlink 4.2s ease-in-out 0.8s infinite; }}
    .node.d3 {{ animation: nodeBlink 3.7s ease-in-out 1.6s infinite; }}
  </style>

  <!-- Outer Bento Card -->
  <rect x="0.5" y="0.5" width="879" height="339" rx="14" fill="url(#cardBg)" stroke="{BORDER}" stroke-width="1"/>

  <!-- Top Status Bar -->
  <text x="26" y="27" font-family="{MONO}" font-size="12" font-weight="700" fill="{STEEL}" letter-spacing="0.5">&lt;KS/&gt;</text>
  <text x="72" y="27" font-family="{MONO}" font-size="11" fill="{TEXT_MUTED}">krisnasantosa15.github.io</text>

  <circle class="live-dot" cx="656" cy="23" r="3.5" fill="{CYAN}"/>
  <text x="858" y="27" text-anchor="end" font-family="{MONO}" font-size="11" font-weight="600" fill="{TEXT_SECONDARY}" letter-spacing="0.8">&gt;_ BUILDING · {streak}D STREAK</text>

  <!-- Latent Space Constellation Banner -->
  <g clip-path="url(#bannerClip)">
    <rect x="18" y="42" width="844" height="146" rx="10" fill="url(#bannerBg)"/>
    <rect x="18" y="42" width="844" height="146" rx="10" fill="url(#bannerGlow)"/>
    {''.join(dots)}

    <!-- Diagonal Latent Space Orbital Rings -->
    <g transform="translate(440, 115) rotate(-13)">
      <ellipse class="orbit-ring" cx="0" cy="0" rx="260" ry="26" stroke="{STEEL}" stroke-opacity="0.34" stroke-width="1.2" stroke-dasharray="10 8" fill="none"/>
      <ellipse cx="0" cy="0" rx="195" ry="18" stroke="{CYAN}" stroke-opacity="0.45" stroke-width="1.3" fill="none"/>
      <ellipse cx="0" cy="0" rx="125" ry="11" stroke="{SKY}" stroke-opacity="0.35" stroke-width="1.1" fill="none"/>
    </g>
    <g transform="translate(440, 115) rotate(7)">
      <ellipse cx="0" cy="0" rx="165" ry="44" stroke="{STEEL}" stroke-opacity="0.22" stroke-width="1" stroke-dasharray="4 6" fill="none"/>
    </g>

    <!-- Edges & Constellation Nodes -->
    {''.join(edge_svg)}
    {''.join(node_svg)}

    <!-- Singularity Core -->
    <circle cx="440" cy="115" r="56" fill="url(#coreGlow)"/>
    <circle cx="440" cy="115" r="24" fill="#0A111A" stroke="{CYAN}" stroke-opacity="0.9" stroke-width="2" filter="url(#softGlow)"/>
    <circle cx="440" cy="115" r="19" fill="#070B12" stroke="{SKY}" stroke-opacity="0.4" stroke-width="1"/>
    <circle cx="440" cy="115" r="7" fill="{SKY}" opacity="0.22"/>
    <circle cx="440" cy="115" r="2.6" fill="#E0F2FE"/>

    <!-- Minimal Label on Bottom-Left of Banner -->
    <text x="34" y="172" font-family="{MONO}" font-size="10" fill="{STEEL}" opacity="0.72" letter-spacing="1.4">LATENT SPACE // EMBEDDING FIELD</text>

    <!-- Tiny Floating Probe Companion + Speech Bubble -->
    <g class="probe">
      <!-- Speech bubble -->
      <rect x="594" y="106" width="246" height="24" rx="12" fill="#0D1420" fill-opacity="0.92" stroke="{TILE_BORDER}" stroke-width="1"/>
      <polygon points="802,130 810,130 808,137" fill="#0D1420" stroke="{TILE_BORDER}" stroke-width="1"/>
      <line x1="803" y1="130" x2="809" y2="130" stroke="#0D1420" stroke-width="1.5"/>
      <text x="717" y="122" text-anchor="middle" font-family="{MONO}" font-size="10.2" fill="{SKY}">{x(bubble_text)}</text>

      <!-- Tiny satellite/probe avatar -->
      <g transform="translate(796, 142)">
        <line x1="12" y1="0" x2="12" y2="5" stroke="{SKY}" stroke-width="1.4"/>
        <circle cx="12" cy="0" r="1.8" fill="{CYAN}"/>
        <rect x="3" y="5" width="18" height="14" rx="5" fill="#162232" stroke="{STEEL}" stroke-width="1.4"/>
        <rect x="6.5" y="9" width="11" height="5.5" rx="2.2" fill="#08101A"/>
        <circle cx="9.6" cy="11.8" r="1.2" fill="{SKY}"/>
        <circle cx="14.4" cy="11.8" r="1.2" fill="{SKY}"/>
        <rect x="0" y="9" width="3" height="6" rx="1.2" fill="{STEEL}"/>
        <rect x="21" y="9" width="3" height="6" rx="1.2" fill="{STEEL}"/>
        <rect x="7" y="19" width="10" height="7" rx="2.5" fill="#1D2D42" stroke="{STEEL}" stroke-width="1.2"/>
        <circle cx="12" cy="22.5" r="1.4" fill="{CYAN}"/>
      </g>
    </g>
  </g>
  <rect x="18" y="42" width="844" height="146" rx="10" fill="none" stroke="{TILE_BORDER}" stroke-width="1"/>

  <!-- Bottom Hero Content: Left Identity -->
  <text x="28" y="242" font-family="{SANS}" font-size="34" font-weight="800" fill="{TEXT_PRIMARY}" letter-spacing="-0.6">Krisna <tspan fill="url(#accentGrad)">Santosa</tspan></text>

  <text x="28" y="272" font-family="{SANS}" font-size="14" fill="#A5B4C4">I build AI/ML systems, native Rust desktop tools,</text>
  <text x="28" y="292" font-family="{SANS}" font-size="14" fill="#A5B4C4">and full-stack web products.</text>

  <text x="28" y="319" font-family="{MONO}" font-size="11.5" fill="{TEXT_MUTED}">ai/ml engineer · systems &amp; full-stack builder · latent space enjoyer</text>

  <!-- Vertical Separator -->
  <line x1="544" y1="208" x2="544" y2="320" stroke="{DIVIDER_LINE}" stroke-width="1"/>

  <!-- Right Live Stats -->
  <!-- Row 1: Contributions -->
  <text x="568" y="227" font-family="{MONO}" font-size="10.5" font-weight="600" fill="{TEXT_SECONDARY}" letter-spacing="1.0">CONTRIBUTIONS</text>
  <text x="568" y="242" font-family="{SANS}" font-size="11" fill="{TEXT_MUTED}">last 12 months</text>
  <text x="852" y="238" text-anchor="end" font-family="{SANS}" font-size="25" font-weight="800" fill="{CYAN}">{x(total_contribs)}</text>

  <line x1="568" y1="252" x2="852" y2="252" stroke="{DIVIDER_LINE}" stroke-width="1"/>

  <!-- Row 2: Streak -->
  <text x="568" y="270" font-family="{MONO}" font-size="10.5" font-weight="600" fill="{TEXT_SECONDARY}" letter-spacing="1.0">CURRENT STREAK</text>
  <text x="568" y="285" font-family="{SANS}" font-size="11" fill="{TEXT_MUTED}">{last7} commits this week</text>
  <text x="852" y="281" text-anchor="end" font-family="{SANS}" font-size="21" font-weight="800" fill="{TEXT_PRIMARY}">{streak} days</text>

  <line x1="568" y1="295" x2="852" y2="295" stroke="{DIVIDER_LINE}" stroke-width="1"/>

  <!-- Row 3: Open Source -->
  <text x="568" y="312" font-family="{MONO}" font-size="10.5" font-weight="600" fill="{TEXT_SECONDARY}" letter-spacing="1.0">OPEN SOURCE</text>
  <text x="568" y="326" font-family="{SANS}" font-size="11" fill="{TEXT_MUTED}">{stars} stars · {followers} followers</text>
  <text x="852" y="322" text-anchor="end" font-family="{SANS}" font-size="21" font-weight="800" fill="{TEXT_PRIMARY}">{repos} repos</text>
</svg>
"""


def render_divider(title: str, right_label: str) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="880" height="44" viewBox="0 0 880 44" fill="none">
  <defs>
    {card_defs()}
    <linearGradient id="waveStroke" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{STEEL}" stop-opacity="0"/>
      <stop offset="35%" stop-color="{STEEL}" stop-opacity="0.38"/>
      <stop offset="65%" stop-color="{CYAN}" stop-opacity="0.48"/>
      <stop offset="100%" stop-color="{STEEL}" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="divClip">
      <rect x="0.5" y="0.5" width="879" height="43" rx="10"/>
    </clipPath>
  </defs>
  <style>
    @keyframes slideWave {{
      0% {{ transform: translateX(-24px); }}
      50% {{ transform: translateX(24px); }}
      100% {{ transform: translateX(-24px); }}
    }}
    .wave {{ animation: slideWave 8s ease-in-out infinite; }}
  </style>
  <rect x="0.5" y="0.5" width="879" height="43" rx="10" fill="url(#cardBg)" stroke="{BORDER}" stroke-width="1"/>
  <g clip-path="url(#divClip)">
    <g class="wave">
      <path d="M-40 28 Q 140 8, 320 26 T 680 22 T 940 28" stroke="url(#waveStroke)" stroke-width="1.6" fill="none"/>
      <path d="M-40 16 Q 180 34, 380 18 T 760 28 T 940 14" stroke="url(#waveStroke)" stroke-width="1" opacity="0.65" fill="none"/>
    </g>
  </g>
  <rect x="16" y="18" width="6" height="6" rx="1.5" fill="{CYAN}"/>
  <text x="31" y="26" font-family="{MONO}" font-size="12" font-weight="700" fill="{TEXT_PRIMARY}" letter-spacing="1.6">{x(title)}</text>
  <text x="860" y="26" text-anchor="end" font-family="{MONO}" font-size="11" fill="{STEEL}">{x(right_label)}</text>
</svg>
"""


def icon_svg(name: str) -> str:
    # Drawn inside a 44x44 tile centered at (22, 22)
    icons = {
        "hand": f"""
          <path d="M16 24V15.5a1.5 1.5 0 0 1 3 0V21m0-7.5a1.5 1.5 0 0 1 3 0V21m0-6.5a1.5 1.5 0 0 1 3 0V21m0-4.5a1.5 1.5 0 0 1 3 0v7.5a7 7 0 0 1-7 7h-2a6 6 0 0 1-5.2-3l-2.4-4.2a1.4 1.4 0 0 1 2.4-1.4L16 25z" stroke="{SKY}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
        """,
        "wave": f"""
          <line x1="12" y1="22" x2="12" y2="22" stroke="{STEEL}" stroke-width="2.4" stroke-linecap="round"/>
          <line x1="17" y1="16" x2="17" y2="28" stroke="{SKY}" stroke-width="2.4" stroke-linecap="round"/>
          <line x1="22" y1="12" x2="22" y2="32" stroke="{CYAN}" stroke-width="2.4" stroke-linecap="round"/>
          <line x1="27" y1="17" x2="27" y2="27" stroke="{SKY}" stroke-width="2.4" stroke-linecap="round"/>
          <line x1="32" y1="20" x2="32" y2="24" stroke="{STEEL}" stroke-width="2.4" stroke-linecap="round"/>
        """,
        "grid": f"""
          <rect x="13" y="13" width="18" height="18" rx="3" stroke="{STEEL}" stroke-width="1.6" fill="none"/>
          <line x1="19" y1="13" x2="19" y2="31" stroke="{STEEL}" stroke-width="1.4"/>
          <line x1="25" y1="13" x2="25" y2="31" stroke="{STEEL}" stroke-width="1.4"/>
          <line x1="13" y1="19" x2="31" y2="19" stroke="{STEEL}" stroke-width="1.4"/>
          <line x1="13" y1="25" x2="31" y2="25" stroke="{STEEL}" stroke-width="1.4"/>
          <rect x="19" y="19" width="6" height="6" fill="{CYAN}" fill-opacity="0.35"/>
        """,
        "leaf": f"""
          <path d="M15 29c0-9 6-15 15-15 0 9-6 15-15 15z" stroke="{SKY}" stroke-width="1.7" stroke-linejoin="round" fill="{CYAN}" fill-opacity="0.16"/>
          <path d="M14 30l9-9" stroke="{CYAN}" stroke-width="1.6" stroke-linecap="round"/>
        """,
        "notch": f"""
          <rect x="11" y="16" width="22" height="12" rx="6" fill="#0B111A" stroke="{CYAN}" stroke-width="1.7"/>
          <circle cx="17.5" cy="22" r="2.2" fill="{SKY}"/>
          <rect x="22" y="20.5" width="7" height="3" rx="1.5" fill="{STEEL}"/>
        """,
        "dock": f"""
          <rect x="11" y="22" width="22" height="8" rx="4" fill="#0B111A" stroke="{STEEL}" stroke-width="1.6"/>
          <circle cx="16.5" cy="18" r="2.1" fill="{STEEL}"/>
          <circle cx="22" cy="16.5" r="2.5" fill="{CYAN}"/>
          <circle cx="27.5" cy="18" r="2.1" fill="{SKY}"/>
        """,
        "search": f"""
          <circle cx="20.5" cy="20.5" r="6.5" stroke="{SKY}" stroke-width="1.7" fill="{CYAN}" fill-opacity="0.12"/>
          <line x1="25.5" y1="25.5" x2="30.5" y2="30.5" stroke="{CYAN}" stroke-width="2" stroke-linecap="round"/>
          <circle cx="18.8" cy="19.2" r="1.1" fill="{SKY}"/>
          <circle cx="22.3" cy="21.7" r="1.1" fill="{STEEL}"/>
        """,
        "layers": f"""
          <polygon points="22,12 31,17 22,22 13,17" stroke="{SKY}" stroke-width="1.6" stroke-linejoin="round" fill="{CYAN}" fill-opacity="0.22"/>
          <polyline points="13,22 22,27 31,22" stroke="{CYAN}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
          <polyline points="13,26.5 22,31.5 31,26.5" stroke="{STEEL}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
        """,
    }
    return icons.get(name, icons["layers"])


def render_project_card(project: dict, meta: dict) -> str:
    title = project["title"]
    desc = project["desc"]
    lang = meta["lang"]
    stars = meta["stars"]
    badge_text = f"{lang} · ★ {stars}" if stars > 0 else lang

    # Measure badge width cleanly using mono approximation
    badge_w = max(54, int(len(badge_text) * 6.2 + 18))
    # Position badge immediately right of title (tuned for sans bold 15px width)
    title_w = int(len(title) * 7.8)
    badge_x = min(78 + title_w + 10, 392 - badge_w)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="434" height="94" viewBox="0 0 434 94" fill="none">
  <defs>
    {card_defs()}
  </defs>
  <rect x="0.5" y="0.5" width="433" height="93" rx="12" fill="url(#cardBg)" stroke="{BORDER}" stroke-width="1"/>

  <!-- Icon Tile -->
  <g transform="translate(18, 25)">
    <rect width="44" height="44" rx="10" fill="{TILE_BG}" stroke="{TILE_BORDER}" stroke-width="1"/>
    {icon_svg(project['icon'])}
  </g>

  <!-- Title -->
  <text x="78" y="42" font-family="{SANS}" font-size="15" font-weight="700" fill="{TEXT_PRIMARY}">{x(title)}</text>

  <!-- Language / Star Pill -->
  <rect x="{badge_x}" y="27" width="{badge_w}" height="19" rx="9.5" fill="{TILE_BG}" stroke="{TILE_BORDER}" stroke-width="1"/>
  <text x="{badge_x + badge_w / 2:.1f}" y="40" text-anchor="middle" font-family="{MONO}" font-size="10" fill="{PILL_TEXT}">{x(badge_text)}</text>

  <!-- Description -->
  <text x="78" y="64" font-family="{SANS}" font-size="12" fill="{TEXT_SECONDARY}">{x(desc)}</text>

  <!-- External arrow -->
  <text x="412" y="34" text-anchor="end" font-family="{SANS}" font-size="15" font-weight="600" fill="{STEEL}">↗</text>
</svg>
"""


def render_activity(stats: dict) -> str:
    last30 = stats["last30"]
    sum30 = stats["sum30"]
    best30 = stats["best30"]
    avg30 = stats["avg30"]
    streak = stats["streak"]

    chart_x = 28
    chart_w = 824
    chart_top = 80
    chart_h = 74
    n = max(len(last30), 1)
    step = chart_w / n
    bar_w = max(8.0, step - 7.0)
    peak = max(best30, 1)

    bars = []
    for i, day in enumerate(last30):
        count = day["contributionCount"]
        bx = chart_x + i * step + (step - bar_w) / 2
        if count <= 0:
            bh = 3.0
            fill = "#1B2430"
        else:
            bh = max(5.0, (count / peak) * chart_h)
            fill = "url(#peakBar)" if count == best30 else "url(#barGrad)"
        by = chart_top + chart_h - bh
        bars.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" rx="3" fill="{fill}"/>')
        if i == len(last30) - 1:
            tx = bx + bar_w / 2
            bars.append(
                f'<text x="{tx:.1f}" y="{chart_top + chart_h + 13}" text-anchor="middle" font-family="{MONO}" font-size="9.5" fill="{SKY}">Today</text>'
            )
        elif i == 0:
            bars.append(
                f'<text x="{bx + bar_w / 2:.1f}" y="{chart_top + chart_h + 13}" text-anchor="start" font-family="{MONO}" font-size="9.5" fill="{TEXT_MUTED}">-30d</text>'
            )
        elif i == len(last30) // 2:
            bars.append(
                f'<text x="{bx + bar_w / 2:.1f}" y="{chart_top + chart_h + 13}" text-anchor="middle" font-family="{MONO}" font-size="9.5" fill="{TEXT_MUTED}">-15d</text>'
            )

    # Core Stack pills row
    stack_label = "CORE STACK"
    pill_x = 122
    pills = []
    for tech in CORE_STACK:
        pw = max(62, int(len(tech) * 7.2 + 24))
        pills.append(
            f'<rect x="{pill_x}" y="179" width="{pw}" height="24" rx="12" fill="{TILE_BG}" stroke="{TILE_BORDER}" stroke-width="1"/>'
            f'<text x="{pill_x + pw / 2:.1f}" y="195" text-anchor="middle" font-family="{MONO}" font-size="10.5" fill="{PILL_TEXT}">{x(tech)}</text>'
        )
        pill_x += pw + 10

    metrics = [
        (28, f"{sum30:,}", "This Month"),
        (240, f"{best30:,}", "Best Day"),
        (452, f"{avg30:.1f}", "Daily Average"),
        (664, f"{streak}d", "Current Streak"),
    ]
    metric_svg = []
    for mx, val, label in metrics:
        metric_svg.append(
            f'<text x="{mx}" y="38" font-family="{SANS}" font-size="22" font-weight="800" fill="{TEXT_PRIMARY}">{x(val)}</text>'
            f'<text x="{mx}" y="54" font-family="{MONO}" font-size="10.5" fill="{TEXT_MUTED}">{x(label)}</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="880" height="218" viewBox="0 0 880 218" fill="none">
  <defs>
    {card_defs()}
    <linearGradient id="barGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{STEEL}"/>
      <stop offset="100%" stop-color="#1E3A5F"/>
    </linearGradient>
    <linearGradient id="peakBar" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{SKY}"/>
      <stop offset="55%" stop-color="{CYAN}"/>
      <stop offset="100%" stop-color="#1E3A5F"/>
    </linearGradient>
  </defs>
  <rect x="0.5" y="0.5" width="879" height="217" rx="12" fill="url(#cardBg)" stroke="{BORDER}" stroke-width="1"/>

  <!-- Top Metrics -->
  {''.join(metric_svg)}

  <!-- Subtle Horizontal Gridlines -->
  <line x1="28" y1="80" x2="852" y2="80" stroke="{DIVIDER_LINE}" stroke-width="1" stroke-dasharray="3 4"/>
  <line x1="28" y1="117" x2="852" y2="117" stroke="{DIVIDER_LINE}" stroke-width="1" stroke-dasharray="3 4"/>
  <line x1="28" y1="154" x2="852" y2="154" stroke="{DIVIDER_LINE}" stroke-width="1"/>

  <!-- 30-day Bars -->
  {''.join(bars)}

  <!-- Stack Footer Row -->
  <line x1="28" y1="170" x2="852" y2="170" stroke="{DIVIDER_LINE}" stroke-width="1"/>
  <text x="28" y="195" font-family="{MONO}" font-size="10.5" font-weight="600" fill="{TEXT_MUTED}" letter-spacing="1.0">{stack_label}</text>
  {''.join(pills)}
</svg>
"""


def render_pill(label: str) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="168" height="38" viewBox="0 0 168 38" fill="none">
  <defs>
    {card_defs()}
  </defs>
  <rect x="0.5" y="0.5" width="167" height="37" rx="10" fill="url(#cardBg)" stroke="{BORDER}" stroke-width="1"/>
  <text x="84" y="23" text-anchor="middle" font-family="{MONO}" font-size="11" font-weight="600" fill="{TEXT_PRIMARY}" letter-spacing="0.9">{x(label)} <tspan fill="{STEEL}">↗</tspan></text>
</svg>
"""


def render_footer() -> str:
    particles = []
    for i in range(18):
        px = 40 + i * 47
        py = 34 + math.sin(i * 0.9) * 18
        r = 1.1 + (i % 3) * 0.5
        op = 0.22 + (i % 4) * 0.12
        particles.append(f'<circle cx="{px}" cy="{py:.1f}" r="{r:.1f}" fill="{SKY}" opacity="{op:.2f}"/>')

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="880" height="68" viewBox="0 0 880 68" fill="none">
  <defs>
    {card_defs()}
    <linearGradient id="footerWave" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{STEEL}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{CYAN}" stop-opacity="0.34"/>
      <stop offset="100%" stop-color="{STEEL}" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="footClip">
      <rect x="0.5" y="0.5" width="879" height="67" rx="12"/>
    </clipPath>
  </defs>
  <style>
    @keyframes waveDrift {{
      0%, 100% {{ transform: translateX(-18px); }}
      50% {{ transform: translateX(18px); }}
    }}
    .fw {{ animation: waveDrift 9s ease-in-out infinite; }}
  </style>
  <rect x="0.5" y="0.5" width="879" height="67" rx="12" fill="url(#cardBg)" stroke="{BORDER}" stroke-width="1"/>
  <g clip-path="url(#footClip)">
    <g class="fw">
      <path d="M-40 42 Q 180 14, 440 40 T 920 30" stroke="url(#footerWave)" stroke-width="2" fill="none"/>
      <path d="M-40 24 Q 240 54, 520 26 T 920 44" stroke="url(#footerWave)" stroke-width="1.2" opacity="0.65" fill="none"/>
      {''.join(particles)}
    </g>
  </g>
  <text x="440" y="39" text-anchor="middle" font-family="{MONO}" font-size="11.5" font-weight="600" fill="{PILL_TEXT}" letter-spacing="1.6">LATENT SPACE ENJOYER · LET&apos;S BUILD SOMETHING MEANINGFUL</text>
</svg>
"""


def write_svg(filename: str, content: str) -> None:
    path = ASSETS / filename
    path.write_text(content.strip() + "\n", encoding="utf-8")


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    token = get_token()
    stats = fetch_profile_data(token)

    write_svg("hero.svg", render_hero(stats))
    write_svg("divider-ai.svg", render_divider("AI & MACHINE LEARNING", "View more ↗"))
    write_svg("divider-systems.svg", render_divider("SYSTEMS & FULL-STACK", "View more ↗"))
    write_svg("divider-activity.svg", render_divider("CONTRIBUTION PULSE", "Last 30 days"))

    for proj in AI_PROJECTS + SYSTEMS_PROJECTS:
        meta = stats["repo_meta"][proj["repo"]]
        write_svg(f"{proj['slug']}.svg", render_project_card(proj, meta))

    write_svg("activity.svg", render_activity(stats))

    for slug, label in [
        ("pill-portfolio.svg", "PORTFOLIO"),
        ("pill-linkedin.svg", "LINKEDIN"),
        ("pill-instagram.svg", "INSTAGRAM"),
        ("pill-email.svg", "EMAIL"),
        ("pill-repos.svg", "REPOSITORIES"),
    ]:
        write_svg(slug, render_pill(label))

    write_svg("footer.svg", render_footer())

    print(
        f"Generated {len(list(ASSETS.glob('*.svg')))} SVGs | "
        f"contributions={stats['total_contributions']} streak={stats['streak']}d "
        f"last7={stats['last7']} repos={stats['public_repos']} stars={stats['total_stars']}"
    )


if __name__ == "__main__":
    main()
