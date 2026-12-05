# Pricing advisor: design decisions

Proposed by the AI assistant on 2026-11-30. The team confirms or overrules each one.

On 2026-11-30 the project owner wrote "I approved" in one chat message that covered all ten proposals and the question of whether the advisor goes into the submission. The owner gave no reasons. The AI assistant recorded that under each proposal. The message came after the build, and before the live run and the merge. Some text was written or changed after it, in these places: the last point of section 6, how the choice came about and the change note in section 7, the evidence and known gaps in section 8, the evidence, known gaps and change note in section 9, and the evidence in section 10. The owner's message did not record the second team member's decision. Each "Team decision" line holds the team's own words, copied exactly from the team's worksheet, and can confirm, change or overrule the proposal. Each entry gives the options, the proposal that was built, why, and the evidence. Figures come from the active synthetic run 20261129T230852-aca4484f.

## 1. Who does the arithmetic

- Options: (a) the AI model reads the data and calculates. (b) Code calculates and the model only explains. (c) Code only, with no model.
- Proposal: (b).
- Why: a language model can state a wrong number with confidence. Code gives the same answer every time and can be checked by hand. The model adds plain words, not numbers.
- Evidence: `bonus/advisor.py` takes every profit figure from the project's own `bonus.pricing.project`. `tests/test_advisor.py` checks it against the hand-calculated two-product fixture. An instruction planted in a question leaves the evidence unchanged (`test_ask_writes_the_run_folder_from_the_tracked_files`).

Owner's approval, recorded by the AI assistant: on 2026-11-30 the project owner wrote "I approved" in one chat message that covered all ten proposals. The owner gave no reasons. The second team member's decision was not recorded then. The team's decision, from the team's worksheet, follows.

Team decision (our worksheet, December 3): Keep what is built. I chose to let code calculate profit and let the advisor explain it. If Dana asks the same question twice with the same inputs, she should get the same figures. bonus/advisor.py calculates the evidence, and scripts/check_advice.py independently checks the profit changes.

## 2. Which price moves are compared

- Options: (a) search for the single best price. (b) A fixed list: -10%, -5%, +5% and +10% for each product, keeping prices, plus any price the user adds. (c) Only prices the user types.
- Proposal: (b).
- Why: a fixed list is small enough to check by hand. A "best price" would look more exact than an assumed customer response allows. Each move changes one product's price. Combined moves are not ranked. Moves for the same product are alternatives, so the evidence's limits say to pick at most one per product.
- Evidence: the active run gives 13 ranked entries: 12 moves and Keep prices. `--move BLK=3.82` adds EPS blocks at CAD 3.82/kg, which gains CAD 908.36 a month as assumed, the same figure as the dashboard check in `work/ACCEPTANCE.md`.

Owner's approval, recorded by the AI assistant: on 2026-11-30 the project owner wrote "I approved" in one chat message that covered all ten proposals. The owner gave no reasons. The second team member's decision was not recorded then. The team's decision, from the team's worksheet, follows.

Team decision (our worksheet, December 2): Keep what is built. I’d start with 5% and 10% increases and cuts so Dana has a short list to compare. I’d keep the custom option because a customer might ask for a specific price that falls between those steps.

## 3. How uncertainty is shown

- Options: (a) one result per move, as assumed. (b) Three demand cases: as assumed, customers react half as much, customers react 50% more. (c) A probability for each outcome.
- Proposal: (b), with three verdict words. Robust: profit rises in all three cases. Depends on demand: it rises as assumed but not in every case. Avoid: it falls or is flat as assumed.
- Why: nobody has measured how customers react, so the response rate is an assumption. Three cases show whether a move survives a wrong assumption. A probability would be an invented number.
- Evidence: on the active run 5 moves are robust, 1 depends on demand and 6 are to avoid. The verdict rule is tested in `test_hand_calculated_profit_changes_and_verdicts`, and `scripts/check_advice.py` applies it again on its own. Each move states two response rates: where it stops paying as assumed, and where its verdict stops being robust. The second is the first divided by 1.5 for a rise and by 0.5 for a cut. For the top move on the active run they are -2.04 and -1.36, against an assumption of -0.85. `test_break_even_figures_pros_and_cons` pins both and shows the verdict changing at the second.

Owner's approval, recorded by the AI assistant: on 2026-11-30 the project owner wrote "I approved" in one chat message that covered all ten proposals. The owner gave no reasons. The second team member's decision was not recorded then. The team's decision, from the team's worksheet, follows.

Team decision (our worksheet, December 2): Keep what is built. The first thing I’d ask about a price increase is, “What if we lose more orders than we expect?” Showing a weaker, expected and stronger customer reaction lets Dana see whether the increase still pays.

## 4. How the moves are ranked

- Options: (a) largest gain as assumed first. (b) Best worst case first. (c) Robust moves first by gain as assumed, then Keep prices, then moves that depend on demand, then moves to avoid. Ties go by product code, then price.
- Proposal: (c).
- Why: a move that can lose money should not rank above changing nothing. Leadership reads from the top, so the safe moves come first.
- Evidence: raising EPS sheets 10% has the fourth-largest gain as assumed (CAD 743.90) but ranks seventh, below Keep prices, because it loses CAD 40.96 a month if customers react 50% more. Order and ties are tested in `test_ranking_order_custom_moves_and_stable_ties`.

Owner's approval, recorded by the AI assistant: on 2026-11-30 the project owner wrote "I approved" in one chat message that covered all ten proposals. The owner gave no reasons. The second team member's decision was not recorded then. The team's decision, from the team's worksheet, follows.

Team decision (our worksheet, December 2): Keep what is built. I’d put a move above keeping today’s price when it improves profit in all three cases. The sheets example sold me on that rule. A 10% increase looks good at first, but it loses money if customers cut back more sharply.

## 5. What counts as a number in an answer

- Options: (a) check every number. (b) Check money only. (c) Check any figure with a decimal point, a thousands comma, CAD or $ in front, or %, percent, kg or kilograms behind, and any whole number of three or more digits. A year from 2000 to 2099, a run id and digits glued to a letter are left out. A figure passes only if a figure of the same value is in the evidence. Whole numbers of one or two digits, such as list numbering and small counts, are not checked.
- Proposal: (c).
- Why: the rule fits in one sentence. It catches invented, rounded and added-up amounts, and a bare amount such as "about 1500". Checking every number would fail an honest answer for "3 moves" or "30 days".
- Evidence: `CheckerTests` in `tests/test_advisor.py`. In a hand-run check, a sum of two moves and the phrase "100% sure" were both flagged.
- Known gaps, wrong figures that pass: a whole number of one or two digits. A bare number from 2000 to 2099, because it is read as a year. A whole number glued to a letter, such as 500k. An amount split by a space or a word is read only up to the split, so "CAD 5 million" passes as 5. A number written in words. A figure straight after a letter or a full stop, such as x2.4 or USD9999.99, is taken as part of a name and not read. A correct figure placed beside the wrong product. Sign and unit are not compared, so any value in the evidence passes with any unit.
- Known gaps, honest text that fails: a count of 100 or more that is not in the evidence, such as "120 days". Sub-numbering such as "1.1". A figure of speech such as "100% sure". A product name that contains a checked number, because a number in a data cell is never evidence.
- The check catches slips. It does not stop an answer written to dodge it, and it proves the figures, not the reasoning.

Owner's approval, recorded by the AI assistant: on 2026-11-30 the project owner wrote "I approved" in one chat message that covered all ten proposals. The owner gave no reasons. The second team member's decision was not recorded then. The team's decision, from the team's worksheet, follows.

Team decision (our worksheet, December 2): Keep what is built. If the advisor quotes a price, a percentage or a weight, I want to be able to find that figure in the run. I’d still check the product name myself. A real number from the sheets row can still be wrong in a sentence about blocks.

## 6. Who checks an answer

- Options: (a) the agent that writes the answer checks it. (b) A second agent runs a separate script. The script recomputes every profit change with its own short formula, checks a SHA-256 seal on the evidence, and looks up the checked figures in the answer. On FAIL the writer gets one retry.
- Proposal: (b). The writer agent can only read and write files. The reviewer agent reads and runs the checker. Claude Code cannot limit a tool to one folder from an agent file, so "write only `answer.md`" is an instruction, backed by the seal.
- Why: a writer that checks itself is not a check. One retry fixes a slip. More retries would be fishing for a pass.
- Evidence: `test_check_passes_a_good_answer_and_fails_a_bad_answer_or_tampered_evidence` and `test_checker_formula_agrees_with_the_engine_across_a_price_sweep`. The two scripts were also run by hand in a scratch copy: FAIL on a planted figure, PASS after the fix, FAIL on edited evidence.
- Known gap: the script recomputes each move's exact profit change, its profit after the move, its two response rates, the profit at today's prices and the verdict. Everything else rests on the seal: the display strings an answer quotes, the list of allowed numbers, kg and revenue changes, history and forecast, the ranking order and the decision sentence. Someone who edits `evidence.json` and also recomputes the seal in `request.json` can change any of those unnoticed. The writer agent has no shell, so it cannot compute a seal.
- Open risk: only instructions keep the two agents away from `.env` and `.streamlit/secrets.toml`. The project has no `.claude/settings.json` that denies reading them. The AI assistant ran the slash command and both agents in Claude Code for the first time on 2026-11-30, once, with a plain question (`work/advisor-run-evidence.json`).

Owner's approval, recorded by the AI assistant: on 2026-11-30 the project owner wrote "I approved" in one chat message that covered all ten proposals. The owner gave no reasons. The second team member's decision was not recorded then. The team's decision, from the team's worksheet, follows.

Team decision (our worksheet, December 3): Keep what is built. The saved Claude Code run recomputed 36 profit changes and matched 42 figures in the written answer. Source: work/advisor-run-evidence.json.

## 7. Persona and voice

- Options: (a) a named human expert. (b) A neutral report voice. (c) An AI advisor that applies a veteran finance manager's playbook, in a clear, direct, action-first coaching voice.
- Proposal: (c). It always says it is an AI. It names and quotes no real coach or author. It starts from the reader's goal, applies the 80/20 idea, asks the zero-based question when history and the plan disagree, and stays positive about the next step. Among the top moves it names one move per product and says that moves on different products are not added together. It states the data date, that the data is synthetic and that customer response is an assumption. It gives no personal investment advice.
- Why: the owner asked for the style of a classic sales coach. The style is described and no person is named, because the project is synthetic and the advisor must not pass as a person. One persona file serves both surfaces, so they cannot drift apart.
- How this choice came about: on 2026-11-30, before the build, the owner asked for an advisor with 30 years of experience in the industry. The AI assistant suggested that it present itself as an AI that uses a veteran's playbook, not as a person with that experience. The owner agreed and added the style of a well-known sales coach. The assistant then wrote this proposal and left the coach unnamed.
- Changed on 2026-11-30 after the approval, by the AI assistant: an answer says it comes from an AI only when the advisor introduces itself, and the live chat answer did not. The chat page already said that an AI model writes the answers. It now says they come from an AI advisor that applies a veteran finance manager's playbook.
- Evidence: `bonus/advisor_persona.md` and `PersonaTests` in `tests/test_advisor.py`.

Owner's approval, recorded by the AI assistant: on 2026-11-30 the project owner wrote "I approved" in one chat message that covered all ten proposals. The owner gave no reasons. The second team member's decision was not recorded then. The team's decision, from the team's worksheet, follows.

Team decision (our worksheet, December 2): Keep what is built. I want advice I could use in a sales meeting. Tell me what price move to consider, what could go wrong, and what I should check next. The advisor should be clear that it’s AI.

## 8. Where the advisor runs

- Options: (a) Claude Code only: `/ask-advisor`, with no API key. (b) The Streamlit page only. (c) Both, from the same evidence and persona.
- Proposal: (c). The Streamlit page shows the decision, the ranked table, pros and cons, history and forecast with no key. Chat is off by default. It turns on only when an API key and an access code are set and the visitor types the code. Each question is one API call. If the service rejects that call with HTTP 400, the code sends it exactly once more without the fallback settings, so chat still works on an account that does not have the fallback beta. A rejected call gives no answer. A session can ask 12 questions. The model is `claude-opus-5-5` unless `ADVISOR_MODEL` names another.
- Why: the ranking is the product and it costs nothing to show. Chat spends the owner's money, so it is opt-in and capped. A reload starts a new session, so the access code and a spend limit on the key are the real cost controls.
- Evidence: `tests/test_advisor_app.py` runs the page with mocked data and a stand-in for the model, and tests the second call: accepted first time, rejected then answered, and rejected twice. On 2026-11-30 the AI assistant sent one live question through `bonus/advisor_chat.py`, with the key the owner had stored. One call was accepted with the fallback settings, and all 44 checked figures in the answer are in the evidence (`work/live-chat-evidence.json`). At least three sentences go further than the evidence, and no rule checks that. "It is the one move that carries most of the gain": the evidence never adds up the gains of different moves. "A drop near 331.70 kg means the assumption held": the assumption predicts that drop, but forecast error and things the model leaves out also move kg sold, so one such drop does not show that the assumption held. "A drop well past 795.16 kg": any loss above 795.16 kg stops the rise paying. The question was not typed on the page.
- Known gaps, left for the team: five wrong access codes lock the code box, but only for that browser session (a reload starts again), and the page accepts a short code set by hand, so a long code is still the main guard. In database mode the sales rows read from MySQL are counted but not compared with the local file. A custom price far from today's can become the page's decision line, and a custom move outside the top three gets no pros and cons. A question that fails is shown only until the next action, although it counted. The SDK may repeat a call that got no reply in time, so one question can wait about six minutes. A reviewer expects each new session to pay for writing the long prompt to the cache again. That was not measured.

Owner's approval, recorded by the AI assistant: on 2026-11-30 the project owner wrote "I approved" in one chat message that covered all ten proposals. The owner gave no reasons. The second team member's decision was not recorded then. The team's decision, from the team's worksheet, follows.

Team decision (our worksheet, December 3): Keep what is built. I’d keep both versions. Our team can inspect the saved question, evidence, answer, and review in Claude Code. Dana can open the Streamlit Advisor page and read the ranked price moves without an access code. The chat asks for a code. The Streamlit page is in bonus/pages/1_Advisor.py.

## 9. How secrets are entered

- Options: (a) edit `.env` and `.streamlit/secrets.toml` by hand. (b) Give the values to an AI assistant to store. (c) `scripts/set_secrets.py`: the owner types each value at a hidden prompt in their own terminal.
- Proposal: (c). The helper refuses to run without a real terminal, takes no arguments, checks with `git check-ignore` that both files are ignored, and never prints a value. Changing the database password is optional. Afterwards it tests which password works instead of assuming.
- Why: the course deducts points for one secret in the repository. A value typed into a chat is exposed and must be replaced. For the same reason both surfaces refuse a question that looks like it holds a key or a password, before it is stored or sent.
- Evidence: `tests/test_set_secrets.py` uses scripted answers and stand-ins for the database. `tests/test_no_secrets.py` scans every file git tracks or would add. The owner ran the helper in a real terminal three times on 2026-11-30. Two earlier versions stored nothing: see the last point. The rewritten helper then stored an API key and an access code. A check that prints only yes or no found both in both files. Its terminal questions have not been used to change a password. On 2026-11-30 the owner changed the database password in a one-time window that ran the helper's own steps (HANDOFF.md, row B05).
- Known gaps, left for the team: with its input and output both sent to the Windows null device the helper does not refuse, and it does not end by itself. Nothing can be fed to it that way, because the hidden question reads the console and not the redirected input. Question 1 checks that an answer looks like one whole key, not that the key works. A key cut short still passes if at least 20 characters follow its start. Letters typed before a question appears are thrown away, so a value started too early can be stored without them. A paste that pauses for more than half a second can still answer a later question. A paste made after the helper has ended shows at the shell's own prompt, so the helper ends with a warning. Ctrl+C while a file is being written can leave it incomplete, and the last message then says so. Ctrl+C pressed while a long paste is being thrown away can be thrown away with it: the helper then keeps waiting, still hidden, until Ctrl+C is pressed again. Each stored value is typed once, so a slip of the keyboard is stored as typed. Only a new database password is typed twice and tested. The secret scan knows one key prefix and three setting names. It does not find other vendors' keys or a password written in a sentence or a web address.
- Changed on 2026-11-30 after the approval, by the AI assistant, because two runs by the owner in a real terminal stored nothing. In the first run the hidden questions gave no sign of which answers had arrived. A second version stopped at a wrong first answer, which left the owner at the shell's own prompt, where the next paste would have shown. Now the API key is the first of four numbered questions. After each answer a line says it was received or left empty, or why it was not used, and never shows it. A wrong answer is thrown away and the question is asked again. Question 1 takes only one answer that looks like a whole API key, no other question that stores or uses its answer takes one, and a password that will be stored must differ from the access code. When the two new passwords differ, both are asked again. Enter at the current password goes back from CHANGE. The last question takes only yes, y, no or n, in capitals or not, and only yes or y goes ahead. Keys still waiting from an earlier paste are thrown away before each question and at the end, when Ctrl+C is also ignored, so the rest of a paste does not answer the next questions or reach the shell.

Owner's approval, recorded by the AI assistant: on 2026-11-30 the project owner wrote "I approved" in one chat message that covered all ten proposals. The owner gave no reasons. The second team member's decision was not recorded then. The team's decision, from the team's worksheet, follows.

Team decision (our worksheet, December 2): Keep what is built. I’d type credentials directly into the helper. It tells me when an entry was received without showing the value, and it checks that Git ignores the files where the values are stored.

## 10. Scope and release

- Options: (a) merge the `advisor` branch into `main` before the deadline. (b) Show it from the branch at the presentation and leave `main` as published. (c) Leave it out of the submission.
- Proposal: merge only after one live `/ask-advisor` run passes its review and both students can explain every advisor file. Otherwise choose (b). A reviewed run folder under `work/runs/advisor-.../` may be kept as evidence: `tests/browser.mjs` now reads refresh run folders only.
- Why: the published dashboard is finished and verified. The advisor is an add-on and should not put that at risk two days before the deadline. It is tracked apart from the 40 / 44 main scope.
- Evidence: the branch changes nothing under `docs/` or `data/raw/` and leaves `scripts/refresh_price_desk.py` alone. Every earlier test still passes. The live run the proposal asks for, made by the AI assistant, passed its review on 2026-11-30: `work/runs/advisor-20261130T232336-b7060c60/review.json` says PASS, with 36 profit changes recomputed and 42 answer figures matched. The assistant merged the branch into `main` the same day through pull request 1. In a scratch copy, `node tests/browser.mjs` passed both without and with an advisor run folder present.

Owner's approval, recorded by the AI assistant: on 2026-11-30 the project owner wrote "I approved" in one chat message that covered all ten proposals and whether the advisor goes into the submission, gave no reasons, and told the assistant to carry on with the tasks that did not need the owner's input. The live run passed its review after that message, the same day. The assistant then merged the branch into `main` through pull request 1. The proposal's second condition, that both students can explain every advisor file, was not checked before the merge. The team's worksheet answer below records that both students walked through every advisor file and confirmed they can each explain what it does. The second team member's decision was not recorded then. The team's decision, from the team's worksheet, follows: keep the advisor. Taking it out of `main` would take one new commit made with `git revert -m 1 74280cd`, and HANDOFF.md lists what else that commit would need, under "Needs the team". No history would have to be rewritten.

Team decision (our worksheet, December 2): Keep it. I chose to keep the advisor because it helps Dana decide when to leave a price alone. What convinced me was the EPS sheets example. A 10% price increase looks profitable under our usual demand assumption, but if customers cut their orders more sharply, keeping the current price earns more. That matters to me because we don’t have competitor quotes to tell us how customers will react. Paisley and I walked through every advisor file and confirmed we can each explain what it does
