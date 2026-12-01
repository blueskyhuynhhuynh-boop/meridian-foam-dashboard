"""The secrets helper, driven by scripted hidden answers: no terminal, no database and no real settings file.

Every secret typed here is made up on each run. run() fails when one of them, or any six characters in a row from
one, reaches the screen or a question. It does not check a run whose answers come from a function: such a run
types no secret. It also fails when keys could be left waiting before a question.
"""
from contextlib import contextmanager, redirect_stderr, redirect_stdout
import getpass
import io
from itertools import count
from pathlib import Path
from secrets import token_urlsafe
import signal
import sys
from tempfile import TemporaryDirectory
import tomllib
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call as called, patch
import warnings

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts"))
import set_secrets
from set_secrets import ACCESS_CODE, API_KEY, FILES, PASSWORD

try:
    import dotenv, mysql.connector                               # the helper asks for both before any question
    INSTALLED = True
except ImportError:
    INSTALLED = False
OTHER = {"DB_HOST": "db.example.test", "DB_PORT": "3306", "DB_USER": "team", "DB_NAME": "class"}
CONTROL = ("", "CHANGE", "change", "YES", "yes", "y", "no", "N") # answers that are not secrets


def made_up():
    return token_urlsafe(16)


def made_up_key():
    """A made-up value shaped like an Anthropic API key. The helper holds the start in two halves, so none is written here."""
    return set_secrets.KEY_START + made_up()


def folder(temp):
    """Both settings files as the handoff describes them: the other settings filled in, the secrets blank."""
    root = Path(temp)
    (root/".streamlit").mkdir()
    env = "# class database\n" + "".join(f"{name}={value}\n" for name, value in OTHER.items()) + f"{PASSWORD}=\n"
    toml = "".join(f'{name} = "{value}"\n' for name, value in OTHER.items()) + f'{PASSWORD} = ""\n\n[theme]\nbase = "light"\n'
    (root/FILES[0]).write_text(env, encoding="utf-8", newline="\n")
    (root/FILES[1]).write_text(toml, encoding="utf-8", newline="\n")
    return root


def stored(root):
    """Both files read back the way the app reads them: python-dotenv for .env, a TOML reader for the secrets file."""
    return (set_secrets.read_env((root/FILES[0]).read_text(encoding="utf-8")),
            tomllib.loads((root/FILES[1]).read_text(encoding="utf-8")))


def run(answers, root, works=(), change=None, terminal=True, ignored=FILES, argv=()):
    """Run main() as if `answers` were typed at the hidden questions. The database functions are stand-ins.

    `answers` is a list, or a function that plays the part of getpass. `works` lists what each connection test finds.
    `ignored` lists the files git ignores. `lines` in the result counts the two short lines that follow an answer.
    """
    typed = Mock(side_effect=answers if callable(answers) else list(answers))
    works, change, discard, screen = Mock(side_effect=list(works)), Mock(return_value=change), Mock(), io.StringIO()
    refuse = Mock(side_effect=AssertionError("no test may open a database connection"))
    order = Mock()
    order.attach_mock(discard, "discard")
    order.attach_mock(typed, "ask")
    with patch.object(set_secrets.getpass, "getpass", typed), patch.object(set_secrets, "terminal", return_value=terminal), \
            patch.object(set_secrets, "ignored", lambda root, name: name in ignored), patch.object(set_secrets, "works", works), \
            patch.object(set_secrets, "change_password", change), patch.object(set_secrets.mysql_store, "connected", refuse), \
            patch.object(set_secrets, "discard_waiting_keys", discard), redirect_stdout(screen), redirect_stderr(screen):
        code = set_secrets.main(list(argv), root)
    shown = screen.getvalue() + " ".join(str(call) for call in typed.call_args_list)
    secrets = [] if callable(answers) else [answer for answer in answers if isinstance(answer, str) and answer not in CONTROL]
    if any(secret[i:i+6] in shown for secret in secrets for i in range(max(1, len(secret)-5))):
        raise AssertionError("A typed value reached the screen or a question.")
    if [name for name, *_ in order.mock_calls] != ["discard", "ask"]*typed.call_count:
        raise AssertionError("Waiting keys were not thrown away right before each question.")
    lines = screen.getvalue().splitlines()
    return SimpleNamespace(code=code, screen=screen.getvalue(), asked=typed.call_count, works=works, change=change,
                           lines=(lines.count("    (received)"), lines.count("    (left empty)")))


class WaitingKeysTests(unittest.TestCase):
    def test_waiting_keys_are_thrown_away_and_the_helper_warns_at_the_end(self):
        arrivals = iter((True, False, False, True, False, False, True))  # the two pauses together last longer than the quiet time
        console = SimpleNamespace(kbhit=lambda: next(arrivals, False), getch=Mock())
        ticks = count()                                                  # this clock moves 0.1 seconds at each look, on any machine
        clock = SimpleNamespace(monotonic=lambda: next(ticks)/10, sleep=Mock())
        with patch.dict(sys.modules, {"msvcrt": console}), patch.object(set_secrets, "time", clock):
            set_secrets.discard_waiting_keys()
        self.assertEqual(console.getch.call_count, 3)
        with patch.dict(sys.modules, {"msvcrt": None}):                  # no such module outside Windows
            self.assertIsNone(set_secrets.discard_waiting_keys())
        for terminal in (True, False):                                   # at the end too, but only at a real terminal
            screen, order = io.StringIO(), Mock()
            with patch.object(set_secrets, "main", side_effect=ZeroDivisionError), \
                    patch.object(set_secrets.signal, "signal", order.handle), \
                    patch.object(set_secrets, "discard_waiting_keys", order.discard), \
                    patch.object(set_secrets, "terminal", return_value=terminal), redirect_stdout(screen):
                self.assertRaises(ZeroDivisionError, set_secrets.start)  # however main() ends
            # Ctrl+C is ignored first, so pressing it twice cannot cut the clean-up and the warning short.
            self.assertEqual(order.mock_calls, [called.handle(signal.SIGINT, signal.SIG_IGN), called.discard()] if terminal else [])
            self.assertEqual("Do not paste anything at the next prompt" in screen.getvalue(), terminal)


@unittest.skipUnless(INSTALLED, "Install requirements.txt to test the secrets helper")
class SetSecretsTests(unittest.TestCase):
    def test_nothing_is_asked_without_a_terminal_with_arguments_or_when_git_does_not_ignore_the_files(self):
        with TemporaryDirectory() as temp:
            root = folder(temp)
            before = stored(root)
            for options, message in (({"terminal": False}, "Run this yourself in a terminal"),
                                     ({"argv": ["--password", made_up()]}, "with no arguments"),
                                     ({"ignored": FILES[:1]}, "git did not confirm that it ignores both")):
                with self.subTest(options=list(options)):
                    result = run([made_up()]*5, root, **options)
                    self.assertEqual((result.code, result.asked, stored(root)), (1, 0, before))
                    self.assertIn(message, result.screen)
        for tty in ((True, True), (True, False), (False, True)):         # input and output must both be a terminal
            with patch.object(sys, "stdin", Mock(isatty=lambda: tty[0])), patch.object(sys, "stdout", Mock(isatty=lambda: tty[1])):
                self.assertEqual(set_secrets.terminal(), all(tty))
        # The real rule: git ignores both files in this checkout, and a tracked file does not count as ignored.
        if (ROOT/".git").exists():                                       # absent in the extracted project ZIP
            self.assertEqual([set_secrets.ignored(ROOT, name) for name in (*FILES, "README.md")], [True, True, False])
        with patch.object(set_secrets.subprocess, "run", side_effect=OSError):      # git is not installed
            self.assertFalse(set_secrets.ignored(ROOT, FILES[0]))

    def test_typed_values_are_stored_and_every_other_setting_is_kept(self):
        password, key, code, later = made_up(), made_up_key(), made_up(), made_up()
        with TemporaryDirectory() as temp:
            root = folder(temp)
            result = run([key, code, "", password, "YES"], root)         # two values, keep the server password, one value
            self.assertEqual((result.code, result.asked, result.lines), (0, 5, (4, 1)))   # received 4 times, left empty once
            wanted = {**OTHER, PASSWORD: password, API_KEY: key, ACCESS_CODE: code}
            self.assertEqual(stored(root), (wanted, {**wanted, "theme": {"base": "light"}}))
            for name in FILES:                                           # replaced in place or added once, never doubled
                text = (root/name).read_text(encoding="utf-8")
                self.assertEqual([text.count("\n"+setting) + text.startswith(setting) for setting in wanted], [1]*7)
            self.assertIn("# class database", (root/FILES[0]).read_text(encoding="utf-8"))
            self.assertIn("Still empty in .env: none.", result.screen)
            self.assertEqual({path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()}, set(FILES))
            self.assertEqual((result.works.call_count, result.change.call_count), (0, 0))   # no database contact
            # A second run that types only a new access code changes that one setting. yes in small letters goes ahead too.
            self.assertEqual(run(["", later, "", "", "yes"], root).code, 0)
            self.assertEqual(stored(root), ({**wanted, ACCESS_CODE: later}, {**wanted, ACCESS_CODE: later, "theme": {"base": "light"}}))

            def edited_meanwhile(value):
                """The owner edits another setting in .env while the last question waits. The edit must survive."""
                text = (root/FILES[0]).read_text(encoding="utf-8")
                (root/FILES[0]).write_text(text.replace("db.example.test", "db.new.test"), encoding="utf-8", newline="\n")

            with patch.object(set_secrets, "save_problem", edited_meanwhile):
                self.assertEqual(run(["", code, "", "", "YES"], root).code, 0)
            self.assertEqual((stored(root)[0]["DB_HOST"], stored(root)[0][ACCESS_CODE]), ("db.new.test", code))
        with TemporaryDirectory() as temp:                               # no settings files yet: start from the tracked examples
            root = Path(temp)
            for name in FILES:
                (root/name).parent.mkdir(exist_ok=True)
                (root/(name+".example")).write_bytes((ROOT/(name+".example")).read_bytes())
            result = run([key, code, "", "", "y"], root)                 # and so does y
            self.assertEqual(result.code, 0)
            env, toml = stored(root)
            self.assertEqual((env[API_KEY], env[ACCESS_CODE], toml[API_KEY], toml[ACCESS_CODE]), (key, code, key, code))
            self.assertFalse(env[PASSWORD] or toml[PASSWORD])            # not typed, so still the empty placeholder
            self.assertRegex(result.screen, rf"Still empty in \.env: [A-Z_, ]*{PASSWORD}")

    def test_awkward_characters_survive_both_file_formats(self):
        awkward = ("it's", 'say "hi"', "back\\slash", "ends\\", "\\'mix\"\\\\", "hash # tag", "#first", "dollar $HOME ${X}",
                   "equals=sign", "two  spaces inside", "ünï©ödé", "`tick` %s {brace}", "'", '"', "\\")
        with TemporaryDirectory() as temp:
            root = folder(temp)
            for value in awkward:
                with self.subTest(value=value):
                    texts = set_secrets.plan(root, {PASSWORD: value, API_KEY: value+"2"})
                    env, toml = set_secrets.read_env(texts[root/FILES[0]]), tomllib.loads(texts[root/FILES[1]])
                    self.assertEqual((env[PASSWORD], env[API_KEY], toml[PASSWORD], toml[API_KEY]), (value, value+"2")*2)
                    self.assertEqual({name: env[name] for name in OTHER}, OTHER)
            self.assertEqual(stored(root)[0][PASSWORD], "")              # plan() only proposes: nothing was written
            # plan() proves its own result. A writer that garbles a value is caught: "hash # tag" would read back as "hash".
            with patch.object(set_secrets, "env_line", lambda name, value: f"{name}={value}"), \
                    self.assertRaisesRegex(set_secrets.Stop, r"\.env could not be updated safely"):
                set_secrets.plan(root, {PASSWORD: "hash # tag"})
            # So is a change that would touch another setting: here a note whose text looks like the password line.
            (root/FILES[1]).write_text(f'NOTE = """\n{PASSWORD} = "inside a note"\n"""\n{PASSWORD} = ""\n', encoding="utf-8")
            with self.assertRaisesRegex(set_secrets.Stop, "secrets.toml could not be updated safely"):
                set_secrets.plan(root, {PASSWORD: made_up()})
            # A file that cannot be read at all is left for the owner to fix by hand.
            (root/FILES[1]).write_text("not = = toml\n", encoding="utf-8")
            with self.assertRaisesRegex(set_secrets.Stop, "could not be read"):
                set_secrets.plan(root, {PASSWORD: made_up()})
            new = made_up()                                              # main() finds it before YES, so the server is never touched
            result = run(["", "", "CHANGE", made_up(), new, new, "YES"], root)
            self.assertEqual((result.code, result.asked, result.works.call_count), (1, 6, 0))

    def test_a_wrong_answer_is_thrown_away_and_the_question_is_asked_again(self):
        password, key, code, current, new = made_up(), made_up_key(), made_up(), made_up(), made_up()
        holding_a_key = (key, f'"{key}"', f"Key: {key}", "x"+key, key.upper())     # alone, after something else, in capitals
        # One group per question: every answer but the last is refused, and only the last one is used.
        asked = ((password, " "+key, "\x16", key[:26], key+key, key+" x", f'"{key}"',
                  f"Key: {key}", key),                                   # one whole key, once, and nothing else
                 (*holding_a_key, code[:7], code),                       # no key, at least 8 characters
                 (key, password, ""),                                    # only CHANGE or Enter
                 (*holding_a_key, code, password+" ", "\x16", password), # no key, not the access code, no space or Ctrl+V at the end
                 ("", "maybe", key, "yes"))                              # only YES or NO
        with TemporaryDirectory() as temp:
            root = folder(temp)
            result = run([answer for answers in asked for answer in answers], root)
            self.assertEqual((result.code, result.asked, result.lines), (0, sum(map(len, asked)), (4, 1)))
            self.assertEqual(result.screen.count("(not used)"), sum(len(answers)-1 for answers in asked))
            self.assertEqual(stored(root)[0], {**OTHER, PASSWORD: password, API_KEY: key, ACCESS_CODE: code})
            for reason in ("not one whole Anthropic API key", "a space at either end", "Make up a code of your own here",
                           "at least 8 characters", "Only the word CHANGE or the Enter key", "This question is about the database password",
                           "the same as the access code", "Only YES or NO"):
                self.assertIn(reason, result.screen)
        # The same when the server password is changed. An API key is never sent to the database as a password.
        asked = (("",), (code,), ("change",), (*holding_a_key, current), (*holding_a_key, code, new[:11], current, new))
        with TemporaryDirectory() as temp:
            root = folder(temp)
            answers = [answer for answers in asked for answer in answers]
            result = run([*answers, new+"x", new, new, "YES"], root, works=[True, True])   # no match: both are asked again
            self.assertEqual((result.code, result.asked), (0, len(answers)+4))
            self.assertEqual(result.screen.count("(not used)"), sum(len(answers)-1 for answers in asked)+1)   # and the no match
            self.assertIn("The two did not match", result.screen)
            self.assertEqual([call.args for call in result.change.call_args_list], [(current, new)])
            self.assertEqual(stored(root)[0][PASSWORD], new)
        with TemporaryDirectory() as temp:                               # CHANGE by mistake: Enter goes on with question 4
            root = folder(temp)
            result = run(["", "", "CHANGE", "", password, "YES"], root)
            self.assertEqual((result.code, result.asked, result.works.call_count, result.change.call_count), (0, 6, 0, 0))
            self.assertNotIn("Question 4 is skipped", result.screen)
            self.assertEqual(stored(root)[0][PASSWORD], password)

    def test_no_or_bad_answers_change_nothing(self):
        password, new, key = made_up(), made_up(), made_up_key()

        def echoing(prompt):
            """A terminal that cannot hide typing: getpass warns before it reads, and the helper must stop there."""
            warnings.warn("Can not control echo on the terminal.", getpass.GetPassWarning)
            return ""                                                    # so a lost guard ends the run instead of asking forever

        cases = (([key, "", "", password, "no"], 0, "Cancelled. Nothing was changed."),
                 (["", "", "CHANGE", password, new, new, "N"], 0, "Cancelled. Nothing was changed."),
                 (["", "", "", ""], 0, "There is nothing to save. Nothing was changed."),
                 ([KeyboardInterrupt], 1, "Stopped by Ctrl+C. Nothing was changed."),          # at the first question
                 ([password, KeyboardInterrupt], 1, "Stopped by Ctrl+C. Nothing was changed."),   # after a refused answer
                 (["", "", "CHANGE", password, new, KeyboardInterrupt], 1, "Stopped by Ctrl+C. Nothing was changed."),
                 ([key, "", "", password, KeyboardInterrupt], 1, "Stopped by Ctrl+C. Nothing was changed."),   # at the last one
                 ([key, EOFError], 1, "Stopped (EOFError). Nothing was changed."),             # the input ended
                 (echoing, 1, "cannot hide what you type"))
        with TemporaryDirectory() as temp:
            root = folder(temp)
            before = [(root/name).read_bytes() for name in FILES]
            for answers, code, message in cases:
                with self.subTest(message=message):
                    result = run(answers, root)
                    self.assertEqual(result.code, code)
                    self.assertIn(message, result.screen)
                    self.assertEqual([(root/name).read_bytes() for name in FILES], before)
                    self.assertEqual((result.works.call_count, result.change.call_count), (0, 0))

    def test_password_change_is_tested_not_assumed(self):
        current, new = made_up(), made_up()
        answers = ["", "", "CHANGE", current, new, new, "YES"]
        cases = (                                                        # what each connection test finds, error type, result
            ([True, True], None, 0, "The database password was changed and the new one opened a fresh connection."),
            ([False], None, 1, "The current database password did not open a connection."),
            ([True, False, True], "ProgrammingError", 1, "The new password did not open a connection (the change ended in "
             "ProgrammingError). The database still takes the current password and no file was written."),
            ([True, False, False], None, 1, "The new password did not open a connection. No file was written. "
             "The database may hold either password"),
        )
        for works, error, code, message in cases:
            with self.subTest(message=message), TemporaryDirectory() as temp:
                root = folder(temp)
                result = run(answers, root, works=works, change=error)
                self.assertEqual(result.code, code)
                self.assertIn(message, result.screen)
                self.assertEqual([settings[PASSWORD] for settings in stored(root)], [new if code == 0 else ""]*2)
                self.assertEqual([call.args for call in result.works.call_args_list], [(current,), (new,), (current,)][:len(works)])
                self.assertEqual([call.args for call in result.change.call_args_list], [(current, new)] if len(works) > 1 else [])
                self.assertEqual("Tell your teammate the new password privately" in result.screen, code == 0)
        # The server took the new password but a file could not be written: say so, and show the error type only.
        with TemporaryDirectory() as temp, patch.object(Path, "write_text", side_effect=PermissionError(new)):
            result = run(answers, Path(temp), works=[True, True])
            self.assertEqual(result.code, 1)
            self.assertIn("Stopped (PermissionError). The database password WAS changed. One or both files may be incomplete",
                          result.screen)

    def test_database_functions_send_the_password_as_a_parameter_on_the_apps_own_settings(self):
        current, new, cursor = made_up(), made_up(), Mock()

        @contextmanager
        def connected(settings):
            yield Mock(), cursor

        with patch.object(set_secrets.mysql_store, "config", return_value={"database": "class"}) as config, \
                patch.object(set_secrets.mysql_store, "connected", connected):
            self.assertIsNone(set_secrets.change_password(current, new))
            config.assert_called_once_with({PASSWORD: current})          # host, user and TLS rules come from the app
            cursor.execute.assert_called_once_with("ALTER USER USER() IDENTIFIED BY %s", (new,))
            self.assertTrue(set_secrets.works(new))
            config.assert_called_with({PASSWORD: new})
            cursor.execute.side_effect = RuntimeError(f"near '{new}'")   # a driver error that quotes the statement
            self.assertEqual(set_secrets.change_password(current, new), "RuntimeError")
        with patch.object(set_secrets.mysql_store, "config", side_effect=ValueError("The five database settings are required.")):
            self.assertFalse(set_secrets.works(current))


if __name__ == "__main__":
    unittest.main()
