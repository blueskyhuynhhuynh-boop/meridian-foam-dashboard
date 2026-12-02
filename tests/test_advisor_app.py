"""Advisor page, chat request, access gate and MySQL sales read, with every outside service replaced by a fake.

No test needs an API key, a database, the network or the anthropic package. The key and the access code are made up
on each run.
"""
from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import Decimal
import hmac
import json
import os
from pathlib import Path
from secrets import token_hex
import sys
from tempfile import TemporaryDirectory
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts"))
import ask_advisor
from bonus import advisor_chat, mysql_store
from bonus.advisor import build_evidence

PAGE = str(ROOT/"bonus/pages/1_Advisor.py")
PAYLOAD, ROWS = ask_advisor.load_local()                         # the tracked synthetic export and its cleaned sales rows
EVIDENCE = build_evidence(PAYLOAD, ROWS)
SYSTEM = advisor_chat.system_prompt(EVIDENCE)
KEY, CODE = token_hex(16), token_hex(8)                          # random stand-ins: no secret is written in this file
CHAT = {"key": KEY, "code": CODE, "model": ""}
OFF = {"key": "", "code": "", "model": ""}
LOCAL = "Showing the local file. The class database is not connected."
QUESTION = "Which price move first?"


class Status(Exception):
    """Stands in for anthropic.APIStatusError, the SDK's error for any refused request."""
    status_code = 500


class Authentication(Status):
    status_code = 401


class RateLimit(Status):
    status_code = 429


class BadRequest(Status):
    """Stands in for anthropic.BadRequestError: the service rejected the request and wrote no answer."""
    status_code = 400


class NotFound(Status):
    """Stands in for anthropic.NotFoundError, for example a model name the service does not know."""
    status_code = 404


class Connection(Exception):
    """Stands in for anthropic.APIConnectionError."""


class Timeout(Connection):
    """Stands in for anthropic.APITimeoutError, which the SDK defines as one kind of connection error."""


def fake_sdk(response=None, error=None):
    """An object shaped like the anthropic package: Anthropic(...).beta.messages.create(...) answers or raises.

    Anthropic(...).messages.create(...) is `plain`, the call without the fallback. It gives the same answer.
    """
    create, plain = Mock(return_value=response, side_effect=error), Mock(return_value=response)
    client = SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(create=create)),
                             messages=SimpleNamespace(create=plain))
    return SimpleNamespace(Anthropic=Mock(return_value=client), create=create, plain=plain,
                           AuthenticationError=Authentication, RateLimitError=RateLimit, BadRequestError=BadRequest,
                           APIStatusError=Status, APITimeoutError=Timeout, APIConnectionError=Connection)


@contextmanager
def installed(package):
    """Make `import anthropic` find this stand-in, or fail when it is None, then put back whatever was there."""
    absent = object()
    before = sys.modules.get("anthropic", absent)
    sys.modules["anthropic"] = package
    try:
        yield package
    finally:
        if before is absent:
            del sys.modules["anthropic"]
        else:
            sys.modules["anthropic"] = before


def reply(text, stop="end_turn"):
    """A response as the SDK returns it: a thinking block, then the text in two blocks around a fallback marker."""
    half = len(text)//2
    return SimpleNamespace(stop_reason=stop, content=[
        SimpleNamespace(type="thinking", thinking="", text="hidden reasoning"),
        SimpleNamespace(type="text", text=text[:half]), SimpleNamespace(type="fallback"),
        SimpleNamespace(type="text", text=text[half:])])


def ask(sdk, chat=CHAT, entered=CODE, turns=(), question=QUESTION):
    with installed(sdk):
        return advisor_chat.ask(chat, entered, EVIDENCE, list(turns), question)


class ChatTests(unittest.TestCase):
    def test_request_builder_returns_the_exact_keyword_arguments(self):
        # Nothing else is sent: no tools, thinking, temperature, top_p, top_k or tool_choice, and the user speaks last.
        self.assertEqual(advisor_chat.request("Persona, then evidence.", [("First question?", "First answer.")], QUESTION), {
            "model": "claude-opus-5-5",
            "max_tokens": 16000,
            "betas": ["server-side-fallback-2026-07-01"],
            "fallbacks": "default",
            "output_config": {"effort": "medium"},
            "cache_control": {"type": "ephemeral"},
            "system": "Persona, then evidence.",
            "messages": [{"role": "user", "content": "First question?"},
                         {"role": "assistant", "content": "First answer."},
                         {"role": "user", "content": QUESTION}],
        })
        self.assertEqual(advisor_chat.request(SYSTEM, [], QUESTION)["messages"], [{"role": "user", "content": QUESTION}])
        self.assertEqual(advisor_chat.request(SYSTEM, [], QUESTION, "claude-other")["model"], "claude-other")
        # The plain call is the same request without the two fallback settings, and nothing else changes.
        self.assertEqual(advisor_chat.request("Persona, then evidence.", [], QUESTION, fallback=False), {
            "model": "claude-opus-5-5",
            "max_tokens": 16000,
            "output_config": {"effort": "medium"},
            "cache_control": {"type": "ephemeral"},
            "system": "Persona, then evidence.",
            "messages": [{"role": "user", "content": QUESTION}],
        })

    def test_system_prompt_is_the_persona_then_the_evidence_and_never_varies(self):
        persona = (ROOT/"bonus/advisor_persona.md").read_text(encoding="utf-8").strip()
        self.assertEqual(SYSTEM, persona + "\n\n## Evidence document\n\n"
                         + json.dumps(EVIDENCE, sort_keys=True, separators=(",", ":")))
        self.assertNotIn("\r", SYSTEM)                           # the same bytes from a Windows and a Linux checkout
        # Byte-stable for one evidence document, whatever order its keys arrive in, so the cached part can be reused.
        reordered = json.loads(json.dumps(dict(reversed(EVIDENCE.items()))))
        self.assertEqual(list(reordered)[0], "allowedNumbers")
        self.assertEqual(advisor_chat.system_prompt(reordered), SYSTEM)
        self.assertEqual(advisor_chat.system_prompt(build_evidence(PAYLOAD, ROWS)), SYSTEM)
        # The model is shown every figure it may quote, and other evidence gives another prompt.
        for shown in EVIDENCE["allowedNumbers"]:
            self.assertIn(shown, SYSTEM)
        custom = advisor_chat.system_prompt(build_evidence(PAYLOAD, ROWS, [("BLK", "3.82")]))
        self.assertNotEqual(custom, SYSTEM)
        self.assertIn("CAD 908.36", custom)

    def test_settings_read_secrets_then_environment_then_env_file(self):
        try:
            import dotenv                                        # settings() reads .env with python-dotenv
        except ImportError:
            self.skipTest("Install requirements.txt to read the chat settings")
        names = list(advisor_chat.NAMES.values())
        with TemporaryDirectory() as temp, patch.object(advisor_chat, "ROOT", Path(temp)), patch.dict(os.environ):
            for name in names:
                os.environ.pop(name, None)
            self.assertEqual(advisor_chat.settings(), OFF)                     # nothing configured: all three are empty
            self.assertEqual(advisor_chat.settings({"DB_HOST": "elsewhere"}), OFF)
            (Path(temp)/".env").write_text("".join(f"{name}=file{place}\n" for place, name in enumerate(names)), encoding="utf-8")
            self.assertEqual(advisor_chat.settings(), {"key": "file0", "code": "file1", "model": "file2"})
            os.environ[names[0]] = " environment "
            self.assertEqual(advisor_chat.settings()["key"], "environment")    # beats .env, and blanks are trimmed
            both = advisor_chat.settings({names[0]: "secret", names[1]: 2468, names[2]: ""})
            self.assertEqual(both, {"key": "secret", "code": "2468", "model": "file2"})   # an empty secret falls through
        self.assertEqual(names, ["ANTHROPIC_API_KEY", "ADVISOR_ACCESS_CODE", "ADVISOR_MODEL"])

    def test_chat_is_off_without_a_key_a_code_and_the_entered_code(self):
        self.assertTrue(advisor_chat.unlocked(CHAT, CODE))
        self.assertTrue(advisor_chat.unlocked(CHAT, f"  {CODE}\n"))
        closed = ((CHAT, ""), (CHAT, None), (CHAT, CODE[:-1]), (CHAT, CODE+"0"), (CHAT, chr(233)+CODE), (CHAT, CODE.upper()+"g"),
                  (dict(CHAT, key=""), CODE), (dict(CHAT, code=""), CODE), (dict(CHAT, code=""), ""), (OFF, ""))
        for chat, entered in closed:
            with self.subTest(configured=advisor_chat.configured(chat), entered=bool(entered)):
                self.assertFalse(advisor_chat.unlocked(chat, entered))
        self.assertEqual([advisor_chat.configured(chat) for chat in (CHAT, dict(CHAT, key=""), dict(CHAT, code=""), OFF)],
                         [True, False, False, False])
        with patch.object(advisor_chat.hmac, "compare_digest", wraps=hmac.compare_digest) as compare:
            self.assertFalse(advisor_chat.unlocked(CHAT, "a guess"))
        compare.assert_called_once_with(b"a guess", CODE.encode())            # the constant-time comparison decides
        # Without the gate, or with an empty or over-long question, no client is built and nothing is sent.
        sdk = fake_sdk(reply("No call may be made."))
        refused = ((CHAT, "", QUESTION), (CHAT, CODE[::-1]+"x", QUESTION), (OFF, "", QUESTION), (dict(CHAT, key=""), CODE, QUESTION),
                   (CHAT, CODE, "   "), (CHAT, CODE, "x"*(advisor_chat.QUESTION_LIMIT+1)))
        for chat, entered, question in refused:
            answer, problem = ask(sdk, chat, entered, question=question)
            self.assertIsNone(answer)
            self.assertTrue(problem)
        sdk.Anthropic.assert_not_called()
        self.assertEqual((advisor_chat.QUESTION_CAP, advisor_chat.QUESTION_LIMIT, ask_advisor.QUESTION_LIMIT), (12, 500, 500))

    def test_one_question_is_one_call_and_only_text_blocks_are_read(self):
        sdk = fake_sdk(reply("Raise Molded packaging first."))
        turns = [("First question?", "First answer.")]
        self.assertEqual(ask(sdk, turns=turns, question=f"  {QUESTION} "), ("Raise Molded packaging first.", None))
        sdk.Anthropic.assert_called_once_with(api_key=KEY, timeout=advisor_chat.TIMEOUT, max_retries=advisor_chat.RETRIES)
        sdk.create.assert_called_once_with(**advisor_chat.request(SYSTEM, turns, QUESTION))
        sdk.plain.assert_not_called()                            # the fallback call was accepted: one call and no more
        other = fake_sdk(reply("Fine."))
        ask(other, chat=dict(CHAT, model="claude-other"))
        self.assertEqual(other.create.call_args.kwargs["model"], "claude-other")

        class Unreadable:
            def __iter__(self):
                raise AssertionError("the content was read before stop_reason was checked")

        for stop, words in (("refusal", "declined to answer"), ("max_tokens", "cut off")):
            with self.subTest(stop=stop):
                answer, problem = ask(fake_sdk(SimpleNamespace(stop_reason=stop, content=Unreadable())))
                self.assertIsNone(answer)
                self.assertIn(words, problem)
        only_thinking = SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="thinking", thinking="", text="hidden")])
        self.assertEqual(ask(fake_sdk(only_thinking)), (None, "The advisor returned no text. Ask again."))

    def test_a_rejected_call_is_sent_once_more_without_the_fallback(self):
        raw = f"x-api-key: {KEY} Traceback"
        turns = [("First question?", "First answer.")]
        full, plain = (advisor_chat.request(SYSTEM, turns, QUESTION, fallback=wanted) for wanted in (True, False))
        self.assertEqual(set(full) - set(plain), {"betas", "fallbacks"})
        # The service rejects the first call with HTTP 400 and answers the plain one: two calls, one answer.
        sdk = fake_sdk(reply("Raise Molded packaging first."), error=BadRequest(raw))
        self.assertEqual(ask(sdk, turns=turns), ("Raise Molded packaging first.", None))
        sdk.create.assert_called_once_with(**full)
        sdk.plain.assert_called_once_with(**plain)
        # Both rejected: the usual plain message for that error, and never a third call.
        for second, words in ((BadRequest(raw), "(code 400). Ask the app owner"), (RateLimit(raw), "busy"),
                              (Timeout(raw), "took too long")):
            with self.subTest(second=type(second).__name__):
                sdk = fake_sdk(error=BadRequest(raw))
                sdk.plain.side_effect = second
                answer, problem = ask(sdk)
                self.assertIsNone(answer)
                self.assertIn(words, problem)
                for secret in (KEY, CODE, "x-api-key", "Traceback"):
                    self.assertNotIn(secret, problem)
                self.assertEqual((sdk.create.call_count, sdk.plain.call_count), (1, 1))
        # Without the fallback a refusal comes back as a stop reason, which is read like any other reply.
        declined = fake_sdk(SimpleNamespace(stop_reason="refusal", content=[]), error=BadRequest(raw))
        self.assertIn("declined to answer", ask(declined)[1])

    def test_a_question_that_looks_like_a_secret_is_refused_before_any_call(self):
        sdk = fake_sdk(reply("The words alone are fine."))
        key = "sk-" + "ant-" + "made-up"                                 # in two halves, as tests/test_no_secrets.py requires
        for question in (f"Is {key} still valid?", "MY_PASSWORD=made-up, which move first?", "Use api_token = made-up"):
            with self.subTest(question=question):
                self.assertEqual(ask(sdk, question=question), (None, "Do not paste keys or passwords into a question."))
        sdk.Anthropic.assert_not_called()                                # no client is built, so nothing is sent
        self.assertEqual(ask(sdk, question="Is the secret to raise prices?"), ("The words alone are fine.", None))

    def test_errors_become_short_plain_messages_that_show_nothing_raw(self):
        raw = f"x-api-key: {KEY} Traceback"
        cases = ((Authentication(raw), "API key was not accepted"), (RateLimit(raw), "busy"),
                 (Status(raw), "(code 500). Try again later."), (NotFound(raw), "(code 404). Ask the app owner"),
                 (Timeout(raw), "took too long"), (Connection(raw), "could not be reached"),
                 (RuntimeError(raw), "unexpected error"))
        for error, words in cases:
            with self.subTest(error=type(error).__name__):
                sdk = fake_sdk(error=error)
                answer, problem = ask(sdk)
                self.assertIsNone(answer)
                self.assertIn(words, problem)                    # the most specific kind of error names the message
                for secret in (KEY, CODE, "x-api-key", "Traceback"):
                    self.assertNotIn(secret, problem)
                self.assertLess(len(problem), 100)
                sdk.create.assert_called_once()                  # one call: only an HTTP 400 is ever sent once more
                sdk.plain.assert_not_called()
        # Without the anthropic package the page still works and chat says what to install.
        self.assertEqual(ask(None), (None, "Chat needs the anthropic package. Install requirements.txt and start the app again."))

    def test_the_daily_cap_counts_every_session_and_starts_again_each_day(self):
        counter = {"day": None, "count": 0, "lock": threading.Lock()}
        self.assertEqual((advisor_chat.DAILY_CAP, advisor_chat.WRONG_LIMIT), (50, 5))
        self.assertTrue(all([advisor_chat.take_slot(counter, "2026-12-02") for _ in range(advisor_chat.DAILY_CAP)]))
        self.assertFalse(advisor_chat.take_slot(counter, "2026-12-02"))       # the 51st question that day
        self.assertEqual(counter["count"], advisor_chat.DAILY_CAP)
        self.assertTrue(advisor_chat.take_slot(counter, "2026-12-03"))        # a new day starts again
        self.assertEqual((counter["day"], counter["count"]), ("2026-12-03", 1))


class StoreTests(unittest.TestCase):
    def test_mysql_sales_read_only_selects_and_must_match_the_snapshot_count(self):
        rows = [("2025-12-BLK-1", "2025-12", "BLK", "C001", Decimal("1.00"), Decimal("2.00"), Decimal("3.00"), Decimal("4.00"))]
        db, cursor = Mock(), Mock()

        @contextmanager
        def connected(_):
            yield db, cursor

        digest, _ = mysql_store.active_export()
        with patch.object(mysql_store, "connected", connected):
            cursor.fetchone.return_value, cursor.fetchall.return_value = (1,), rows
            self.assertEqual(mysql_store.load_sales({}), rows)
            statements = [call.args for call in cursor.execute.call_args_list]
            self.assertEqual(len(statements), 2)
            for sql, parameters in statements:
                self.assertTrue(sql.startswith("SELECT "))
                self.assertEqual(parameters, (digest,))                       # only the active snapshot
            self.assertIn("ORDER BY sale_id", statements[1][0])
            self.assertEqual(db.mock_calls, [])                               # no commit and nothing else on the connection
            for count, found in (((2,), rows), (None, rows), ((0,), [])):
                cursor.fetchone.return_value, cursor.fetchall.return_value = count, found
                with self.subTest(count=count), self.assertRaises(ValueError):
                    mysql_store.load_sales({})


class PageTests(unittest.TestCase):
    def setUp(self):
        try:
            import streamlit
            from streamlit.testing.v1 import AppTest
        except ImportError:
            self.skipTest("Install requirements.txt to run the Streamlit AppTest")
        streamlit.cache_data.clear()                             # every test loads its own data
        advisor_chat.DAILY.update(day=None, count=0)             # every test starts with the whole day's questions
        self.AppTest = AppTest

    def start(self, chat=OFF, database=False, sdk=None):
        """Run the page once with the settings, MySQL and the SDK replaced.

        Without `database`, MySQL is not configured. Without `sdk`, the anthropic package is not installed.
        """
        if database:
            self.enterContext(patch.object(mysql_store, "config", return_value={}))
            self.enterContext(patch.object(mysql_store, "load_dashboard", return_value=(PAYLOAD, len(ROWS))))
            self.enterContext(patch.object(mysql_store, "load_sales", return_value=sorted(ROWS)))
        else:
            self.enterContext(patch.object(mysql_store, "config", side_effect=ValueError("The five database settings are required.")))
        self.enterContext(patch.object(advisor_chat, "settings", return_value=dict(chat)))
        self.enterContext(installed(sdk))
        app = self.AppTest.from_file(PAGE, default_timeout=45).run()
        self.assertFalse(app.exception)
        return app

    def shown(self, app, skip=()):
        """Every element of the page in reading order, as (kind, text)."""
        return [(element.type, str(getattr(element, "value", ""))) for element in app.main if element.type not in skip]

    def test_page_shows_the_decision_first_with_no_database_key_package_or_network(self):
        app = self.start()
        shown = self.shown(app)
        decision = ("success", EVIDENCE["decision"])
        self.assertIn("is the top-ranked move and it is robust", decision[1])
        # Before the decision: only the title, the banner that names the data source, and the heading.
        self.assertEqual([item for item in shown[:shown.index(decision)] if item[1] not in ("", "None")],
                         [("title", "Price Desk advisor"), ("warning", LOCAL), ("subheader", "Decision")])
        kinds = [kind for kind, _ in shown]
        order = [shown.index(decision), shown.index(("subheader", "Ranked price moves")), kinds.index("table"),
                 kinds.index("checkbox"), shown.index(("subheader", "Pros and cons of the top three")),
                 shown.index(("subheader", "What happened and what is expected")),
                 shown.index(("caption", "Limits: " + " ".join(EVIDENCE["limits"]))),
                 shown.index(("subheader", "Ask the advisor")), kinds.index("json")]
        self.assertEqual(order, sorted(order))
        # The ranked table uses plain labels and the engine's own order and figures.
        table = app.table[0].value
        self.assertEqual((table.index.name, list(table.index)), ("Rank", [str(rank) for rank in range(1, 14)]))
        self.assertFalse(getattr(app.table[0].proto, "hide_index", False))   # the rank column is drawn, not hidden
        self.assertEqual(list(table.columns), ["Move", "Verdict", "Monthly profit change: as assumed",
                                               "Monthly profit change: customers react half as much",
                                               "Monthly profit change: customers react 50% more"])
        self.assertEqual(list(table["Move"]), [move["label"] for move in EVIDENCE["moves"]])
        self.assertEqual(list(table.iloc[0]), ["Raise Molded packaging 10% to CAD 7.15/kg", "Robust",
                                               "+CAD 1,478.42", "+CAD 2,007.48", "+CAD 949.35"])
        self.assertLessEqual(set(table["Verdict"]), {"Robust", "Reference", "Depends on demand", "Avoid"})
        self.assertEqual(table.loc[table["Move"] == "Keep prices", "Verdict"].tolist(), ["Reference"])
        # Pros and cons for the top three, then history and forecast, in the engine's words.
        text = "\n".join(value for kind, value in shown if kind in ("markdown", "caption"))
        for move in EVIDENCE["moves"][:3]:
            self.assertIn(f"**{move['rank']}. {move['label']}** ({move['verdict']})", text)
            for line in move["pros"] + move["cons"] + [move["whatWouldChange"]]:
                self.assertIn(line, text)
        self.assertNotIn(f"**4. {EVIDENCE['moves'][3]['label']}**", text)
        self.assertTrue(EVIDENCE["history"]["available"])
        for line in [product["text"] for product in EVIDENCE["history"]["products"]] + [EVIDENCE["forecast"]["text"]]:
            self.assertIn("- " + line, text)
        self.assertIn("Sales through December 2025. Forecast for January 2026. The data is synthetic", text)
        # The evidence is shown in an expander, complete.
        self.assertEqual([item.label for item in app.expander], ["Evidence: every figure an answer may quote"])
        self.assertEqual(json.loads(app.expander[0].json[0].value), EVIDENCE)
        # No key: the page says so and offers no chat.
        self.assertEqual([item.value for item in app.info], ["Chat is off. The ranking above needs no API key. "
                         "Chat turns on when the app owner sets an API key and an access code."])
        self.assertEqual((len(app.chat_input), len(app.text_input)), (0, 0))

    def test_database_mode_names_mysql_and_any_failure_falls_back_to_the_local_file(self):
        import streamlit
        app = self.start(database=True)
        self.assertEqual(app.info[0].value, "Showing the class database (MySQL): 864 synthetic sales rows.")
        self.assertNotIn(LOCAL, [item.value for item in app.warning])
        mysql_store.load_dashboard.assert_called_once_with({})
        mysql_store.load_sales.assert_called_once_with({})
        self.assertEqual(json.loads(app.json[0].value), EVIDENCE)          # history from the MySQL rows, same evidence
        app.run()
        mysql_store.load_dashboard.assert_called_once()                    # read once, then cached for a minute
        streamlit.cache_data.clear()
        mysql_store.load_sales.side_effect = ValueError("Generated sales rows do not match the snapshot.")
        app.run()
        self.assertFalse(app.exception)
        self.assertEqual(app.warning[0].value, LOCAL)
        self.assertEqual(json.loads(app.json[0].value), EVIDENCE)
        # A local export that cannot be verified shows no advice at all.
        streamlit.cache_data.clear()
        with patch.object(ask_advisor, "load_local", side_effect=ValueError("sales.csv does not match the SHA-256 in the run log.")):
            app.run()
        self.assertFalse(app.exception)
        self.assertIn("could not be verified", app.error[0].value)
        self.assertEqual((len(app.table), len(app.success), len(app.chat_input)), (0, 0, 0))

    def test_one_custom_move_joins_the_ranking(self):
        app = self.start()
        app.checkbox(key="advisor-on").check().run()
        self.assertEqual(len(app.table[0].value), 13)                      # no price typed yet: the standard ranking
        app.selectbox(key="advisor-product").select("BLK").run()
        app.number_input(key="advisor-price").set_value(3.82).run()
        self.assertFalse(app.exception)
        custom = build_evidence(PAYLOAD, ROWS, [("BLK", "3.82")])
        self.assertEqual(json.loads(app.json[0].value), custom)
        table = app.table[0].value
        # work/ACCEPTANCE.md: EPS blocks at CAD 3.82/kg add CAD 908.36 a month.
        mine = table[table["Move"] == "Set EPS blocks to CAD 3.82/kg (custom price)"]
        self.assertEqual((len(table), mine["Monthly profit change: as assumed"].tolist()), (14, ["+CAD 908.36"]))
        rank = next(move["rank"] for move in custom["moves"] if move["custom"])
        self.assertIn(f"Your move is ranked {rank} of 14: Set EPS blocks to CAD 3.82/kg (custom price). Verdict: robust.",
                      [item.value for item in app.caption])
        self.assertEqual(app.success[0].value, custom["decision"])
        # The current price typed again is not a move: the page says why and keeps the standard ranking.
        app.number_input(key="advisor-price").set_value(3.57).run()
        self.assertIn("A custom price must be at least one cent and differ from the current price.",
                      [item.value for item in app.warning])
        self.assertEqual(json.loads(app.json[0].value), EVIDENCE)
        app.number_input(key="advisor-price").set_value(3.82).run()
        app.checkbox(key="advisor-on").uncheck().run()
        self.assertEqual(len(app.table[0].value), 13)

    def test_chat_opens_with_the_access_code_answers_and_flags_an_invented_number(self):
        true = EVIDENCE["moves"][0]["cases"]["assumed"]["profitChange"]["display"]
        answer = f"Bottom line: raise Molded packaging. It adds {true} a month as assumed. Expect $99,999.00 by June."
        sdk = fake_sdk(reply(answer))
        app = self.start(chat=CHAT, sdk=sdk)
        locked = "Chat is off until you enter the access code. The ranking above needs no API key."
        self.assertEqual((app.info[0].value, len(app.chat_input)), (locked, 0))
        app.text_input(key="advisor-code").set_value(CODE[:-1]).run()
        self.assertEqual((app.info[0].value, len(app.chat_input)), (locked + " That code does not match.", 0))
        app.text_input(key="advisor-code").set_value(CODE).run()
        self.assertEqual((len(app.info), len(app.chat_input), len(app.chat_message)), (0, 1, 0))
        note = "Each question uses a paid API key: one answer from Claude. {} of 12 questions left in this session"
        self.assertTrue(app.caption[-1].value.startswith(note.format(12)))
        sdk.Anthropic.assert_not_called()                                  # opening the chat costs nothing
        app.chat_input[0].set_value(QUESTION).run()
        self.assertFalse(app.exception)
        sdk.Anthropic.assert_called_once_with(api_key=KEY, timeout=advisor_chat.TIMEOUT, max_retries=advisor_chat.RETRIES)
        sdk.create.assert_called_once_with(**advisor_chat.request(SYSTEM, [], QUESTION))
        self.assertEqual([message.name for message in app.chat_message], ["user", "assistant"])
        self.assertEqual(app.chat_message[0].text[0].value, QUESTION)
        self.assertEqual(app.chat_message[1].markdown[0].value, answer.replace("$", "\\$"))   # no formula from a dollar sign
        flagged = "Check before you rely on this answer. These figures are not in the evidence: $99,999.00"
        self.assertEqual([item.value for item in app.chat_message[1].warning], [flagged])
        self.assertTrue(app.caption[-1].value.startswith(note.format(11)))
        # A follow-up sends the conversation so far, and the first warning stays on the page.
        app.chat_input[0].set_value("And the second?").run()
        self.assertEqual(sdk.create.call_count, 2)
        self.assertEqual(sdk.create.call_args.kwargs, advisor_chat.request(SYSTEM, [(QUESTION, answer)], "And the second?"))
        self.assertEqual([item.value for message in app.chat_message for item in message.warning], [flagged, flagged])
        # A failed call shows a plain message, keeps the conversation as it was and still counts.
        sdk.create.side_effect = RateLimit(f"x-api-key: {KEY}")
        app.chat_input[0].set_value("And the third?").run()
        self.assertFalse(app.exception)
        self.assertEqual(app.chat_message[-2].text[0].value, "And the third?")
        self.assertIn("busy", app.chat_message[-1].warning[0].value)
        self.assertEqual(len(app.session_state["advisor-turns"]), 2)
        self.assertTrue(app.caption[-1].value.startswith(note.format(9)))
        # Nothing configured is ever displayed or kept in what the page stores for the session.
        kept = [app.session_state[name] for name in ("advisor-seal", "advisor-turns", "advisor-asked")]
        page = json.dumps(self.shown(app, skip=("text_input",))) + json.dumps(kept)
        for secret in (KEY, CODE, "x-api-key"):
            self.assertNotIn(secret, page)

    def test_questions_are_capped_for_the_session_and_new_evidence_restarts_the_chat(self):
        sdk = fake_sdk(reply("Keep the answer short."))
        app = self.start(chat=CHAT, sdk=sdk)
        app.session_state["advisor-asked"] = advisor_chat.QUESTION_CAP - 1
        app.text_input(key="advisor-code").set_value(CODE).run()
        app.chat_input[0].set_value(QUESTION).run()
        self.assertEqual((sdk.create.call_count, len(app.chat_message)), (1, 2))
        self.assertIn("0 of 12 questions left", app.caption[-1].value)
        self.assertEqual([item.value for item in app.info], ["This session has used its 12 questions."])
        app.chat_input[0].set_value("One more?").run()                     # past the cap: nothing is sent
        self.assertEqual((sdk.create.call_count, len(app.chat_message), app.chat_input[0].disabled), (1, 2, True))
        # A custom move changes the evidence, so the chat starts again. The count does not.
        app.checkbox(key="advisor-on").check().run()
        app.number_input(key="advisor-price").set_value(3.82).run()
        self.assertEqual((len(app.chat_message), app.session_state["advisor-asked"]), (0, advisor_chat.QUESTION_CAP))
        self.assertEqual(sdk.create.call_count, 1)

    def test_five_wrong_access_codes_lock_the_chat_for_the_session(self):
        sdk = fake_sdk(reply("Keep the answer short."))
        app = self.start(chat=CHAT, sdk=sdk)
        for number in range(advisor_chat.WRONG_LIMIT):
            app.text_input(key="advisor-code").set_value(f"wrong-{number}").run()
        locked = "Chat is locked in this browser session after 5 wrong access codes."
        self.assertFalse(app.exception)
        self.assertEqual((app.info[0].value, app.text_input(key="advisor-code").disabled, len(app.chat_input)),
                         (locked, True, 0))
        app.session_state["advisor-code"] = CODE                         # not even the right code opens it now
        app.run()
        self.assertEqual((app.info[0].value, len(app.chat_input)), (locked, 0))
        sdk.Anthropic.assert_not_called()

    def test_the_daily_cap_stops_a_question_before_any_call(self):
        sdk = fake_sdk(reply("Keep the answer short."))
        app = self.start(chat=CHAT, sdk=sdk)
        app.text_input(key="advisor-code").set_value(CODE).run()
        advisor_chat.DAILY.update(day=datetime.now(timezone.utc).date().isoformat(), count=advisor_chat.DAILY_CAP)
        app.chat_input[0].set_value(QUESTION).run()
        self.assertFalse(app.exception)
        sdk.create.assert_not_called()
        self.assertIn("The advisor has answered its 50 questions for today, for everyone. Try again tomorrow.",
                      [item.value for item in app.warning])
        self.assertEqual((len(app.chat_message), app.session_state["advisor-asked"]), (0, 0))

    def test_chat_settings_that_cannot_be_read_turn_chat_off_without_a_traceback(self):
        app = self.start()
        # For example .env saved as UTF-16, which is what Windows PowerShell 5.1 writes with > by default.
        advisor_chat.settings.side_effect = UnicodeDecodeError("utf-8", b"\xff\xfe", 0, 1, "invalid start byte")
        app.run()
        self.assertFalse(app.exception)
        self.assertIn("The chat settings could not be read, so chat is off. Save .env and .streamlit/secrets.toml as UTF-8.",
                      [item.value for item in app.warning])
        self.assertEqual((len(app.table), len(app.success), len(app.chat_input), len(app.text_input)), (1, 1, 0, 0))


if __name__ == "__main__":
    unittest.main()
