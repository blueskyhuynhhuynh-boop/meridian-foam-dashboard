# Meridian Foam Co. Price Desk

## Proposal provenance and priority

Milestone 1, November 2, 2026, is the source proposal for ITOM 4336. Loc Huynh and Paisley Beck are the project team. Loc leads implementation, verification and deployment. The updated acceptance plan replaces the earlier timed classmate test with Loc's personal walkthrough. The spreadsheet comparison during design remains required.

## Course delivery evidence

Use a real slash-command workflow with two cooperating agents and at least one MCP server performing a meaningful task. Present the dashboard's business decision first, use user-facing labels, show the data date, a useful chart or table and the limits of the data. Log each refresh under work/runs/ and document it in README. Show two full runs on different raw inputs and a dashboard screenshot after each. Prepare a five-minute walkthrough plus one minute of questions, a project ZIP or permitted GitHub link, a technical report PDF with an AI-use statement, and a student-written synthesis PDF. The supplied delivery guide also identifies external-user testing as stronger UX grading evidence. Treat that distinction separately from the owner's personal acceptance check.

WHAT DANA MUST BE ABLE TO DO

Build an interactive pricing dashboard for Dana, the sales manager of a fictional Ontario EPS manufacturer. She should be able to enable or disable a price change for each product, adjust the price in CAD/kg with a slider or input box, combine changes across products, and reset to the unchanged-price plan.

Show the baseline and scenario side by side. For each, display projected sales volume in kg, total company revenue in CAD, and monthly operating profit in CAD. Show the changes from baseline and make the demand assumptions visible. For a price increase, show how much volume the product could lose before its contribution falls below baseline, holding other products and unit variable costs constant.

Monthly operating profit equals total revenue minus total variable costs minus monthly fixed costs. Deduct fixed costs once per company per month. Scenario controls must recalculate immediately in the browser.

BUILD AND TEST LOCALLY FIRST

1. Write a saved, fixed-seed script that generates 36 months of fictional sales and costs for EPS blocks, sheets, and molded packaging. Include product and customer codes, dates, kg, CAD/kg prices, variable costs, monthly fixed costs, and demand assumptions. Represent seasonality, customer differences, and price changes. Include missing values, duplicates, and invalid quantities to test cleaning. Preserve the raw files.
2. Implement the local refresh workflow behind `/refresh-price-desk <sales-file>`. Claude Code should coordinate and explain the run. Codex should be able to invoke and test the underlying scripts directly. Chain cleaning, validation, calculations, SQLite updates, and JSON export. Stop the run on failed checks and preserve the last successful dashboard output.
3. Build the interactive GitHub Pages dashboard from the exported JSON. During rough design, compare the steps for running one-product and two-product scenarios in the dashboard and in an equivalent spreadsheet. Record what you actually observe.
4. Make local Git commits at working milestones. Configure a GitHub Actions check for each push. Once the local acceptance checks pass, show me the proposed push and publishing plan for approval.

ACCEPTANCE CHECKS

- Pricing accuracy. Run five predefined scenarios covering a single-product change, multiple-product changes, and reset. Compare projected sales mass, revenue, and operating profit against independent calculations. Monetary totals must match within CAD 0.01. Show two hand calculations using synthetic figures. Verify that reset reproduces the baseline.
- Forecast performance. Compare the regression forecast and the seasonal baseline on the same later, unseen months using mean absolute error in kg. Report the evaluation period and both scores. Use regression only if its error is no higher than the seasonal baseline’s. Otherwise, retain the baseline and label the price-response assumptions used by the dashboard.
- Dashboard walkthrough. I will personally verify the single-product, multi-product, and reset flows. Give me a short set of steps with the expected results so I can check them myself.

EXECUTIVE DECISION VIEWS

The Pages dashboard compares operating profit, revenue, kg and operating margin. Show a contribution bridge, product volume pairs and company profit across prices for a selected product while peers keep their settings. Recalculate insights, demand risks and break-even volumes after every change. Show chart values in tables and verify loss, zero and narrow-screen cases. Track this revision separately from the original scope.

GITHUB SUBMISSION

Before pushing, check the Canvas assignment or Dr. Kannan’s instructions for the required repository. If he assigned our team an SMU GitHub repository or GitHub Classroom repository for submission, use that destination. If he supplied a starter repository, follow the assignment’s instructions for using or forking it. If the course allows our own team repository, use the one I designate.

If the destination is unclear, continue authorized local work and ask me for the relevant course instructions before pushing. Show the exact repository and branch in the publishing plan. Push only class project files with generated data. Keep the private repository local.

CLOUD BONUS

After validating the SQLite and GitHub Pages build, use the same generated data and pricing logic for the Streamlit and team MySQL bonus. Show the exact SQL writes and target database for approval before applying them.

I will configure the rotated database credentials in the ignored local `.env` and Streamlit Secrets. Use runtime configuration and keep credentials out of Git, chat, logs, and handoffs. Once deployment is approved, verify that the live Streamlit app reads the generated rows from the assigned MySQL database. Report the observed result and the live app link.

DELIVERY

Provide the repository link, the GitHub Pages URL, and the Streamlit URL if the bonus deployment is verified. Include the refresh command, five pricing scenario results, two hand checks, both forecast scores, and the model selected. Record the evidence and remaining work in the class `HANDOFF.md`.
