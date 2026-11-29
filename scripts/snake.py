"""Contribution-graph snake that grows one segment per square it eats.

usage: GITHUB_TOKEN=... python3 scripts/snake.py <github-user> <out-dir>
Writes <out-dir>/github-snake.svg (light) and github-snake-dark.svg.
"""
import json, os, sys, urllib.request
from collections import deque

LEVELS = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}
PALETTES = {
    "github-snake.svg": dict(bg="none", cells=["#ebedf0", "#fde9b0", "#f4c430", "#e07a1f", "#c1121f"], head="#1d3557", tail="#a8c5e6"),
    "github-snake-dark.svg": dict(bg="none", cells=["#161b22", "#4a1416", "#9d1c1f", "#e63946", "#f4c430"], head="#4cc9f0", tail="#1d3557"),
}
PITCH, CELL, STEP, PAUSE, START_LEN = 16, 12, 0.09, 1.5, 3
MAX_LEN = 60  # past this a 7-row board turns into a purple carpet
DIRS = ((1, 0), (0, 1), (-1, 0), (0, -1))


def fetch(user, token):
    q = "query($l:String!){user(login:$l){contributionsCollection{contributionCalendar{weeks{contributionDays{weekday contributionLevel}}}}}}"
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": q, "variables": {"l": user}}).encode(),
        {"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    data = json.load(urllib.request.urlopen(req, timeout=30))
    if "errors" in data:
        sys.exit(f"GraphQL error: {data['errors']}")
    weeks = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return {(x, d["weekday"]): LEVELS[d["contributionLevel"]] for x, w in enumerate(weeks) for d in w["contributionDays"]}


def bfs(start, goals, blocked, inside):
    prev, q = {start: None}, deque([start])
    while q:
        p = q.popleft()
        if p in goals and p != start:
            route = []
            while p != start:
                route.append(p)
                p = prev[p]
            return route[::-1]
        for dx, dy in DIRS:
            n = (p[0] + dx, p[1] + dy)
            if inside(n) and n not in prev and n not in blocked:
                prev[n] = p
                q.append(n)
    return None


def plan(cells):
    cols = max(x for x, _ in cells) + 1
    inside = lambda p: -1 <= p[0] <= cols and -1 <= p[1] <= 7  # one-cell ring around the grid to manoeuvre in
    food = {p for p, lv in cells.items() if lv}
    path, eats, length = [(-1, -1)], {}, START_LEN
    while food:
        body = set(path[-length:-1])  # head excluded; tail cell frees up as we move
        route = bfs(path[-1], food, body, inside) or bfs(path[-1], food, set(), inside)
        for p in route:
            path.append(p)
            if p in food:
                food.discard(p)
                eats[p] = len(path) - 1
                length = min(length + 1, MAX_LEN)
    assert all(abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1 for a, b in zip(path, path[1:])), "snake teleported"
    assert len(eats) == sum(1 for lv in cells.values() if lv), "uneaten food"
    return path, eats, cols


def render(cells, path, eats, cols, pal):
    ox = oy = 2 * PITCH
    W, H = (cols + 4) * PITCH, (7 + 4) * PITCH
    T = (len(path) - 1) * STEP
    D = T + PAUSE
    k = lambda s: round(min(s * STEP / D, 1), 5)
    cx = lambda p: ox + p[0] * PITCH + CELL / 2
    cy = lambda p: oy + p[1] * PITCH + CELL / 2
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{W}" height="{H}" viewBox="0 0 {W} {H}">']
    o.append('<path id="p" fill="none" d="M' + " L".join(f"{cx(p):g} {cy(p):g}" for p in path) + '"/>')
    empty = pal["cells"][0]
    for (x, y), lv in sorted(cells.items()):
        r = f'<rect x="{ox + x * PITCH}" y="{oy + y * PITCH}" width="{CELL}" height="{CELL}" rx="2" fill="{pal["cells"][lv]}"'
        if lv:
            r += (f'><animate attributeName="fill" dur="{D:.2f}s" repeatCount="indefinite" calcMode="discrete" '
                  f'values="{pal["cells"][lv]};{empty}" keyTimes="0;{k(eats[(x, y)])}"/></rect>')
        else:
            r += "/>"
        o.append(r)
    # segment i trails the head by i steps; it appears once the snake is long enough (start body or i-th meal)
    meals = sorted(eats.values())
    n_seg = min(START_LEN + len(meals), MAX_LEN)
    h0, h1 = [int(pal["head"][i:i + 2], 16) for i in (1, 3, 5)], [int(pal["tail"][i:i + 2], 16) for i in (1, 3, 5)]
    for i in reversed(range(n_seg)):  # draw tail first so the head is on top
        appear = i if i < START_LEN else max(i, meals[i - START_LEN])
        t = i / max(n_seg - 1, 1)
        color = "#" + "".join(f"{round(a + (b - a) * t):02x}" for a, b in zip(h0, h1))
        size = CELL if i == 0 else CELL - 2
        o.append(
            f'<rect x="{-size / 2}" y="{-size / 2}" width="{size}" height="{size}" rx="{3 if i else 4}" fill="{color}" opacity="0">'
            f'<animate attributeName="opacity" dur="{D:.2f}s" repeatCount="indefinite" calcMode="discrete" values="0;1;0" keyTimes="0;{k(appear)};{k(len(path) - 1)}"/>'
            f'<animateMotion dur="{D:.2f}s" begin="{i * STEP:.2f}s" repeatCount="indefinite" calcMode="linear" keyPoints="0;1;1" keyTimes="0;{T / D:.5f};1">'
            f'<mpath xlink:href="#p"/></animateMotion></rect>'
        )
    o.append("</svg>")
    return "\n".join(o)


if __name__ == "__main__":
    user, out = sys.argv[1], sys.argv[2]
    cells = fetch(user, os.environ["GITHUB_TOKEN"])
    path, eats, cols = plan(cells)
    os.makedirs(out, exist_ok=True)
    for name, pal in PALETTES.items():
        with open(os.path.join(out, name), "w") as f:
            f.write(render(cells, path, eats, cols, pal))
    print(f"{len(eats)} squares eaten in {len(path) - 1} moves; final length {min(START_LEN + len(eats), MAX_LEN)}")
