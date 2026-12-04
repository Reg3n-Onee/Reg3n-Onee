import json
import os
import urllib.request
from datetime import datetime, timezone

USER = os.environ.get("GH_USER", "Reg3n-Onee")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT = os.environ.get("OUT_DIR", "assets")

PALETTE = ["#22d3ee", "#60a5fa", "#818cf8", "#a78bfa", "#f472b6", "#fbbf24", "#34d399", "#94a3b8"]

FONT_SANS = "'Segoe UI',-apple-system,Helvetica,Arial,sans-serif"
FONT_MONO = "'JetBrains Mono','Fira Code',Consolas,'Courier New',monospace"


def api(path):
    req = urllib.request.Request(f"https://api.github.com{path}")
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("User-Agent", USER)
    if TOKEN:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def collect():
    user = api(f"/users/{USER}")
    repos, page = [], 1
    while True:
        batch = api(f"/users/{USER}/repos?per_page=100&type=owner&page={page}")
        repos += batch
        if len(batch) < 100:
            break
        page += 1
    own = [r for r in repos if not r.get("fork")]
    langs = {}
    for r in own:
        try:
            for k, v in api(f"/repos/{USER}/{r['name']}/languages").items():
                langs[k] = langs.get(k, 0) + v
        except Exception:
            pass
    try:
        commits = api(f"/search/commits?q=author:{USER}&per_page=1")["total_count"]
    except Exception:
        commits = None
    pushed = [r["pushed_at"] for r in own if r.get("pushed_at")]
    return {
        "repos": len(own),
        "stars": sum(r.get("stargazers_count", 0) for r in own),
        "followers": user.get("followers", 0),
        "commits": commits,
        "created": user.get("created_at"),
        "last_push": max(pushed) if pushed else None,
        "langs": langs,
    }


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def fmt(n):
    if n is None:
        return "—"
    if n >= 1000:
        return f"{n / 1000:.1f}k"
    return str(n)


def shell(w, h, title, body, style=""):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">
  <defs>
    <linearGradient id="acc" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#22d3ee"/>
      <stop offset="1" stop-color="#a78bfa"/>
    </linearGradient>
    <style>
      .mono{{font-family:{FONT_MONO}}}
      .sans{{font-family:{FONT_SANS}}}
      .row{{opacity:0;animation:rise .6s cubic-bezier(.2,.8,.2,1) forwards}}
      @keyframes rise{{from{{opacity:0;transform:translateY(8px)}}to{{opacity:1;transform:translateY(0)}}}}
      {style}
    </style>
  </defs>
  <rect width="{w}" height="{h}" rx="18" fill="#0b1220"/>
  <rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="17" fill="none" stroke="#24304f"/>
  <text x="24" y="34" class="mono" font-size="13" fill="#64748b">{esc(title)}</text>
{body}
</svg>
"""


def stats_svg(d):
    now = datetime.now(timezone.utc)
    years = "—"
    if d["created"]:
        created = datetime.fromisoformat(d["created"].replace("Z", "+00:00"))
        years = f"{(now - created).days / 365.25:.1f}"
    last = "—"
    if d["last_push"]:
        days = (now - datetime.fromisoformat(d["last_push"].replace("Z", "+00:00"))).days
        last = "today" if days == 0 else f"{days}d ago"
    items = [
        ("COMMITS", fmt(d["commits"]), "#22d3ee"),
        ("REPOS", fmt(d["repos"]), "#60a5fa"),
        ("STARS", fmt(d["stars"]), "#fbbf24"),
        ("FOLLOWERS", fmt(d["followers"]), "#f472b6"),
        ("YEARS ON GH", years, "#a78bfa"),
        ("LAST PUSH", last, "#34d399"),
    ]
    body = []
    for i, (label, value, color) in enumerate(items):
        col, row = i % 3, i // 3
        x, y = 24 + col * 140, 56 + row * 76
        body.append(
            f'  <g class="row" style="animation-delay:{i * 0.08:.2f}s">'
            f'<rect x="{x}" y="{y}" width="128" height="64" rx="10" fill="#101a30" stroke="#24304f"/>'
            f'<rect x="{x}" y="{y + 12}" width="3" height="40" rx="1.5" fill="{color}"/>'
            f'<text x="{x + 16}" y="{y + 24}" class="mono" font-size="9.5" letter-spacing="1.2" fill="{color}">{label}</text>'
            f'<text x="{x + 16}" y="{y + 52}" class="sans" font-size="24" font-weight="800" fill="url(#acc)">{esc(value)}</text>'
            f"</g>"
        )
    stamp = now.strftime("%d %b %Y")
    body.append(f'  <text x="{24 + 3 * 140 - 12}" y="34" text-anchor="end" class="mono" font-size="10.5" fill="#475569">updated {stamp}</text>')
    return shell(452, 220, "gh.stats()", "\n".join(body))


def langs_svg(d):
    total = sum(d["langs"].values())
    ranked = sorted(d["langs"].items(), key=lambda kv: kv[1], reverse=True)
    top = ranked[:7]
    rest = sum(v for _, v in ranked[7:])
    if rest:
        top.append(("Other", rest))
    style = ".seg{transform-box:fill-box;transform-origin:0 50%;animation:grow .9s cubic-bezier(.2,.8,.2,1) both}@keyframes grow{from{transform:scaleX(0)}to{transform:scaleX(1)}}"
    body = []
    if not total:
        body.append('  <text x="24" y="120" class="sans" font-size="14" fill="#94a3b8">No language data yet</text>')
        return shell(452, 220, "gh.languages()", "\n".join(body), style)
    bar_x, bar_w, x = 24, 404, 24.0
    body.append(f'  <rect x="{bar_x}" y="54" width="{bar_w}" height="12" rx="6" fill="#101a30"/>')
    body.append('  <clipPath id="bar"><rect x="24" y="54" width="404" height="12" rx="6"/></clipPath>')
    body.append('  <g clip-path="url(#bar)">')
    for i, (name, v) in enumerate(top):
        w = bar_w * v / total
        body.append(f'    <rect class="seg" style="animation-delay:{i * 0.08:.2f}s" x="{x:.2f}" y="54" width="{w:.2f}" height="12" fill="{PALETTE[i % len(PALETTE)]}"/>')
        x += w
    body.append("  </g>")
    for i, (name, v) in enumerate(top):
        col, row = i % 2, i // 2
        lx, ly = 24 + col * 210, 98 + row * 30
        pct = 100 * v / total
        body.append(
            f'  <g class="row" style="animation-delay:{0.3 + i * 0.06:.2f}s">'
            f'<circle cx="{lx + 6}" cy="{ly - 4}" r="5" fill="{PALETTE[i % len(PALETTE)]}"/>'
            f'<text x="{lx + 18}" y="{ly}" class="sans" font-size="13.5" fill="#e2e8f0">{esc(name)}</text>'
            f'<text x="{lx + 192}" y="{ly}" text-anchor="end" class="mono" font-size="12" fill="#94a3b8">{pct:.1f}%</text>'
            f"</g>"
        )
    return shell(452, 220, "gh.languages()", "\n".join(body), style)


def main(data=None):
    d = data or collect()
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "stats.svg"), "w", encoding="utf-8") as f:
        f.write(stats_svg(d))
    with open(os.path.join(OUT, "languages.svg"), "w", encoding="utf-8") as f:
        f.write(langs_svg(d))


if __name__ == "__main__":
    main()
