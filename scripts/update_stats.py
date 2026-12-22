"""Draws LeetCode and GitHub stat cards as SVG files. Standard library only.

A card is rewritten only when its data was fetched successfully, so an outage
leaves the last good version in place. `--placeholder` draws the empty cards.
"""
import datetime as dt
import html
import json
import os
import sys
import urllib.request
from pathlib import Path

USER = "Rohiths007"
OUT = Path(__file__).resolve().parent.parent / "assets" / "stats"
BG, BG2, CY, BL, W, MU, LN = "#0D1117", "#161B22", "#00D9FF", "#2979FF", "#FFFFFF", "#AAB4C3", "#263041"
FONT = "font-family:'Segoe UI',Helvetica,Arial,sans-serif"


def text(x, y, value, size=13, fill=W, weight=400, anchor="start"):
    return (f'<text x="{x}" y="{y}" fill="{fill}" text-anchor="{anchor}" '
            f'style="{FONT};font-size:{size}px;font-weight:{weight}">{html.escape(str(value))}</text>')


def card(name, height, title, body, note):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="900" height="{height}" viewBox="0 0 900 {height}" '
           f'role="img" aria-label="{html.escape(title)}">'
           f'<rect x=".5" y=".5" width="899" height="{height - 1}" rx="16" fill="{BG}" stroke="{LN}"/>'
           f'{text(28, 36, title, 14, CY, 700)}{text(872, 36, note, 11, MU, 400, "end")}{body}</svg>\n')
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.svg").write_text(svg, encoding="utf-8")


def tiles(y, items):
    width = (844 - 12 * (len(items) - 1)) / len(items)
    out = ""
    for i, (label, value, colour) in enumerate(items):
        x = 28 + i * (width + 12)
        out += (f'<rect x="{x:.1f}" y="{y}" width="{width:.1f}" height="86" rx="12" fill="{BG2}"/>'
                f'{text(f"{x + width / 2:.1f}", y + 44, value, 28, colour, 800, "middle")}'
                f'{text(f"{x + width / 2:.1f}", y + 68, label, 12, MU, 400, "middle")}')
    return out


def post(url, query, variables, headers=None):
    request = urllib.request.Request(
        url,
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Content-Type": "application/json", "User-Agent": f"{USER}-profile-readme",
                 "Referer": "https://leetcode.com", **(headers or {})},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.load(response)
    if payload.get("errors"):
        raise RuntimeError(payload["errors"])
    return payload["data"]


def today():
    return dt.datetime.now(dt.timezone.utc).date()


# ---------- LeetCode ----------
LEVELS = [("Easy", "#22C7A9"), ("Medium", "#FFB020"), ("Hard", "#FF5C6C")]


def draw_leetcode(data, note):
    solved = data.get("solved", {})
    total = data.get("questions", {})
    body = tiles(54, [("Total solved", solved.get("All", "--"), CY)]
                 + [(f"{level} solved", solved.get(level, "--"), colour) for level, colour in LEVELS]
                 + [("Acceptance rate", data.get("acceptance", "--"), W),
                    ("Contest rating", data.get("rating", "--"), W)])
    for i, (level, colour) in enumerate(LEVELS):
        y = 170 + i * 26
        count, out_of = solved.get(level), total.get(level)
        body += text(28, y, level, 12, MU)
        body += f'<rect x="100" y="{y - 9}" width="660" height="9" rx="4.5" fill="{BG2}"/>'
        if count and out_of:
            body += f'<rect x="100" y="{y - 9}" width="{max(6, 660 * count / out_of):.1f}" height="9" rx="4.5" fill="{colour}"/>'
        body += text(872, y, f"{count} / {out_of}" if out_of else "-- / --", 12, W, 600, "end")
    card("leetcode", 244, "LEETCODE DASHBOARD", body, note)


def fetch_leetcode():
    query = """query($u: String!) {
      allQuestionsCount { difficulty count }
      matchedUser(username: $u) {
        submitStatsGlobal { acSubmissionNum { difficulty count submissions }
                            totalSubmissionNum { difficulty submissions } } }
      userContestRanking(username: $u) { rating attendedContestsCount } }"""
    data = post("https://leetcode.com/graphql", query, {"u": USER})
    stats = data["matchedUser"]["submitStatsGlobal"]
    accepted = {row["difficulty"]: row for row in stats["acSubmissionNum"]}
    attempts = {row["difficulty"]: row["submissions"] for row in stats["totalSubmissionNum"]}
    ranking = data.get("userContestRanking")
    return {
        "solved": {key: row["count"] for key, row in accepted.items()},
        "questions": {row["difficulty"]: row["count"] for row in data["allQuestionsCount"]},
        "acceptance": f'{100 * accepted["All"]["submissions"] / attempts["All"]:.1f}%' if attempts.get("All") else "--",
        "rating": round(ranking["rating"]) if ranking and ranking["attendedContestsCount"] else "Unrated",
    }


# ---------- GitHub ----------
def github(query, **variables):
    return post("https://api.github.com/graphql", query, variables,
                {"Authorization": f"bearer {os.environ['GITHUB_TOKEN']}"})["user"]


def streaks(days):
    """days: {date: count}. Today not yet having a commit does not break the streak."""
    longest = run = 0
    for day in sorted(days):
        run = run + 1 if days[day] else 0
        longest = max(longest, run)
    day, current = today(), 0
    if not days.get(day):
        day -= dt.timedelta(days=1)
    while days.get(day):
        current, day = current + 1, day - dt.timedelta(days=1)
    return current, longest


def fetch_github():
    base = github("""query($u: String!) { user(login: $u) {
        followers { totalCount }
        contributionsCollection { contributionYears }
        repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
          totalCount nodes { stargazerCount
            languages(first: 10, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name } } } } } } }""",
                  u=USER)
    days, total = {}, 0
    for year in base["contributionsCollection"]["contributionYears"]:
        calendar = github("""query($u: String!, $from: DateTime!, $to: DateTime!) { user(login: $u) {
            contributionsCollection(from: $from, to: $to) { contributionCalendar {
              totalContributions weeks { contributionDays { date contributionCount } } } } } }""",
                          u=USER, **{"from": f"{year}-01-01T00:00:00Z", "to": f"{year}-12-31T23:59:59Z"}
                          )["contributionsCollection"]["contributionCalendar"]
        total += calendar["totalContributions"]
        for week in calendar["weeks"]:
            for d in week["contributionDays"]:
                date = dt.date.fromisoformat(d["date"])
                if date <= today():
                    days[date] = d["contributionCount"]
    repos = base["repositories"]
    languages = {}
    for repo in repos["nodes"]:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            if name != "Jupyter Notebook":  # notebook output cells swamp the byte counts
                languages[name] = languages.get(name, 0) + edge["size"]
    current, longest = streaks(days)
    return {"repos": repos["totalCount"], "stars": sum(r["stargazerCount"] for r in repos["nodes"]),
            "followers": base["followers"]["totalCount"], "total": total, "current": current,
            "longest": longest, "languages": languages, "days": days}


def draw_github(data, note):
    days = data.get("days", {})
    body = tiles(54, [("Public repositories", data.get("repos", "--"), CY), ("Stars earned", data.get("stars", "--"), W),
                      ("Followers", data.get("followers", "--"), W), ("Total contributions", data.get("total", "--"), CY)])
    body += tiles(152, [("Current streak (days)", data.get("current", "--"), CY),
                        ("Longest streak (days)", data.get("longest", "--"), BL)])
    card("github", 258, "GITHUB STATISTICS AND STREAKS", body, note)

    languages = sorted(data.get("languages", {}).items(), key=lambda kv: -kv[1])[:6]
    whole = sum(data.get("languages", {}).values())
    colours = [CY, BL, "#7C9CFF", "#22C7A9", "#FFB020", "#AAB4C3"]
    body = f'<rect x="28" y="56" width="844" height="12" rx="6" fill="{BG2}"/>'
    x = 28.0
    for i, (name, size) in enumerate(languages):
        width = 844 * size / whole
        body += f'<rect x="{x:.1f}" y="56" width="{width:.1f}" height="12" fill="{colours[i]}"/>'
        x += width
        col, row = i % 3, i // 3
        body += (f'<circle cx="{34 + col * 282}" cy="{94 + row * 28}" r="5" fill="{colours[i]}"/>'
                 + text(46 + col * 282, 99 + row * 28, f"{name}  {100 * size / whole:.1f}%"))
    if not languages:
        body += text(450, 108, "Waiting for the first sync", 13, MU, 400, "middle")
    card("languages", 150, "MOST USED LANGUAGES", body, "public, non-fork repos; notebooks excluded")

    # Contribution calendar (53 weeks) and last 30 days.
    end = today()
    start = end - dt.timedelta(days=364)
    start -= dt.timedelta(days=(start.weekday() + 1) % 7)  # back to Sunday
    body = ""
    for n in range((end - start).days + 1):
        day = start + dt.timedelta(days=n)
        count = days.get(day, 0)
        fill, opacity = (BG2, 1) if not count else (CY, min(1, 0.3 + 0.18 * count))
        body += f'<rect x="{32 + (n // 7) * 15.8:.1f}" y="{56 + (n % 7) * 15}" width="12" height="12" rx="3" fill="{fill}" fill-opacity="{opacity}"/>'
    body += text(28, 188, "Activity, last 30 days", 12, MU)
    recent = [days.get(end - dt.timedelta(days=29 - i), 0) for i in range(30)]
    peak = max(recent) or 1
    points = " ".join(f"{32 + i * 28.9:.1f},{268 - 62 * v / peak:.1f}" for i, v in enumerate(recent))
    if days:
        body += f'<polygon points="32,268 {points} {32 + 29 * 28.9:.1f},268" fill="{BL}" fill-opacity=".18"/>'
        body += f'<polyline points="{points}" fill="none" stroke="{CY}" stroke-width="2"/>'
        body += text(872, 188, f"peak {max(recent)} / day", 12, MU, 400, "end")
    else:
        body += text(450, 240, "Waiting for the first sync", 13, MU, 400, "middle")
    card("activity", 290, "CONTRIBUTION ACTIVITY", body, note)


def main():
    if "--placeholder" in sys.argv:
        draw_leetcode({}, "waiting for the first sync")
        draw_github({}, "waiting for the first sync")
        return 0
    note = f"updated {today():%d %b %Y}"
    failed = 0
    for label, fetch, draw in [("LeetCode", fetch_leetcode, draw_leetcode), ("GitHub", fetch_github, draw_github)]:
        try:
            draw(fetch(), note)
            print(f"{label}: updated")
        except Exception as error:  # keep the previous card
            failed += 1
            print(f"::warning::{label} not updated: {error!r}")
    return 1 if failed == 2 else 0


if __name__ == "__main__":
    sys.exit(main())
