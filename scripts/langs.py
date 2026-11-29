"""Top-languages card across public, non-fork repos (HTML/CSS left out).

usage: GITHUB_TOKEN=... python3 scripts/langs.py <github-user> <out-dir>
Writes <out-dir>/languages.svg (light) and languages-dark.svg.
"""
import json, os, sys, urllib.request
from xml.sax.saxutils import escape

SKIP = {"HTML", "CSS", "SCSS"}
TOP = 6
THEMES = {
    "languages.svg": dict(title="#0b7a6f", text="#24292f", muted="#57606a", track="#eaeef2"),
    "languages-dark.svg": dict(title="#2dd4bf", text="#c9d1d9", muted="#8b949e", track="#21262d"),
}


def fetch(user, token):
    q = """query($l:String!){user(login:$l){repositories(first:100, ownerAffiliations:OWNER, isFork:false, privacy:PUBLIC){
      nodes{languages(first:10, orderBy:{field:SIZE, direction:DESC}){edges{size node{name color}}}}}}}"""
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": q, "variables": {"l": user}}).encode(),
        {"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    data = json.load(urllib.request.urlopen(req, timeout=30))
    if "errors" in data:
        sys.exit(f"GraphQL error: {data['errors']}")
    sizes, colors = {}, {}
    for repo in data["data"]["user"]["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            name = e["node"]["name"]
            if name in SKIP:
                continue
            sizes[name] = sizes.get(name, 0) + e["size"]
            colors[name] = e["node"]["color"] or "#8b949e"
    total = sum(sizes.values())
    top = sorted(sizes.items(), key=lambda kv: -kv[1])[:TOP]
    return [(n, s / total * 100, colors[n]) for n, s in top]


def render(langs, t):
    W, H, X, BAR_Y, BAR_W = 420, 150, 20, 46, 380
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Most used languages">',
         '<style>.t{font:600 16px -apple-system,"Segoe UI",Helvetica,Arial,sans-serif}.l{font:400 13px -apple-system,"Segoe UI",Helvetica,Arial,sans-serif}</style>',
         f'<text x="{X}" y="28" class="t" fill="{t["title"]}">Most used languages</text>',
         f'<clipPath id="bar"><rect x="{X}" y="{BAR_Y}" width="{BAR_W}" height="8" rx="4"/></clipPath>',
         f'<rect x="{X}" y="{BAR_Y}" width="{BAR_W}" height="8" rx="4" fill="{t["track"]}"/>',
         '<g clip-path="url(#bar)">']
    x = X
    for name, pct, color in langs:
        w = BAR_W * pct / 100
        o.append(f'<rect x="{x:.1f}" y="{BAR_Y}" width="{w:.1f}" height="8" fill="{color}"/>')
        x += w
    o.append('</g>')
    for i, (name, pct, color) in enumerate(langs):
        cx, cy = X + (i % 2) * 190, 82 + (i // 2) * 24
        o.append(f'<circle cx="{cx + 5}" cy="{cy - 4}" r="5" fill="{color}"/>'
                 f'<text x="{cx + 16}" y="{cy}" class="l" fill="{t["text"]}">{escape(name)} '
                 f'<tspan fill="{t["muted"]}">{pct:.1f}%</tspan></text>')
    o.append('</svg>')
    return "\n".join(o)


if __name__ == "__main__":
    user, out = sys.argv[1], sys.argv[2]
    langs = fetch(user, os.environ["GITHUB_TOKEN"])
    assert langs and 0 < sum(p for _, p, _ in langs) <= 100.01, "no language data"
    os.makedirs(out, exist_ok=True)
    for name, t in THEMES.items():
        with open(os.path.join(out, name), "w") as f:
            f.write(render(langs, t))
    print(", ".join(f"{n} {p:.1f}%" for n, p, _ in langs))
