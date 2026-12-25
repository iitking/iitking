import os
from collections import defaultdict
from datetime import datetime, timedelta, timezone
import requests

HANDLE = "imnivesh"
IST = timezone(timedelta(hours=5, minutes=30))


def fetch_submissions(handle: str) -> list[dict]:
    url = "https://codeforces.com/api/user.status"
    r = requests.get(url, params={"handle": handle}, timeout=30)
    r.raise_for_status()
    data = r.json()
    if data.get("status") != "OK":
        raise RuntimeError(f"Codeforces API error: {data}")
    return data["result"]


def problem_key(sub: dict) -> tuple:
    p = sub.get("problem", {})
    return (p.get("contestId"), p.get("index"), p.get("name"))


def max_streak(dates: set) -> int:
    if not dates:
        return 0
    sorted_dates = sorted(dates)
    best = 1
    cur = 1
    for i in range(1, len(sorted_dates)):
        if (sorted_dates[i] - sorted_dates[i - 1]).days == 1:
            cur += 1
            best = max(best, cur)
        else:
            cur = 1
    return best


def cell_color(count: int) -> str:
    # Matches ghchart.rshah.org/6366f1 indigo palette
    if count <= 0:
        return "#eeeeee"
    if count == 1:
        return "#c7d2fe"
    if count <= 3:
        return "#818cf8"
    if count <= 5:
        return "#6366f1"
    return "#4338ca"


def generate_svg(handle: str, subs: list[dict], out_path: str) -> None:
    now = datetime.now(IST)
    today = now.date()
    year_ago = today - timedelta(days=365)
    month_ago = today - timedelta(days=30)

    daily_activity = defaultdict(int)
    active_dates_all = set()
    active_dates_year = set()
    active_dates_month = set()

    solved_all = set()
    solved_year = set()
    solved_month = set()

    for s in subs:
        dt = datetime.fromtimestamp(s["creationTimeSeconds"], tz=IST).date()
        daily_activity[dt] += 1
        active_dates_all.add(dt)
        if dt >= year_ago:
            active_dates_year.add(dt)
        if dt >= month_ago:
            active_dates_month.add(dt)

        if s.get("verdict") == "OK":
            pk = problem_key(s)
            solved_all.add(pk)
            if dt >= year_ago:
                solved_year.add(pk)
            if dt >= month_ago:
                solved_month.add(pk)

    cnt_all = len(solved_all)
    cnt_year = len(solved_year)
    cnt_month = len(solved_month)

    stk_all = max_streak(active_dates_all)
    stk_year = max_streak(active_dates_year)
    stk_month = max_streak(active_dates_month)

    # 53-week grid ending on current week (Sun=0 .. Sat=6)
    days_since_sunday = (today.weekday() + 1) % 7
    current_sunday = today - timedelta(days=days_since_sunday)
    start_sunday = current_sunday - timedelta(weeks=52)

    cols = 53
    cell = 15
    gap = 2
    step = cell + gap

    left_pad = 36
    top_pad = 22
    grid_w = cols * step - gap
    width = left_pad + grid_w + 5
    height = 265

    svg_parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '  <style>',
        '    .label { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; font-size: 12px; fill: #767676; }',
        '    .stat-val { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; font-size: 23px; font-weight: 500; fill: #24292f; }',
        '    .stat-sub { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; font-size: 12.5px; fill: #767676; }',
        '    @media (prefers-color-scheme: dark) {',
        '      .stat-val { fill: #e6edf3; }',
        '      .label, .stat-sub { fill: #8b949e; }',
        '    }',
        '  </style>',
    ]

    # Day labels (Mon=1, Wed=3, Fri=5)
    for row, name in [(1, "Mon"), (3, "Wed"), (5, "Fri")]:
        y = top_pad + row * step + 10
        svg_parts.append(f'  <text x="{left_pad - 8}" y="{y}" text-anchor="end" class="label">{name}</text>')

    # Month labels & heatmap cells (prevent overlapping labels)
    last_label_x = -100
    last_month_labeled = None
    for col in range(cols):
        col_sunday = start_sunday + timedelta(weeks=col)
        x = left_pad + col * step

        month_to_show = None
        for row in range(7):
            d = col_sunday + timedelta(days=row)
            if d.day == 1:
                m_key = (d.year, d.month)
                if m_key != last_month_labeled:
                    month_to_show = d.strftime("%b")
                    last_month_labeled = m_key
                    break
        if month_to_show and (x - last_label_x) >= 32 and col < cols - 1:
            svg_parts.append(f'  <text x="{x}" y="{top_pad - 7}" class="label">{month_to_show}</text>')
            last_label_x = x

        for row in range(7):
            d = col_sunday + timedelta(days=row)
            y = top_pad + row * step
            if d > today:
                continue
            count = daily_activity.get(d, 0)
            color = cell_color(count)
            svg_parts.append(
                f'  <rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2" fill="{color}">'
                f'<title>{d.isoformat()}: {count} submissions</title></rect>'
            )

    # 2x3 Stats Grid (same compact size below larger heatmap)
    stats_y1 = top_pad + 7 * step + 38
    stats_y2 = stats_y1 + 60
    col_x = [left_pad, left_pad + 305, left_pad + 610]

    row1 = [
        (f"{cnt_all} problems", "solved for all time"),
        (f"{cnt_year} problems", "solved for the last year"),
        (f"{cnt_month} problems", "solved for the last month"),
    ]
    row2 = [
        (f"{stk_all} days", "in a row max."),
        (f"{stk_year} days", "in a row for the last year"),
        (f"{stk_month} days", "in a row for the last month"),
    ]

    for idx, (val, sub) in enumerate(row1):
        svg_parts.append(f'  <text x="{col_x[idx]}" y="{stats_y1}" class="stat-val">{val}</text>')
        svg_parts.append(f'  <text x="{col_x[idx]}" y="{stats_y1 + 17}" class="stat-sub">{sub}</text>')

    for idx, (val, sub) in enumerate(row2):
        svg_parts.append(f'  <text x="{col_x[idx]}" y="{stats_y2}" class="stat-val">{val}</text>')
        svg_parts.append(f'  <text x="{col_x[idx]}" y="{stats_y2 + 17}" class="stat-sub">{sub}</text>')

    svg_parts.append("</svg>")

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(svg_parts))


if __name__ == "__main__":
    submissions = fetch_submissions(HANDLE)
    generate_svg(HANDLE, submissions, "assets/codeforces_activity.svg")
    print("Codeforces activity graph updated")
