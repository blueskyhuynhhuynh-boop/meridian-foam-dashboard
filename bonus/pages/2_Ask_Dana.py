"""Ask Dana: a chat about this project's synthetic data. Code computes every figure, and the model only explains.

It shares the Advisor page's settings, access code, wrong-code count, question count and daily limit.
"""
from datetime import datetime, timezone
from pathlib import Path
import sys
import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
for folder in (ROOT/"scripts", ROOT):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
import ask_advisor
from bonus import advisor_chat, dana, mysql_store
from bonus.advisor import seal, unsupported_numbers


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
    """Count each newly typed access code that does not match, together with the Advisor page's count."""
    typed = st.session_state.get("dana-code")
    if typed and not advisor_chat.unlocked(chat, typed):
        st.session_state["advisor-wrong"] = st.session_state.get("advisor-wrong", 0) + 1


def converse(chat, entered, evidence):
    """The chat: the earlier turns, then at most one new question, one answer and the number check on that answer."""
    state, stamp = st.session_state, seal(evidence)
    if state.get("dana-seal") != stamp:                          # other evidence: earlier answers quoted other figures
        state["dana-seal"], state["dana-turns"] = stamp, []
    asked, turns = state.setdefault("advisor-asked", 0), state["dana-turns"]
    full = asked >= advisor_chat.QUESTION_CAP
    question = st.chat_input(f"Ask Dana about this project's data (up to {advisor_chat.QUESTION_LIMIT} characters)",
                             max_chars=advisor_chat.QUESTION_LIMIT, disabled=full)
    question = "" if full else (question or "").strip()
    if question and not advisor_chat.take_slot(advisor_chat.DAILY, datetime.now(timezone.utc).date().isoformat()):
        st.warning(f"The advisor has answered its {advisor_chat.DAILY_CAP} questions for today, for everyone. "
                   "Try again tomorrow.")
        question = ""                                            # nothing is sent, and the session's count stays
    if question:
        asked = state["advisor-asked"] = asked + 1               # counted before the call, so a failed call counts too
    st.caption(f"Each question uses a paid API key: one answer from Claude. {advisor_chat.QUESTION_CAP-asked} of "
               f"{advisor_chat.QUESTION_CAP} questions left in this session, counting the Advisor page, and a question "
               "that fails still counts. Wait for each answer before you ask again. Amounts, prices, kg, percentages and "
               "whole numbers of three or more digits in Dana's answers are checked against the evidence on this page; "
               "smaller whole numbers and years are not.")
    for turn in turns:
        with st.chat_message("user"):
            st.text(turn["question"])                            # plain text: a question is data, never an instruction
        with st.chat_message("assistant"):
            reply(turn)
    if question:
        with st.chat_message("user"):
            st.text(question)
        with st.chat_message("assistant"):
            with st.spinner("Dana is reading the project data. This can take a minute or two."):
                answer, problem = advisor_chat.ask(chat, entered, evidence,
                                                   [(turn["question"], turn["answer"]) for turn in turns], question,
                                                   persona=dana.PERSONA)
                if answer:                                       # checked and kept before anything is drawn
                    new = {"question": question, "answer": answer, "unsupported": unsupported_numbers(answer, evidence)}
                    turns.append(new)
            if answer:
                reply(new)
            else:
                st.warning(problem)
    if asked >= advisor_chat.QUESTION_CAP:                       # said in words: a greyed-out box alone is easy to miss
        st.info(f"This session has used its {advisor_chat.QUESTION_CAP} questions.")


st.set_page_config(page_title="Ask Dana", layout="wide")
st.title("Ask Dana")
try:
    data, rows, count = fetch_cached()
    evidence = dana.build_dana_evidence(data, rows)
except Exception:
    st.error("The active synthetic export could not be verified against its run log and raw file, so Dana has no data "
             "to answer from. Run the refresh again.")
    st.stop()
if count is None:
    st.warning("Showing the local file. The class database is not connected.")
else:
    st.info(f"Showing the class database (MySQL): {count:,} synthetic sales rows.")
meta = evidence["meta"]
st.markdown("Dana is an AI assistant that speaks as the sales manager in this synthetic class project. She answers only "
            f"from this project's data: {meta['salesRows']['display']} cleaned sales rows from "
            f"{meta['firstMonth']['display']} to {meta['dataDate']['display']}, the products' prices and costs, the "
            f"forecast for {meta['forecastMonth']['display']} and the dashboard's five tested price scenarios. When a "
            "question goes beyond that data, she says she needs to check with manager Loc.")
st.caption("For example: Which product earned the most in 2025? Who was the biggest customer for EPS sheets in the last "
           "12 months? What happens to profit if blocks go up 25 cents a kilo?")
with st.expander("Evidence: every figure Dana may quote"):
    st.json(evidence, expanded=False)
try:
    chat = advisor_chat.settings(secrets())
except Exception:                                                # for example a settings file that is not saved as UTF-8
    chat = dict.fromkeys(advisor_chat.NAMES, "")
    st.warning("The chat settings could not be read, so chat is off. Save .env and .streamlit/secrets.toml as UTF-8.")
if not advisor_chat.configured(chat):
    st.info("Chat is off. Chat turns on when the app owner sets an API key and an access code.")
else:
    locked = st.session_state.get("advisor-wrong", 0) >= advisor_chat.WRONG_LIMIT
    entered = st.text_input("Access code", type="password", key="dana-code", disabled=locked,
                            on_change=count_wrong, args=(chat,))
    if locked:                                                   # checked first: not even the right code opens it now
        st.info(f"Chat is locked in this browser session after {advisor_chat.WRONG_LIMIT} wrong access codes.")
    elif advisor_chat.unlocked(chat, entered):
        converse(chat, entered, evidence)
    else:
        st.info("Chat is off until you enter the access code." + (" That code does not match." if entered else ""))
