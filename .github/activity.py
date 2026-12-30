"""Draws activity.svg from the public contribution calendar."""

import datetime as dt
import json
import os
import pathlib
import sys
import urllib.request

LOGIN = "azukiyo-dev"
QUERY = """query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{
totalContributions weeks{contributionDays{date contributionCount weekday}}}}}}"""

W, H = 840, 300
CELL, GAP, DEPTH = 13, 2, 8
LEFT, BASE, TALLEST = 104, 244, 116
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"
SHADOW = (44, 26, 104)
RAMP = [(74, 56, 150), (127, 95, 245), (176, 154, 255), (241, 237, 255)]


def fetch():
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": QUERY, "variables": {"login": LOGIN}}).encode(),
        {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "User-Agent": LOGIN},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def color(level, shade):
    spot = level * (len(RAMP) - 1)
    i = min(int(spot), len(RAMP) - 2)
    mix = (a + (b - a) * (spot - i) for a, b in zip(RAMP[i], RAMP[i + 1]))
    return "#" + "".join(f"{round(c * shade + s * (1 - shade)):02x}" for c, s in zip(mix, SHADOW))


def corner(week, day):
    return LEFT + week * CELL - day * DEPTH, BASE - 7 * DEPTH + day * DEPTH


def bar(week, day, height, level):
    x, y = corner(week, day)
    w, d = CELL - GAP, DEPTH - 1
    fx, fy = x - d, y + d
    delay = 0.3 + week * 0.025
    return (
        f'<g class="b" style="transform-origin:0 {fy}px;animation-delay:{delay:.2f}s">'
        f'<path fill="{color(level, 0.7)}" d="M{fx} {fy}h{w}v-{height}h-{w}z"/>'
        f'<path fill="{color(level, 0.38)}" d="M{fx + w} {fy}l{d} -{d}v-{height}l-{d} {d}z"/>'
        f'<path fill="{color(level, 1)}" d="M{fx} {fy - height}h{w}l{d} -{d}h-{w}z"/></g>'
    )


def draw(calendar):
    weeks = calendar["weeks"]
    days = [(w, d) for w, week in enumerate(weeks) for d in week["contributionDays"]]
    top_week, top = max(days, key=lambda item: item[1]["contributionCount"])
    most = max(top["contributionCount"], 1)

    floor, bars = "", []
    for w, d in days:
        x, y = corner(w, d["weekday"])
        floor += f"M{x} {y}h{CELL - GAP}l-{DEPTH - 1} {DEPTH - 1}h-{CELL - GAP}z"
        if d["contributionCount"]:
            # square root, so that one huge day does not flatten the others
            level = (d["contributionCount"] / most) ** 0.5
            height = max(3, round(level * TALLEST))
            bars.append((d["weekday"], w, bar(w, d["weekday"], height, level)))

    months, last = "", -4
    for w, week in enumerate(weeks):
        first = dt.date.fromisoformat(week["contributionDays"][0]["date"])
        if first.day <= 7 and w - last >= 4 and w < len(weeks) - 1:
            x = corner(w, 7)[0]
            months += f'<text x="{x}" y="{BASE + 24}" class="s">{first:%b}</text>'
            last = w

    x, y = corner(top_week, top["weekday"])
    peak = y - TALLEST
    day = dt.date.fromisoformat(top["date"])
    note = f"{top['contributionCount']} on {day:%b} {day.day}"
    side, anchor = (-1, "end") if top_week > len(weeks) / 2 else (1, "start")
    label = (
        f'<g class="n"><path d="M{x + 3} {peak - 4}v-10h{side * 14}" fill="none" stroke="#8f86ad"/>'
        f'<text x="{x + 3 + side * 20}" y="{peak - 9}" text-anchor="{anchor}" class="s">{note}</text></g>'
    )

    total = f"{calendar['totalContributions']:,}"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{total} contributions in the last year, most active day: {note}">
<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0d0b16"/><stop offset="1" stop-color="#171029"/></linearGradient></defs>
<style>text{{font-family:{MONO};font-size:20px;fill:#e6e1f7}}.s{{font-size:15px;fill:#a79fc4}}.k{{fill:#a48bff}}
@keyframes grow{{from{{transform:scaleY(0)}}}}@keyframes in{{from{{opacity:0}}}}
.b{{animation:grow .7s cubic-bezier(.2,.9,.3,1.15) both}}.n{{animation:in .5s 2s both}}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>
<rect x=".75" y=".75" width="{W - 1.5}" height="{H - 1.5}" rx="14" fill="url(#bg)" stroke="#2f2450" stroke-width="1.5"/>
<text x="48" y="56" class="k">activity</text><text x="48" y="84">{total}</text><text x="48" y="106" class="s">contributions in the last year</text>
<path fill="#221a3d" d="{floor}"/>
{"".join(svg for _, _, svg in sorted(bars, key=lambda b: (b[0], b[1])))}
{months}{label}
</svg>
"""


if __name__ == "__main__":
    data = json.load(open(sys.argv[1])) if len(sys.argv) > 1 else fetch()
    calendar = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    out = pathlib.Path(__file__).parent.parent / "activity.svg"
    out.write_text(draw(calendar), encoding="utf-8", newline="\n")
