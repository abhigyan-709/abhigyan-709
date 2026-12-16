#!/usr/bin/env python3
"""Draws the contribution city: one tower per day, and a snake that clears them while they redeploy behind it.

Usage: GITHUB_TOKEN=... python3 assets/build_city.py [login]
       python3 assets/build_city.py --from calendar.json
Writes assets/city-dark.svg and assets/city-light.svg. Standard library only.
"""
import json, os, re, sys, urllib.request
from datetime import date
from pathlib import Path

HERE = Path(__file__).parent
LOGIN = "abhigyan-709"
NAME, ROLE = "Abhigyan Kumar", "DevOps and Cloud Engineer"

A, B = 12.0, 6.6          # half-width and half-height of one ground tile
STEP = 0.085              # seconds the snake spends on a tile
BODY = 20                 # snake length in tiles
REBUILD = 118             # tiles after the head passes before a tower comes back
TALLEST = 84
QUERY = """query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{
totalContributions weeks{contributionDays{date weekday contributionCount}}}}}}"""

THEMES = {
    "dark": dict(
        bg="#0D1117", tile="#161d26", lane="#121820", line="#222b36", name="#f0f6fc", side="#56616f", soft="#8b98a7",
        ramp=[("#1d2631", "#151c25", "#10161d"), ("#12633a", "#0c4528", "#08301c"), ("#1c8a4b", "#126235", "#0b4425"),
              ("#2fb866", "#1c8246", "#125a30"), ("#6df09a", "#2fae62", "#1b7a43")],
        window="#d8ffe4", snake=("#ffb224", "#d47a0c", "#9a5206"), head=("#ffe08a", "#f59e0b", "#b86a08"), eye="#1a1205"),
    "light": dict(
        bg="#ffffff", tile="#eef1f4", lane="#f6f8fa", line="#d9dfe5", name="#1f2328", side="#a9b4bf", soft="#59636e",
        ramp=[("#e3e8ed", "#d3dae1", "#c4cdd6"), ("#a9e8bd", "#82cf9b", "#63b57f"), ("#5fcb84", "#41a866", "#2c8a4e"),
              ("#2fa159", "#1f8044", "#146233"), ("#14713a", "#0c5529", "#073d1c")],
        window="#d8ffe4", snake=("#ff9d0a", "#d97706", "#a85504"), head=("#ffc247", "#ea8a08", "#b86106"), eye="#1a1205"),
}


def load():
    if len(sys.argv) > 2 and sys.argv[1] == "--from":
        data = json.loads(Path(sys.argv[2]).read_text())
    else:
        login = sys.argv[1] if len(sys.argv) > 1 else LOGIN
        req = urllib.request.Request(
            "https://api.github.com/graphql", json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
            {"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"], "User-Agent": "contribution-city"})
        data = json.load(urllib.request.urlopen(req, timeout=30))
    if data.get("errors"):
        sys.exit(f"GitHub API error: {data['errors']}")
    return data["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def n(v):
    return f"{v:.1f}".rstrip("0").rstrip(".").replace("-0", "0") if abs(v) < .05 else f"{v:.1f}".rstrip("0").rstrip(".")


def at(u, v):
    """Ground position to screen. u runs along the weeks (up and right), v across the days (down and right)."""
    return (u + v) * A, (v - u) * B


def prism(a, b, h, c, extra=""):
    top, left, right = c
    return (f'<path fill="{left}" d="M{n(-a)} 0L0 {n(b)}V{n(b - h)}L{n(-a)} {n(-h)}z"/>'
            f'<path fill="{right}" d="M{n(a)} 0L0 {n(b)}V{n(b - h)}L{n(a)} {n(-h)}z"/>'
            f'<path fill="{top}" d="M0 {n(-b - h)}L{n(a)} {n(-h)}L0 {n(b - h)}L{n(-a)} {n(-h)}z"/>{extra}')


def lettering(font, text, size, spacing=0):
    """Path of a line of text, with its width, in ground units."""
    x, parts = 0, []
    for i, ch in enumerate(text):
        adv, d = font["glyphs"][ch]
        if d:
            parts.append(f'<path d="{d}" transform="translate({x} 0)"/>')
        x += adv + spacing + font["kern"].get(text[i:i + 2], 0)
    return "".join(parts), x * size / 1000


def on_ground(u, v, size, body, attrs):
    """Lay glyphs (1000 units per em) flat on the ground, baseline along the weeks axis."""
    x, y = at(u, v)
    k = size / 1000
    return f'<g transform="matrix({A * k:.5f} {-B * k:.5f} {A * k:.5f} {B * k:.5f} {n(x)} {n(y)})" {attrs}>{body}</g>'


def scene(cal, t, fonts):
    weeks = cal["weeks"]
    W = len(weeks)
    days = {(u, d["weekday"]): d for u, w in enumerate(weeks) for d in w["contributionDays"]}
    peak = max(d["contributionCount"] for d in days.values()) or 1
    active = sorted(d["contributionCount"] for d in days.values() if d["contributionCount"])
    # Colour by how busy the day was against the rest of the year: lower half, upper half, top 20%, top 6%.
    steps = [active[int(len(active) * q)] for q in (.5, .8, .94)] if active else []

    # Snake route: one weekday street at a time from the front, so nothing taller stands before it,
    # then round the far end and back along the front lane.
    route = [(u, v) for v in range(6, -1, -1) for u in (range(W) if v % 2 == 0 else range(W - 1, -1, -1))]
    route += [(W, v) for v in range(0, 8)] + [(u, 7) for u in range(W - 1, -2, -1)] + [(-1, 6)]
    total = len(route)
    loop = total * STEP
    when = {cell: i for i, cell in enumerate(route)}
    pct = lambda tiles: f"{tiles / total * 100:.3f}%"

    css = (
        f".t,.s,.e{{animation:{loop:.3f}s linear infinite}}"
        f".t{{animation-name:t}}.s{{animation-name:s;opacity:0}}.e{{animation-name:e;opacity:0}}"
        f"@keyframes t{{0%{{transform:scaleY(1)}}{pct(1)}{{transform:scaleY(0)}}{pct(REBUILD)}{{transform:scaleY(0);animation-timing-function:cubic-bezier(.2,.9,.3,1.25)}}{pct(REBUILD + 9)},100%{{transform:scaleY(1)}}}}"
        f"@keyframes s{{0%{{opacity:1;transform:translateY(0) scale(1.12)}}{pct(2)}{{transform:scale(1)}}{pct(BODY * .55)}{{opacity:1;transform:scale(.94)}}{pct(BODY)}{{opacity:1;transform:scale(.42)}}{pct(BODY + .01)},100%{{opacity:0;transform:scale(.42)}}}}"
        f"@keyframes e{{0%,{pct(.985)}{{opacity:1}}{pct(.99)},100%{{opacity:0}}}}"
        "@media(prefers-reduced-motion:reduce){.t,.s,.e{animation:none}.r{opacity:1}}")

    out = []
    # Ground: the plot, the lane round it, week lines.
    quad = lambda u0, v0, u1, v1: "M" + "L".join(f"{n(x)} {n(y)}" for x, y in (at(u0, v0), at(u1, v0), at(u1, v1), at(u0, v1))) + "z"
    out.append(f'<path fill="{t["lane"]}" stroke="{t["line"]}" d="{quad(-1.6, -.6, W + .6, 7.6)}"/>')

    # The name, standing on the ground behind the city.
    body, width = lettering(fonts["display"], NAME, NAME_SIZE, NAME_SPACING)
    u0, v0 = -1.4, -3.4
    out.append(f'<defs><g id="n">{body}</g></defs>')
    for lift in [x / 2 for x in range(25)]:
        fill = t["name"] if lift == 12 else t["side"]
        x, y = at(u0, v0)
        k = NAME_SIZE / 1000
        out.append(f'<use href="#n" fill="{fill}" transform="matrix({A * k:.5f} {-B * k:.5f} {A * k:.5f} {B * k:.5f} {n(x)} {n(y - lift)})"/>')

    # Towers and snake, far to near so nearer ones overlap.
    cells = sorted(set(route) | set(days), key=lambda c: (c[1] - c[0], c[0]))
    for u, v in cells:
        x, y = at(u, v)
        i = when[(u, v)]
        delay = f"{(i - total) * STEP:.3f}s"
        g = ""
        day = days.get((u, v))
        if 0 <= v < 7 and 0 <= u < W:
            g += f'<path fill="{t["tile"]}" d="M0 {n(-B * .86)}L{n(A * .86)} 0L0 {n(B * .86)}L{n(-A * .86)} 0z"/>'
        if day and day["contributionCount"]:
            c = day["contributionCount"]
            h = 4 + TALLEST * (c / peak) ** .82
            lights = ""
            if h > 34:  # a few lit windows on the busiest days
                for k in range(int((h - 12) // 11)):
                    for s, col in ((-1, .33), (-1, .66), (1, .33), (1, .66)):
                        if (u * 7 + v * 3 + k * 5 + int(col * 9) + s) % 3 == 0:
                            wx = s * A * .8 * col
                            wy = B * .8 * (1 - col) - h + 9 + k * 11
                            sl = -s * 1.3
                            lights += f'M{n(wx - 1.2)} {n(wy - sl / 2)}l2.4 {n(sl)}v3.4l-2.4 {n(-sl)}z'
                lights = f'<path fill="{t["window"]}" opacity=".75" d="{lights}"/>' if lights else ""
            g += f'<g class="t" style="animation-delay:{delay}">{prism(A * .8, B * .8, h, t["ramp"][1 + sum(c > s for s in steps)], lights)}</g>'
        # facing: direction of the next tile, for the eyes
        nu, nv = route[(i + 1) % total]
        du, dv = nu - u, nv - v
        H = 13
        eyes = ""
        for side in (-1, 1):
            eu, ev = du * .24 + dv * side * .24, dv * .24 + du * side * .24
            ex, ey = at(eu, ev)
            eyes += f'<ellipse cx="{n(ex)}" cy="{n(ey - H)}" rx="2.3" ry="1.7"/>'
        rest = " r" if v == 7 and 14 <= u < 14 + BODY else ""
        g += (f'<g class="s{rest}" style="animation-delay:{delay}"><g>{prism(A * .9, B * .9, H, t["snake"])}</g></g>'
              f'<g class="e{" r" if v == 7 and u == 14 else ""}" style="animation-delay:{delay}">{prism(A * 1.06, B * 1.06, H + 1, t["head"])}<g fill="{t["eye"]}">{eyes}</g></g>')
        out.append(f'<g transform="translate({n(x)} {n(y)})">{g}</g>')

    # Month names along the front lane, then role and total.
    last = None
    for u, w in enumerate(weeks):
        m = date.fromisoformat(w["contributionDays"][0]["date"])
        if m.month != last and u < W - 2 and (last is not None or m.day <= 7):
            b_, _ = lettering(fonts["text"], m.strftime("%b"), 1.25, 10)
            out.append(on_ground(u - .4, 9.2, 1.25, b_, f'fill="{t["soft"]}"'))
        last = m.month
    end = W - .4
    b_, w_ = lettering(fonts["text"], ROLE, 2.5, -8)
    out.append(on_ground(end - w_, 12.9, 2.5, b_, f'fill="{t["name"]}"'))
    line = f'{cal["totalContributions"]:,} contributions this past year'
    b_, w_ = lettering(fonts["text"], line, 1.75, 0)
    out.append(on_ground(end - w_, 15.4, 1.75, b_, f'fill="{t["soft"]}"'))

    # Frame: whatever sticks out furthest on each side, plus a margin.
    rise = max(-min(map(float, re.findall(r"-?[\d.]+", fonts["display"]["glyphs"][ch][1])[1::2])) for ch in "Ab") * NAME_SIZE / 1000
    x0, x1 = at(u0, v0 - rise)[0] - 22, at(end, 15.9)[0] + 22
    tops = [at(u, v)[1] - B - 4 - TALLEST * (d["contributionCount"] / peak) ** .82 for (u, v), d in days.items()]
    y0 = min(min(tops), at(u0 + width, v0 - rise)[1] - 12) - 22
    y1 = at(-1.6, 7.6)[1] + 22
    title = f"{NAME}, {ROLE}"
    desc = f'{cal["totalContributions"]:,} contributions drawn as a city, one tower per day. A snake drives through it and the towers rebuild behind it.'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{n(x0)} {n(y0)} {n(x1 - x0)} {n(y1 - y0)}" role="img" aria-labelledby="a b">'
            f'<title id="a">{title}</title><desc id="b">{desc}</desc><style>{css}</style>'
            f'<rect x="{n(x0)}" y="{n(y0)}" width="{n(x1 - x0)}" height="{n(y1 - y0)}" rx="16" fill="{t["bg"]}"/>{"".join(out)}</svg>\n')


NAME_SIZE, NAME_SPACING = 5.6, 0

if __name__ == "__main__":
    fonts = json.loads((HERE / "lettering.json").read_text())
    text_w = lettering(fonts["display"], NAME, 1, NAME_SPACING)[1]
    cal = load()
    NAME_SIZE = min(7.2, 46 / text_w)
    for name, theme in THEMES.items():
        (HERE / f"city-{name}.svg").write_text(scene(cal, theme, fonts), encoding="utf-8")
        print(f"city-{name}.svg written")
