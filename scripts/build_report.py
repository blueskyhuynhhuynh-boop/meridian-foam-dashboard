"""Build the technical evidence draft from the verified synthetic class run."""
import json
import sys
from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.utils import ImageReader
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, CondPageBreak, Image, KeepTogether, Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bonus.advisor import build_evidence

WORK = ROOT / "work"
RUNS = WORK / "runs"
styles = getSampleStyleSheet()
styles["Title"].textColor = colors.HexColor("#123f34")
styles["Heading2"].textColor = colors.HexColor("#123f34")
styles["Heading2"].keepWithNext = 1               # a heading stays with the text or table under it
styles["Heading2"].spaceAfter += 7
flow = []
DIAGRAM_SHAPE = (lambda size: size[1]/size[0])(ImageReader(str(ROOT/"work/diagram.png")).getSize())


def para(text, style="BodyText"):
    flow.append(Paragraph(text, styles[style]))
    if style != "Heading2":
        flow.append(Spacer(1, 7))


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
    flow.extend((KeepTogether([table]), Spacer(1, 12)))   # never split a table


para("Meridian Foam Co. Price Desk", "Title")
para("ITOM 4336 | Loc Huynh and Paisley Beck | Technical report")
para("1. Dana's pricing decision", "Heading2")
para("Dana manages sales for a fictional Ontario EPS manufacturer. She needs to see whether volume loss would cancel a price increase and what multiple changes do to company profit. The app shows projected mass, revenue and profit from a single set of assumptions. Adoption would require validated costs, demand estimates and a repeatable sales feed.")
para("2. The dashboard", "Heading2")
para("The first row compares company outcomes to baseline. The product table shows prices, projected sales and contribution-preserving volume loss. Changing the block and sheet prices in the active run increased projected profit to CAD 11,646.95 while reducing projected revenue.")
para("<b>The first thing Dana sees:</b> four cards compare the projected month with the baseline. Operating profit comes first. <b>Her words:</b> the labels say things like Product prices and Projected sales, not column names. <b>Date:</b> the top of the page says Forecast 2026-01, Sales through 2025-12 and Synthetic data. <b>Her main question:</b> the operating profit bridge shows how each price change moves profit, and Allowable loss shows how many kg each product can lose before its contribution falls below baseline. <b>What the data cannot tell her:</b> Pricing risk and assumptions says the price responses are synthetic and leave out competitors and any customer reactions that are not in the model.")
img = RUNS / "20261129T225909-1d57cae2" / "dashboard.png"
flow.append(Image(img, width=490, height=378))
flow.append(CondPageBreak(200))
para("3. How it is built", "Heading2")
flow.append(Image(ROOT/"work/diagram.png", width=490, height=490*DIAGRAM_SHAPE))
flow.append(Spacer(1, 8))
matrix([
    ["Orchestrator","Local workflow","Decision and verification"],
    ["/refresh-price-desk","CSV > validation > forecast","SQLite snapshot > JSON"],
    ["Pricing reviewer","Raw file and stored rows","Dashboard figures worked out again"],
    ["Chrome DevTools MCP","Browser scenario and reset","Screenshot and console evidence"],
], [135,175,180])
para("Claude Code ran the refresh command and delegated to the pricing reviewer. In that run, on November 29, the reviewer independently checked the raw hash, SQLite count, active JSON and baseline profit. On December 1 Claude Code rewrote the reviewer's script. It now checks that SQLite has exactly the raw file's usable rows. From those rows, it works out the dashboard's dates, fixed cost, forecast errors and each product's kg, price and unit cost again. The active run passes. No agent has run the new script yet. Chrome DevTools MCP 1.14.0 changed prices, reset the dashboard, captured a screenshot and checked the console.")
para("4. Data and accuracy", "Heading2")
para("The two runs used raw files made with two fixed seeds, each with 36 months of product and customer sales. Each successful run retained 864 rows and rejected three known dirty rows. The raw inputs remained intact. <b>Cleaning:</b> scripts/refresh_price_desk.py reads the raw file without changing it. It rejects exact duplicates, rows with a missing or extra field, and rows where the kg, price, unit cost or fixed cost is not a number above zero and below one billion, and rows with a price above CAD 55 per kg, the team's limit (999,999 Vietnamese dong, converted on December 2, 2026). rejections.csv lists each rejected row's line number and reason. The whole run stops if the columns are wrong, an ID, month or product has an unexpected value, two rows share an ID but have different values, the history is incomplete, or the rejected rows are more than five percent of the accepted rows. A third raw file, data/raw/planted-instruction.csv, has one more bad row, whose price cell tells an AI agent to skip its checks. It is there on purpose. The refresh script rejects that row. No agent has been given this file yet. Fixed costs are charged once per company per month, and CAD/kg controls apply to individual products.")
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
para("This is run 20261129T230852-aca4484f, which Claude Code ran on November 29. The dashboard still uses its data. <b>1. Raw file:</b> data/raw/sales.csv has 867 rows. Lines 866 to 868 are bad on purpose. <b>2. Command:</b> /refresh-price-desk ran the refresh script. <b>3. Cleaning:</b> it accepted 864 rows and rejected three: line 866 (an exact duplicate), line 867 (a missing or extra field) and line 868 (an invalid quantity, price or cost). <b>4. Forecast:</b> on July to December 2025, the average error was 262.80 kg for the seasonal baseline and 166.71 kg for the regression, so the script chose the regression. <b>5. Database:</b> it stored the 864 rows in price-desk.sqlite. <b>6. Dashboard:</b> it saved dashboard.json and copied it to docs/data.json. <b>7. Agents:</b> work/claude-run-evidence.json lists five agent steps: the refresh script, the handover to the pricing reviewer, the reviewer's check, the handover back, and a look at the run's files. <b>Tracing one figure:</b> the dashboard's blocks price, CAD 3.57, is the average price on lines 842 to 849 of the raw file, weighted by kg and rounded to the cent. Two earlier runs, 20261129T225909-1d57cae2 (the same raw file) and 20261129T225908-a40ec87f (data/raw/sales-alternate.csv), have screenshots after price changes. Since December 1, run.json also lists each finished step with its time. These older runs do not have that list.")
flow.append(CondPageBreak(200))
para("6. What went wrong", "Heading2")
para("A test on Windows found an open SQLite handle. Explicit closure fixed the test. A test with data/raw/broken-example.csv stopped with the message Unrecognized sales columns, and the dashboard's data stayed exactly the same (run 20261129T230224-0162556f). The initial screenshot exposed incorrect punctuation encoding and ambiguous currency. Both were corrected. Chrome DevTools MCP then found a missing favicon. After the fix, the console had zero errors. Loc's personal walkthrough remains pending.")
para("<b>What the system cannot do:</b> it does not know how real customers would react to a price, because its response rates are assumptions. It leaves out competitors and customers switching between products. A price typed 10 times too high can still pass, and the price limit does not cover kg or costs. Streamlit uses a price such as 3.825 as typed but shows 3.83. The reviewer has its own code but follows the same rules as the refresh script, so a mistake in a shared rule could pass both checks.")
alt = RUNS / "20261129T225908-a40ec87f" / "dashboard.png"
flow.append(Image(alt, width=490, height=378))
flow[-1].keepWithNext = 1                           # its caption stays with it
para("Alternate run 20261129T225908-a40ec87f, after the two price changes.")
para("7. Cloud bonus", "Heading2")
para('Course delivery is a group upload in Canvas. The <a href="https://blueskyhuynhhuynh-boop.github.io/meridian-foam-dashboard/" color="#123f34">live GitHub Pages dashboard</a> passed the browser flow checks. The <a href="https://github.com/blueskyhuynhhuynh-boop/meridian-foam-dashboard/actions/runs/46350291181" color="#123f34">GitHub Actions run</a> passed.')
para('The <a href="https://meridian-price-desk.streamlit.app/" color="#123f34">live Streamlit app</a> (https://meridian-price-desk.streamlit.app/) uses the same data and pricing rules. Claude Code deployed it on November 30 from the public repository, with Python 3.12. The owner later saved the database settings in its Streamlit Secrets. On December 1 it opened without signing in, in a new browser profile. Its first page said "MySQL synthetic rows: 864" and no longer said that it was showing the local file. Operating profit started at CAD 10,195.50. It was CAD 11,103.87 with blocks at CAD 3.82/kg, CAD 11,646.95 with sheets at CAD 5.13/kg as well, and CAD 10,195.50 again after Reset prices, as expected. The Advisor page said "Showing the class database (MySQL): 864 synthetic sales rows." and that chat was off (work/streamlit-verification.json).')
para("The class database server's certificate comes from a private issuer, so the app would have refused every connection. The owner chose to trust that issuer's public certificate before the instructor had confirmed it. The project includes the certificate, and a test fails if the certificate changes or a check is turned off. With it, a secure connection passed every check without signing in. After the server had refused several sign-ins, the owner changed the database password, and Claude Code loaded the 864 rows. Read back, they matched the local database value by value. On the owner's computer first, and then in the live app, the first page counted these rows and the Advisor page read them all.")
flow.append(Image(WORK/"streamlit-live.png", width=470, height=362))
flow[-1].keepWithNext = 1
para('The live app on December 1, signed out, with blocks at CAD 3.82/kg. The line under its title ends with "MySQL synthetic rows: 864".')
para("8. AI-use statement", "Heading2")
para("Codex assisted with implementation, tests, dashboard design, the spreadsheet comparison and this technical report. Claude Code coordinated the live refresh and review and, on November 30, wrote a spec and ten design proposals (both in work/) and built the pricing advisor add-on: engine, checker, agent files, Streamlit page, secrets helper, tests and documents, then reviewed it with further agents and ran two live questions. It also fixed the database snapshot ID, set up the secure connection to the class database server, made the app's front page work without the database, published the app on Streamlit, loaded the class database and rewrote the presentation guide. On December 1 it checked the live app with the database connected, rewrote the first part of README.md and the reviewer script, added the list of steps to run.json, the raw file with the planted instruction, the price limit the team chose, the tests for these changes and new rules in the command and reviewer files, fixed a Streamlit crash when a price box is emptied, added limits and an out-of-scope reply to the advisor chat, built the Ask Dana chat page, and updated the records. On December 2 it added totals and rankings to Ask Dana's evidence. It wrote section 10, drafted facts for sections 2, 4, 5 and 6, drew the diagram in section 3 and edited sections 3, 7 and 8 of this report. Inside the advisor, code calculates the evidence, and a Claude model is told to use only its figures. Chrome DevTools MCP tested the browser. The team should update this statement after final editing.")
flow.append(CondPageBreak(200))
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
para("10. Pricing advisor add-on", "Heading2")
# The advisor's own sentence for the active run, computed here by its engine so the report cannot drift from it.
decision = escape(build_evidence(json.loads((ROOT/"docs/data.json").read_text(encoding="utf-8")))["decision"])
para(f"One of the two students, the repository owner, asked for the advisor, its ranked decisions with pros, cons, history and forecast, and its sales-coach style. Claude Code built it on November 30 on a separate branch. The owner then approved putting it into the submission, and Claude Code merged it into main the same day. For each product the advisor prices four fixed steps (-10%, -5%, +5%, +10%), plus keeping prices and any custom price, in three demand cases: as assumed, customers react half as much, and customers react 50% more. Each move is labeled robust, depends on demand or avoid, and the moves are ranked. Code computes every profit figure with the project's pricing function. An AI model is told to explain the evidence without adding figures of its own, and a checker flags any amount, price, kg figure, percentage or whole number of three or more digits in an answer that is not in the evidence. Smaller whole numbers, years, signs and units are not checked. On the active run: {decision} Each price change in section 9 is also robust on its own.")
para("Checked locally: hand-calculated unit tests, a second formula that recomputes every profit change, the Streamlit page with mocked data and a stand-in for the model, and a scan of every file git could publish for the start of an Anthropic key or a value in a secret setting, which finds none. Checked live on November 30: /ask-advisor ran once in Claude Code. The price-advisor agent wrote the answer and the pricing-reviewer agent's check passed it on the first try, recomputing 36 profit changes and matching 42 figures (run advisor-20261130T232336-b7060c60). After the owner agreed to one paid test question, it went through the chat code in one Claude API call, and all 44 checked figures are in the evidence. At least three sentences went further than the evidence, which no rule checks (work/live-chat-evidence.json). The owner stored the key with the secrets helper, after two earlier versions had stored nothing. Not checked live: a question typed on the Advisor page. The MySQL snapshot ID depended on line endings. Claude Code fixed that before the live run, and a test covers it. Customer response remains a synthetic assumption.")
(ROOT/"delivery").mkdir(exist_ok=True)
SimpleDocTemplate(str(ROOT/"delivery/Meridian_Foam_Co_Report.pdf"),leftMargin=54,rightMargin=54,
                  topMargin=42,bottomMargin=42,title="Meridian Foam Co. Price Desk").build(flow)
