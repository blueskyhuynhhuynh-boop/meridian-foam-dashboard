# Presentation and rehearsal guide

## Six-minute demo

| Time | Speaker | Show |
|---|---|---|
| 0:00-0:45 | Loc | Dana's pricing decision. Ask whether raising two prices can improve profit even as revenue falls. |
| 0:45-1:35 | Paisley | Show the generated CSV, three rejected rows, and the SQLite snapshot. Open the logged Claude reviewer result. |
| 1:35-3:05 | Loc | Open the dashboard. Enable blocks at CAD 3.82/kg, then sheets at CAD 5.13/kg. Explain the loss limit, disable blocks, then reset. |
| 3:05-4:05 | Paisley | Compare the same cases in the spreadsheet. Point to the holdout MAE and explain why regression was selected. |
| 4:05-5:00 | Both | Explain synthetic demand assumptions, the malformed-file test and the dashboard fallback. Show the optional live bonus only if verified. |
| 5:00-6:00 | Both | Questions. |

Optional, suggested by the AI assistant on November 30 and for the team to decide: about 20 seconds inside the last speaking slot, only if rehearsed. Open work/runs/advisor-20261130T232336-b7060c60 and show evidence.json, answer.md and review.json (PASS). Say in your own words that code calculates the evidence, a model is told to use only its figures, and a second agent runs a script that looks up the amounts, prices, kg figures and percentages of the answer in the evidence. Small whole numbers and the reasoning are not checked. The table above runs to 6:00 without it, so something else must give up the time.

## Demonstration checklist

- [ ] Run the preview and keep the screenshot as a backup. Check font and viewport before presenting.
- [ ] Baseline profit CAD 10,195.50. Blocks only CAD 11,103.87. Both CAD 11,646.95. With blocks switched off CAD 10,738.58. Reset CAD 10,195.50.
- [ ] Point to the row count, rejection file, and run log from the same run. Explain why the malformed file did not replace the last successful export.
- [ ] If the advisor is shown: both speakers can explain bonus/advisor.py, the two agent files and scripts/check_advice.py in plain words.
- [ ] Each speaker rehearses their section. Time five minutes plus one minute for questions.
- [ ] Record who rehearsed, actual duration, any defect, and what changed. Record Loc's separate personal walkthrough in ACCEPTANCE.md.

## Team-authored synthesis worksheet

The rubric requires the team to write its own synthesis. The prompts below are an outline, not submission prose. Loc and Paisley should complete the document themselves and export one to two pages.

1. Write in your own words about the problem, why you chose it, and each person's contribution.
2. Describe the technical design and how Claude orchestration, independent verification, and browser MCP helped or fell short.
3. Explain an observed error, how you found it, and what you changed. Explain what the test still cannot prove.
4. Reflect on teamwork and human validation. Distinguish what you actually observed from open work.
5. Identify improvements for a real deployment, then check the rubric, length, and attribution before exporting.
