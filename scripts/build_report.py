"""Build the technical evidence draft from the verified synthetic class run."""
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, PageBreak, Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work"
RUNS = WORK / "runs"
styles = getSampleStyleSheet()
styles["Title"].textColor = colors.HexColor("#123f34")
styles["Heading2"].textColor = colors.HexColor("#123f34")
flow = []


def para(text, style="BodyText"):
    flow.extend((Paragraph(text, styles[style]), Spacer(1, 7)))


def matrix(rows, widths):
    table = Table(rows, colWidths=widths)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#123f34")),
        ("TEXTCOLOR", (0,0), (-1,0), colors.white),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#edf5ef")]),
        ("VALIGN", (0,0), (-1,-1), "TOP"),
        ("ALIGN", (1,1), (-1,-1), "RIGHT"),
        ("BOTTOMPADDING", (0,0), (-1,-1), 8),
        ("TOPPADDING", (0,0), (-1,-1), 8),
    ]))
    flow.extend((table, Spacer(1, 12)))


para("Meridian Foam Co. Price Desk", "Title")
para("ITOM 4336 | Loc Huynh and Paisley Beck | Technical report")
para("1. Dana's pricing decision", "Heading2")
para("Dana manages sales for a fictional Ontario EPS manufacturer. She needs to see whether volume loss would cancel a price increase and what multiple changes do to company profit. The app shows projected mass, revenue and profit from a single set of assumptions. Adoption would require validated costs, demand estimates and a repeatable sales feed.")
para("2. The dashboard", "Heading2")
para("The first row compares company outcomes to baseline. The product table shows prices, projected sales and contribution-preserving volume loss. The data date and assumptions are visible. Changing the block and sheet prices in the active run increased projected profit to CAD 11,646.95 while reducing projected revenue.")
img = RUNS / "20261129T225909-1d57cae2" / "dashboard.png"
flow.append(Image(img, width=490, height=378))
flow.append(PageBreak())
para("3. How it is built", "Heading2")
matrix([
    ["Orchestrator","Local workflow","Decision and verification"],
    ["/refresh-price-desk","CSV > validation > forecast","SQLite snapshot > JSON"],
    ["Pricing reviewer","Raw hash and row count","Independent baseline calculation"],
    ["Chrome DevTools MCP","Browser scenario and reset","Screenshot and console evidence"],
], [135,175,180])
para("Claude Code ran the refresh command and delegated to the pricing reviewer. The reviewer independently checked the raw hash, SQLite count, active JSON and baseline profit. Chrome DevTools MCP 1.14.0 changed prices, reset the dashboard, captured a screenshot and checked the console.")
para("4. Data and accuracy", "Heading2")
para("Two fixed seeds generate 36 months of product and customer sales. Each successful run retained 864 rows and rejected three known dirty rows. The raw inputs remained intact. Fixed costs are charged once per company per month, and CAD/kg controls apply to individual products.")
matrix([
    ["Scenario","Projected kg","Revenue CAD","Operating profit CAD"],
    ["Blocks +0.25","15,481.75","74,466.92","11,103.87"],
    ["Sheets +0.30","15,639.67","74,109.66","10,738.58"],
    ["Both increases","15,047.65","73,685.98","11,646.95"],
    ["Packaging -0.20","16,175.83","74,753.11","9,653.85"],
    ["Reset","16,073.77","74,890.60","10,195.50"],
], [138,98,108,146])
para("Independent calculations agreed within CAD 0.01. The two teaching checks in work/ACCEPTANCE.md give 280 kg, CAD 1,280 revenue and CAD 540 profit for one change, and 260 kg, CAD 1,344 revenue and CAD 644 profit for two changes.")
para("July through December 2025 held-out MAE was 262.80 kg for the seasonal baseline and 166.71 kg for seasonal regression. Regression was selected. Price response remains an explicit synthetic assumption.")
para("5. One run, step by step", "Heading2")
para("Run 20261129T225909-1d57cae2 validated data/raw/sales.csv, logged the three rejections, stored 864 accepted rows in SQLite, exported dashboard.json and activated docs/data.json. The alternate run contains the same evidence from a different raw file. Both have screenshots after the tested price changes.")
flow.append(PageBreak())
para("6. What went wrong", "Heading2")
para("A test on Windows found an open SQLite handle. Explicit closure fixed the test. A separate malformed CSV stopped on the header and preserved the active export byte for byte. The initial screenshot exposed incorrect punctuation encoding and ambiguous currency. Both were corrected. Chrome DevTools MCP then found a missing favicon. After the fix, the console had zero errors. Loc's personal walkthrough remains pending.")
alt = RUNS / "20261129T225908-a40ec87f" / "dashboard.png"
flow.append(Image(alt, width=490, height=378))
para("Alternate run 20261129T225908-a40ec87f, after the two price changes.")
para("7. Cloud bonus", "Heading2")
para('Course delivery is a group upload in Canvas. The <a href="https://blueskyhuynhhuynh-boop.github.io/meridian-foam-dashboard/" color="#123f34">live GitHub Pages dashboard</a> passed the browser flow checks. The <a href="https://github.com/blueskyhuynhhuynh-boop/meridian-foam-dashboard/actions/runs/46350291181" color="#123f34">GitHub Actions run</a> passed. The Streamlit interface and database code are available locally. The live MySQL connection, loaded rows and Streamlit URL are pending password rotation and deployment access.')
para("8. AI-use statement", "Heading2")
para("Codex assisted with implementation, tests, dashboard design, the spreadsheet comparison and this technical report. Claude Code coordinated the live refresh and review. Chrome DevTools MCP tested the browser. The team should update this statement after final editing.")
flow.append(PageBreak())
para("9. Executive pricing decision", "Heading2")
para("Increasing blocks to CAD 3.82/kg and sheets to CAD 5.13/kg lifts modeled monthly operating profit from CAD 10,195.50 to CAD 11,646.95. Margin moves from 13.61% to 15.81%. Revenue and volume decline. The improvement depends on customers responding as assumed.")
matrix([
    ["Changed product","Contribution gain","Allowable loss","Modeled loss"],
    ["EPS blocks","CAD 908.36","1,170.60 kg","592.02 kg"],
    ["EPS sheets","CAD 543.08","695.20 kg","434.10 kg"],
], [128,125,120,117])
para("The bridge attributes the profit movement to each product. The volume chart includes unchanged products. The sensitivity curve varies one price at a time and keeps the other scenario prices fixed. Use its value table to compare a candidate price with baseline and current markers.")
para("Break-even volume equals baseline product contribution divided by scenario contribution per kg. A price cut can require additional volume. A product with no baseline volume, no positive baseline contribution or no positive scenario unit contribution has no positive-volume target in this view. Profit can be negative. Zero revenue leaves operating margin undefined.")
para("Calculations retain full precision until display. A difference computed before rounding can differ by a cent from subtracting displayed totals. Margin movements use percentage points. Relative changes have a percentage only for a positive baseline.")
para("Browser acceptance compared displayed totals, product contributions, chart tables and sensitivity values with independently calculated expectations. Single, combined, toggle-off and reset flows passed, including zero revenue, negative profit and layouts at 1360, 375 and 320 pixels. The same executive scenarios passed on the live Pages release 18f6822. The personal walkthrough is still pending.")
(ROOT/"delivery").mkdir(exist_ok=True)
SimpleDocTemplate(str(ROOT/"delivery/Technical_Report.pdf"),leftMargin=54,rightMargin=54,
                  topMargin=42,bottomMargin=42,title="Meridian Foam Co. Price Desk").build(flow)
