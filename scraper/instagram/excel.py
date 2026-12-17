"""Writes an Excel file to read before anything is saved in the database.

Sheets: Summary, Changan posts (the ones the database step would save), and
All fetched posts (with a Yes/No column for Changan).
"""

from datetime import date

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from .. import settings
from ..utils import load_posts
from .report import load_labels, report_row

COLUMNS = [
    "Date Posted", "Platform", "Campaign", "Owned / Earned", "Collaborator / Influencer",
    "Post Type", "Topic", "Content Theme", "Post Link", "Video Views", "Reach",
    "Impressions", "Likes", "Comments", "Shares", "Saves", "Total Engagement", "Month",
]
WIDTHS = [17, 10, 18, 10, 24, 13, 24, 16, 40, 11, 8, 12, 9, 10, 9, 9, 12, 15, 16, 10, 60]
THIN = Side(style="thin", color="D9D9D9")


def post_url(post):
    return (post.get("metadata") or {}).get("post_url")


def caption(post):
    text = (post.get("metadata") or {}).get("caption") or post.get("title") or ""
    return " ".join(text.split())[:300]


def sheet(workbook, title, rows, with_flag):
    ws = workbook.create_sheet(title)
    ws.append(COLUMNS + ["Account"] + (["About Changan"] if with_flag else []) + ["Caption"])

    for row, is_changan, text in rows:
        ws.append(
            [row[name] for name in COLUMNS] + [row["Account"]]
            + (["Yes" if is_changan else "No"] if with_flag else []) + [text]
        )

    for line in ws.iter_rows():
        for cell in line:
            cell.font = Font(name="Arial", size=10)
            cell.alignment = Alignment(vertical="top", wrap_text=cell.column == ws.max_column)
            cell.border = Border(bottom=THIN)

    for cell in ws[1]:
        cell.font = Font(name="Arial", size=10, bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F3864")

    for number in range(2, ws.max_row + 1):
        link = ws.cell(number, 9)
        link.hyperlink = link.value
        link.font = Font(name="Arial", size=10, color="0563C1", underline="single")
        for column in range(10, 18):
            ws.cell(number, column).number_format = "#,##0"
            ws.cell(number, column).alignment = Alignment(horizontal="right", vertical="top")

    for letter, width in zip(
        [chr(65 + i) for i in range(len(WIDTHS))], WIDTHS[: ws.max_column - (0 if with_flag else 1)] + [60]
    ):
        ws.column_dimensions[letter].width = width

    ws.freeze_panes = "B2"
    ws.auto_filter.ref = ws.dimensions


def run(since=None):
    all_posts = [p for p in load_posts(settings.platform_file("instagram", "ALL_POSTS")) if isinstance(p, dict)]
    filtered = {post_url(p) for p in load_posts(settings.platform_file("instagram", "FILTERED_POSTS"))}
    labels = load_labels()

    if since:
        all_posts = [p for p in all_posts if ((p.get("metadata") or {}).get("taken_at") or "")[:10] >= since]

    rows = sorted(
        ((report_row(p, labels), post_url(p) in filtered, caption(p)) for p in all_posts),
        key=lambda item: item[0]["Date Posted"], reverse=True,
    )

    workbook = Workbook()
    summary = workbook.active
    summary.title = "Summary"
    summary.append(["Account", "Posts fetched", "About Changan", "Oldest post", "Newest post"])

    for account in sorted({row["Account"] for row, _, _ in rows}):
        mine = [(row, flag) for row, flag, _ in rows if row["Account"] == account]
        dates = sorted(row["Date Posted"] for row, _ in mine)
        summary.append([account, len(mine), sum(flag for _, flag in mine), dates[0][:10], dates[-1][:10]])

    summary.append(["Total", len(rows), sum(flag for _, flag, _ in rows), "", ""])
    summary.append([])
    summary.append([f"Posts from {since or 'the beginning'} to {date.today()}. Nothing here is saved in the database yet."])
    summary.append(["Reach and Impressions are N/A: only the account owner can see them. Photos have no shares or saves."])

    for line in summary.iter_rows():
        for cell in line:
            cell.font = Font(name="Arial", size=10, bold=cell.row == 1 or cell.value == "Total")
    for cell in summary[1]:
        cell.font = Font(name="Arial", size=10, bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F3864")
    for letter, width in zip("ABCDE", [22, 14, 15, 13, 13]):
        summary.column_dimensions[letter].width = width

    sheet(workbook, "Changan posts", [item for item in rows if item[1]], with_flag=False)
    sheet(workbook, "All fetched posts", rows, with_flag=True)

    folder = settings.BASE_DIR / "reports"
    folder.mkdir(exist_ok=True)
    path = folder / f"instagram_posts_{since or 'all'}_to_{date.today()}.xlsx"
    workbook.save(path)

    print(f"\nINSTAGRAM posts in the file: {len(rows)}, about Changan: {sum(flag for _, flag, _ in rows)}")
    print(f"Excel file: {path}")
