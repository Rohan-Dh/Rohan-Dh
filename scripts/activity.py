"""Contribution activity graph for the last 30 days (area chart).

usage: GITHUB_TOKEN=... python3 scripts/activity.py <github-user> <out-dir>
Writes <out-dir>/activity.svg (light) and activity-dark.svg.
"""
import json, os, sys, urllib.request

DAYS = 30
THEMES = {
    "activity.svg": dict(title="#c1121f", text="#57606a", grid="#d0d7de", line="#c1121f", fill="#f4c430", dot="#c1121f"),
    "activity-dark.svg": dict(title="#f4c430", text="#8b949e", grid="#30363d", line="#f4c430", fill="#e63946", dot="#f4c430"),
}


def fetch(user, token):
    q = "query($l:String!){user(login:$l){contributionsCollection{contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}"
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": q, "variables": {"l": user}}).encode(),
        {"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    data = json.load(urllib.request.urlopen(req, timeout=30))
    if "errors" in data:
        sys.exit(f"GraphQL error: {data['errors']}")
    weeks = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    days = [d for w in weeks for d in w["contributionDays"]]
    return [(d["date"], d["contributionCount"]) for d in days[-DAYS:]]


def render(days, t):
    W, H, L, R, T, B = 830, 260, 44, 20, 50, 40
    pw, ph = W - L - R, H - T - B
    top = max(4, max(c for _, c in days))
    top = -(-top // 4) * 4  # round up to a multiple of 4 for even gridlines
    x = lambda i: L + pw * i / (len(days) - 1)
    y = lambda c: T + ph - ph * c / top
    pts = [(x(i), y(c)) for i, (_, c) in enumerate(days)]
    line = "M" + " L".join(f"{a:.1f} {b:.1f}" for a, b in pts)
    area = line + f" L{pts[-1][0]:.1f} {T + ph} L{pts[0][0]:.1f} {T + ph} Z"
    font = "font-family=\"-apple-system,'Segoe UI',Helvetica,Arial,sans-serif\""
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Contributions in the last {DAYS} days">',
         f'<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{t["fill"]}" stop-opacity=".45"/><stop offset="1" stop-color="{t["fill"]}" stop-opacity="0"/></linearGradient></defs>',
         f'<text x="{L}" y="28" {font} font-size="16" font-weight="600" fill="{t["title"]}">Contributions · last {DAYS} days</text>']
    for k in range(5):
        v = top * k / 4
        o.append(f'<line x1="{L}" x2="{W - R}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="{t["grid"]}" stroke-dasharray="3 4"/>'
                 f'<text x="{L - 10}" y="{y(v) + 4:.1f}" text-anchor="end" {font} font-size="11" fill="{t["text"]}">{v:g}</text>')
    for i, (date, _) in enumerate(days):
        if i % 5 == 0 or i == len(days) - 1:
            o.append(f'<text x="{x(i):.1f}" y="{H - 14}" text-anchor="middle" {font} font-size="11" fill="{t["text"]}">{date[8:]}/{date[5:7]}</text>')
    o.append(f'<path d="{area}" fill="url(#g)" opacity="0"><animate attributeName="opacity" from="0" to="1" begin="1s" dur=".8s" fill="freeze"/></path>')
    # line draws itself once; base state stays visible for non-animating renderers
    o.append(f'<path d="{line}" fill="none" stroke="{t["line"]}" stroke-width="2.5" stroke-linejoin="round" pathLength="1" stroke-dasharray="1 1">'
             f'<animate attributeName="stroke-dashoffset" from="1" to="0" dur="1.4s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines="0.4 0 0.2 1"/></path>')
    for (a, b), (_, c) in zip(pts, days):
        if c:
            o.append(f'<circle cx="{a:.1f}" cy="{b:.1f}" r="3.5" fill="{t["dot"]}"><title>{c}</title></circle>')
    o.append('</svg>')
    return "\n".join(o)


if __name__ == "__main__":
    user, out = sys.argv[1], sys.argv[2]
    days = fetch(user, os.environ["GITHUB_TOKEN"])
    assert len(days) == DAYS, "calendar shorter than expected"
    os.makedirs(out, exist_ok=True)
    for name, t in THEMES.items():
        with open(os.path.join(out, name), "w") as f:
            f.write(render(days, t))
    print(f"{sum(c for _, c in days)} contributions over the last {DAYS} days")
