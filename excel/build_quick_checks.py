"""Build excel/quick_checks.xlsx: the SQL repeat rates checked again with Excel formulas.

    python excel/build_quick_checks.py      (run refresh.py first)

Open the file in Excel and the formulas calculate by themselves. If LibreOffice
is installed, the script also calculates them now, so previews show numbers.
"""
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Font, PatternFill

ROOT = Path(__file__).resolve().parents[1]
PROCESSED, OUT = ROOT / "data" / "processed", ROOT / "excel" / "quick_checks.xlsx"
BOLD, NOTE = Font(name="Calibri", bold=True), Font(name="Calibri", italic=True, color="5B6776")
HEAD_FONT, HEAD_FILL = Font(name="Calibri", bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1F5F8B")


def header(ws, row, names):
    for col, name in enumerate(names, 1):
        cell = ws.cell(row, col, name)
        cell.font, cell.fill = HEAD_FONT, HEAD_FILL
        cell.alignment = Alignment(wrap_text=True, vertical="center")


def data_sheet(ws, customers):
    df = customers[customers.is_mature].copy()
    df["first_month"] = pd.to_datetime(df.first_date).dt.to_period("M").dt.to_timestamp()
    df["delivery"] = df.is_late.map({True: "Late", False: "On time"}).fillna("No delivery date")
    df["repeat_180"] = df.repeat_180.astype(int)
    cols = ["customer_key", "first_month", "state", "category", "delivery",
            "review_score", "item_value", "repeat_180"]
    header(ws, 1, cols)
    for r, row in enumerate(df[cols].itertuples(index=False), 2):
        for c, value in enumerate(row, 1):
            if pd.notna(value):  # a missing review or value stays an empty cell
                ws.cell(r, c, value.to_pydatetime() if c == 2 else value)
        ws.cell(r, 2).number_format = "mmm yyyy"
        ws.cell(r, 7).number_format = "#,##0.00"
    for letter, width in zip("ABCDEFGH", [14, 13, 8, 34, 17, 14, 12, 12]):
        ws.column_dimensions[letter].width = width
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:H{len(df) + 1}"
    return df


def checks_sheet(ws, results, months):
    titles = ["Group", "Customers (Excel)", "Customers (SQL)", "Difference",
              "Repeat rate % (Excel)", "Repeat rate % (SQL)", "Difference", "Note"]
    ws["A1"], ws["A1"].font = "Quick checks: does Excel agree with SQL?", Font(name="Calibri", bold=True, size=14)
    ws["A2"] = ("Excel numbers are live formulas on the Data sheet (mature customers only). SQL numbers "
                "come from results.json. SQL rounds rates to 2 decimals, so differences compare rounded values.")
    ws["A2"].font = NOTE
    ws["A3"], ws["A3"].font = "Result", BOLD
    row, diffs = 5, []

    def section(title):
        nonlocal row
        ws.cell(row, 1, title).font = Font(name="Calibri", bold=True, size=12)
        header(ws, row + 1, titles)
        row += 2

    def line(label, column, sql_n, sql_rate, note="", fmt=None):
        """One group: count and repeat rate by formula, next to the SQL value."""
        nonlocal row
        ws.cell(row, 1, label).alignment = Alignment(horizontal="left")
        if fmt:
            ws.cell(row, 1).number_format = fmt
        if column:
            match = f"Data!${column}:${column},$A{row}"
            ws.cell(row, 2, f"=COUNTIFS({match})")
            ws.cell(row, 5, f"=100*AVERAGEIFS(Data!$H:$H,{match})")
        else:
            ws.cell(row, 2, "=COUNT(Data!$A:$A)")
            ws.cell(row, 5, "=100*AVERAGE(Data!$H:$H)")
        if sql_n is not None:
            ws.cell(row, 3, sql_n)
            ws.cell(row, 4, f"=B{row}-C{row}")
            diffs.append(f"D{row}")
        if sql_rate is not None:
            ws.cell(row, 6, sql_rate)
            ws.cell(row, 7, f"=ROUND(ROUND(E{row},2)-F{row},4)")
            diffs.append(f"G{row}")
        ws.cell(row, 8, note).font = NOTE
        for c, f in zip(range(2, 8), ["#,##0", "#,##0", "0", "0.000", "0.00", "0.00"]):
            ws.cell(row, c).number_format = f
        row += 1

    def single(label, formula, sql, fmt, places, note=""):
        """One number that is not a group: value, SQL value, difference."""
        nonlocal row
        ws.cell(row, 1, label)
        ws.cell(row, 2, formula)
        ws.cell(row, 3, sql)
        ws.cell(row, 4, f"=ROUND(ROUND(B{row},{places})-C{row},4)")
        for c in (2, 3, 4):
            ws.cell(row, c).number_format = fmt
        ws.cell(row, 8, note).font = NOTE
        diffs.append(f"D{row}")
        row += 1

    head, impact = results["headline"][0], results["impact_inputs"][0]
    section("Overall")
    line("All mature customers", None, head["mature_customers"], head["repeat_180_pct"])
    single("Customers who came back", "=COUNTIFS(Data!$H:$H,1)", head["came_back"], "#,##0", 0)

    row += 1
    section("By month of first order")
    sql_months = {pd.Timestamp(m["cohort_month"]): m for m in results["monthly_trend"]}
    for month in months:
        sql = sql_months.get(month)
        line(month.to_pydatetime(), "B", sql and sql["new_customers"], sql and sql["repeat_pct"],
             "" if sql else "Only part of this month was watched for 180 days, so SQL leaves it out",
             fmt="mmm yyyy")

    row += 1
    section("By delivery of the first order")
    on_time = results["by_delivery"][0]
    first = row
    line("On time", "E", on_time["customers"], on_time["repeat_pct"])
    line("Late", "E", impact["late_customers"], None, "SQL gives this rate as the gap below")
    line("No delivery date", "E", None, None, "Not compared in SQL: unknown is not the same as on time")
    single("Gap, on time minus late (points)", f"=E{first}-E{first + 1}", impact["late_gap_points"], "0.000", 3,
           "Columns B and C hold percentage points here, not customers")
    single("Average review, on time", '=AVERAGEIFS(Data!$F:$F,Data!$E:$E,"On time")',
           on_time["avg_review"], "0.00", 2,
           "Columns B and C hold a score here, not customers")

    row += 1
    section("By review score of the first order")
    for r in results["by_review"]:
        line(r["review_score"], "F", r["customers"], r["repeat_pct"])

    bad = "+".join(f"(ABS({d})>0.0001)" for d in diffs)
    ws["B3"] = f'=IF({bad}=0,"All {len(diffs)} checks match",({bad})&" of {len(diffs)} checks differ")'
    ws["B3"].font = BOLD
    ws.conditional_formatting.add(f"D7:D{row}", FormulaRule(
        formula=["AND(ISNUMBER(D7),ABS(D7)>0.0001)"], fill=PatternFill("solid", bgColor="F8C9C4")))
    ws.conditional_formatting.add(f"G7:G{row}", FormulaRule(
        formula=["AND(ISNUMBER(G7),ABS(G7)>0.0001)"], fill=PatternFill("solid", bgColor="F8C9C4")))
    for letter, width in zip("ABCDEFGH", [34, 13, 13, 12, 14, 14, 12, 62]):
        ws.column_dimensions[letter].width = width
    ws.freeze_panes = "A4"


def pivot_sheet(ws):
    ws["A1"], ws["A1"].font = "Build a pivot table from the Data sheet", Font(name="Calibri", bold=True, size=14)
    ws["A2"], ws["A2"].font = "This file has no pivot table yet. These 5 steps make one.", NOTE
    steps = [
        "Click any cell on the Data sheet and press Ctrl+A to select the whole table.",
        "Choose Insert > PivotTable, pick New Worksheet and press OK.",
        "Drag category to Rows. Drag customer_key to Values, click it, choose Value Field Settings and set it to Count.",
        "Drag repeat_180 to Values, open Value Field Settings, set it to Average, then Number Format > Percentage "
        "with 2 decimals. This is the repeat rate.",
        "Drag state and delivery to Filters. Right-click a number in the Count column and choose Sort > Largest to Smallest.",
    ]
    for i, step in enumerate(steps, 1):
        ws.cell(i + 3, 1, i).font = BOLD
        ws.cell(i + 3, 2, step).alignment = Alignment(wrap_text=True, vertical="top")
        ws.cell(i + 3, 1).alignment = Alignment(vertical="top", horizontal="center")
        ws.row_dimensions[i + 3].height = 34
    ws["A10"], ws["A10"].font = "Check it", BOLD
    ws["A11"] = ("With no filter, the Grand Total row should show the same customer count and repeat rate "
                 "as the first line of the Checks sheet.")
    ws.column_dimensions["A"].width, ws.column_dimensions["B"].width = 10, 100


def calculate(path):
    """Let LibreOffice, if present, store the formula results in the file."""
    office = shutil.which("soffice")
    if not office:
        return print("LibreOffice not found. Excel will calculate the formulas when you open the file.")
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([office, "--headless", "--convert-to", "xlsx:Calc MS Excel 2007 XML",
                        "--outdir", tmp, str(path)], check=True, capture_output=True)
        shutil.copyfile(Path(tmp) / path.name, path)


def main():
    results = json.loads((PROCESSED / "results.json").read_text(encoding="utf-8"))
    customers = pd.read_csv(PROCESSED / "customers.csv")
    wb = Workbook()
    wb.properties.creator = wb.properties.lastModifiedBy = "Mayank"
    wb.properties.title = "Olist retention quick checks"
    checks, data, pivot = wb.active, wb.create_sheet("Data"), wb.create_sheet("How To Pivot")
    checks.title = "Checks"
    rows = data_sheet(data, customers)
    checks_sheet(checks, results, sorted(rows.first_month.unique()))
    pivot_sheet(pivot)
    wb.calculation.fullCalcOnLoad = True
    wb.save(OUT)
    calculate(OUT)
    print(f"Wrote {OUT} ({OUT.stat().st_size / 1e6:.1f} MB, {len(rows):,} customers)")


if __name__ == "__main__":
    main()
