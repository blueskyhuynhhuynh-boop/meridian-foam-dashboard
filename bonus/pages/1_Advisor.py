"""Advisor page of the synthetic Price Desk: the ranked price moves first, then an optional chat."""
from datetime import datetime, timezone
from pathlib import Path
import sys
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
for folder in (ROOT/"scripts", ROOT):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
import ask_advisor
from bonus import advisor_chat, mysql_store
from bonus.advisor import CASES, build_evidence, seal, unsupported_numbers


def secrets():
    """Streamlit secrets as a plain dict, or an empty one when there is no secrets file."""
    try:
        return dict(st.secrets)
    except (FileNotFoundError, st.errors.StreamlitSecretNotFoundError):
        return {}


@st.cache_data(ttl=60, show_spinner=False)
def fetch_cached():
    """The dashboard payload, its sales rows and the MySQL row count, or the verified local files and None."""
    try:
        settings = mysql_store.config(secrets())
        data, count = mysql_store.load_dashboard(settings)       # exactly as bonus/app.py reads it
        return data, mysql_store.load_sales(settings), count
    except Exception:
        return (*ask_advisor.load_local(), None)                 # the same loader as scripts/ask_advisor.py


def reply(turn):
    """One answer, and a warning that lists every checked figure in it that the evidence does not hold."""
    st.markdown(turn["answer"].replace("$", "\\$"))              # a bare dollar sign would start a formula
    if turn["unsupported"]:
        st.warning("Check before you rely on this answer. These figures are not in the evidence: "
                   + ", ".join(turn["unsupported"]))


def count_wrong(chat):
    """Count each newly typed access code that does not match. After WRONG_LIMIT of them the box locks for the session."""
    typed = st.session_state.get("advisor-code")
    if typed and not advisor_chat.unlocked(chat, typed):
        st.session_state["advisor-wrong"] = st.session_state.get("advisor-wrong", 0) + 1


def converse(chat, entered, evidence):
    """The chat: the earlier turns, then at most one new question, one answer and the number check on that answer.

    An answer is added to the session's list before anything is drawn. If the visitor acts while a call is
    running, Streamlit abandons that run, and the answer still appears the next time the page is drawn.
    """
    state, stamp = st.session_state, seal(evidence)
    if state.get("advisor-seal") != stamp:                       # other evidence: earlier answers quoted other figures
        state["advisor-seal"], state["advisor-turns"] = stamp, []
    asked, turns = state.setdefault("advisor-asked", 0), state["advisor-turns"]
    full = asked >= advisor_chat.QUESTION_CAP
    question = st.chat_input(f"Ask about the price moves (up to {advisor_chat.QUESTION_LIMIT} characters)",
                             max_chars=advisor_chat.QUESTION_LIMIT, disabled=full)
    question = "" if full else (question or "").strip()
    if question and not advisor_chat.take_slot(advisor_chat.DAILY, datetime.now(timezone.utc).date().isoformat()):
        st.warning(f"The advisor has answered its {advisor_chat.DAILY_CAP} questions for today, for everyone. "
                   "Try again tomorrow.")
        question = ""                                            # nothing is sent, and the session's count stays
    if question:
        asked = state["advisor-asked"] = asked + 1               # counted before the call, so a failed call counts too
    st.caption(f"Each question uses a paid API key: one answer from Claude. {advisor_chat.QUESTION_CAP-asked} of "
               f"{advisor_chat.QUESTION_CAP} questions left in this session, and a question that fails still counts. "
               "Wait for each answer before you ask again. The answers come from an AI advisor that applies a veteran finance manager's playbook. Amounts, prices, kg, "
               "percentages and whole numbers of three or more digits in them are checked against the evidence on "
               "this page; smaller whole numbers and years are not. The chat starts again when the custom move changes.")
    for turn in turns:
        with st.chat_message("user"):
            st.text(turn["question"])                            # plain text: a question is data, never an instruction
        with st.chat_message("assistant"):
            reply(turn)
    if question:
        with st.chat_message("user"):
            st.text(question)
        with st.chat_message("assistant"):
            with st.spinner("The advisor is reading the evidence. This can take a few minutes."):
                answer, problem = advisor_chat.ask(chat, entered, evidence,
                                                   [(turn["question"], turn["answer"]) for turn in turns], question)
                if answer:                                       # checked and kept before anything is drawn
                    new = {"question": question, "answer": answer, "unsupported": unsupported_numbers(answer, evidence)}
                    turns.append(new)
            if answer:
                reply(new)
            else:
                st.warning(problem)
    if asked >= advisor_chat.QUESTION_CAP:                       # said in words: a greyed-out box alone is easy to miss
        st.info(f"This session has used its {advisor_chat.QUESTION_CAP} questions.")


st.set_page_config(page_title="Price Desk advisor", layout="wide")
st.title("Price Desk advisor")
try:
    data, rows, count = fetch_cached()
    standard = build_evidence(data, rows)                        # the fixed price steps and keep prices
except Exception:
    st.error("The active synthetic export could not be verified against its run log and raw file, so no advice "
             "is shown. Run the refresh again.")
    st.stop()
if count is None:
    st.warning("Showing the local file. The class database is not connected.")
else:
    st.info(f"Showing the class database (MySQL): {count:,} synthetic sales rows.")

top = st.container()                                             # the decision and the table go here, above the custom move
names = {product["code"]: product["name"] for product in standard["products"]}
cols = st.columns(3, vertical_alignment="bottom")
active = cols[0].checkbox("Add one custom move", key="advisor-on")
code = cols[1].selectbox("Product", list(names), format_func=names.get, disabled=not active, key="advisor-product")
price = cols[2].number_input("New price CAD/kg", min_value=0.01, step=0.01, format="%.2f", value=None,
                             placeholder="Type a price", disabled=not active, key="advisor-price")
evidence = standard
if active and code and price:
    try:
        evidence = build_evidence(data, rows, [(code, f"{price:.2f}")])
    except ValueError as error:                                  # for example the current price typed again
        st.warning(str(error))
mine = next((move for move in evidence["moves"] if move["custom"]), None)
if mine:
    st.caption(f"Your move is ranked {mine['rank']} of {len(evidence['moves'])}: {mine['label']}. "
               f"Verdict: {mine['verdict']}.")

meta = evidence["meta"]
with top:
    st.subheader("Decision")
    st.success(evidence["decision"])
    st.caption(f"Sales through {meta['dataDate']['display']}. Forecast for {meta['forecastMonth']['display']}. "
               "The data is synthetic and customer response is an assumption, not a measurement.")
    st.subheader("Ranked price moves")
    # The rank is the table's index and is written as text, because st.table hides a plain 1, 2, 3 index.
    st.table(pd.DataFrame([
        {"Rank": str(move["rank"]), "Move": move["label"], "Verdict": move["verdict"].capitalize(),
         **{f"Monthly profit change: {label}": move["cases"][key]["profitChange"]["display"] for key, label, _ in CASES}}
        for move in evidence["moves"]]).set_index("Rank"))
    st.caption("Robust: profit rises in all three demand cases. Depends on demand: it rises as assumed but not in "
               "every case. Avoid: it falls or is flat as assumed. Keep prices is the reference. " + meta["responseRate"]
               + (f" Keeping prices gives an operating profit of {evidence['baseline']['profit']['display']} a month."
                  if evidence["baseline"] else ""))

st.subheader("Pros and cons of the top three")
for column, move in zip(st.columns(3), evidence["moves"][:3]):
    with column:
        st.markdown(f"**{move['rank']}. {move['label']}** ({move['verdict']})")
        for title, lines in (("Pros", move["pros"]), ("Cons", move["cons"])):
            st.markdown(f"**{title}**\n\n" + "\n".join("- " + line for line in lines or ["None."]))
        st.caption((move["breakEven"]["text"] + " " if move["breakEven"] else "")
                   + "What would change this: " + move["whatWouldChange"])

st.subheader("What happened and what is expected")
st.markdown("\n".join("- " + line for line in [product["text"] for product in evidence["history"]["products"]]
                      + [evidence["forecast"]["text"]]))
if evidence["notEnoughData"]:
    st.warning("Not enough data:\n\n" + "\n".join("- " + gap for gap in evidence["notEnoughData"]))
st.caption("Limits: " + " ".join(evidence["limits"]))

st.subheader("Ask the advisor")
with st.expander("Evidence: every figure an answer may quote"):
    st.json(evidence, expanded=False)
try:
    chat = advisor_chat.settings(secrets())
except Exception:                                                # for example a settings file that is not saved as UTF-8
    chat = dict.fromkeys(advisor_chat.NAMES, "")
    st.warning("The chat settings could not be read, so chat is off. Save .env and .streamlit/secrets.toml as UTF-8.")
if not advisor_chat.configured(chat):
    st.info("Chat is off. The ranking above needs no API key. Chat turns on when the app owner sets an API key "
            "and an access code.")
else:
    locked = st.session_state.get("advisor-wrong", 0) >= advisor_chat.WRONG_LIMIT
    entered = st.text_input("Access code", type="password", key="advisor-code", disabled=locked,
                            on_change=count_wrong, args=(chat,))
    if locked:                                                   # checked first: not even the right code opens it now
        st.info(f"Chat is locked in this browser session after {advisor_chat.WRONG_LIMIT} wrong access codes.")
    elif advisor_chat.unlocked(chat, entered):
        converse(chat, entered, evidence)
    else:
        st.info("Chat is off until you enter the access code. The ranking above needs no API key."
                + (" That code does not match." if entered else ""))
