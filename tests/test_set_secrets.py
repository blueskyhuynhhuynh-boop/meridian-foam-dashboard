"""The secrets helper, driven by scripted hidden answers: no terminal, no database and no real settings file.

Every typed value is made up on each run, and each run proves that none of them reaches the screen.
"""
from contextlib import contextmanager, redirect_stderr, redirect_stdout
import getpass
import io
from pathlib import Path
from secrets import token_urlsafe
import sys
from tempfile import TemporaryDirectory
import tomllib
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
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
CONTROL = ("", "CHANGE", "YES", "yes")                           # answers that are not secrets


def made_up():
    return token_urlsafe(16)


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


def run(answers, root, works=(), change=None, terminal=True, ignored=True, argv=()):
    """Run main() as if `answers` were typed at the hidden questions. The database functions are stand-ins.

    `answers` is a list, or a function that plays the part of getpass. `works` lists what each connection test finds.
    """
    typed = Mock(side_effect=answers if callable(answers) else list(answers))
    works, change, screen = Mock(side_effect=list(works)), Mock(return_value=change), io.StringIO()
    refuse = Mock(side_effect=AssertionError("no test may open a database connection"))
    with patch.object(set_secrets.getpass, "getpass", typed), patch.object(set_secrets, "terminal", return_value=terminal), \
            patch.object(set_secrets, "ignored", return_value=ignored), patch.object(set_secrets, "works", works), \
            patch.object(set_secrets, "change_password", change), patch.object(set_secrets.mysql_store, "connected", refuse), \
            redirect_stdout(screen), redirect_stderr(screen):
        code = set_secrets.main(list(argv), root)
    shown = screen.getvalue() + " ".join(str(call) for call in typed.call_args_list)
    secrets = [] if callable(answers) else [answer for answer in answers if isinstance(answer, str) and answer not in CONTROL]
    if any(secret in shown for secret in secrets):
        raise AssertionError("A typed value reached the screen or a question.")
    return SimpleNamespace(code=code, screen=screen.getvalue(), asked=typed.call_count, works=works, change=change)


@unittest.skipUnless(INSTALLED, "Install requirements.txt to test the secrets helper")
class SetSecretsTests(unittest.TestCase):
    def test_nothing_is_asked_without_a_terminal_with_arguments_or_when_git_does_not_ignore_the_files(self):
        with TemporaryDirectory() as temp:
            root = folder(temp)
            before = stored(root)
            for options, message in (({"terminal": False}, "Run this yourself in a terminal"),
                                     ({"argv": ["--password", made_up()]}, "with no arguments"),
                                     ({"ignored": False}, "git did not confirm that it ignores both")):
                with self.subTest(options=list(options)):
                    result = run([made_up()]*5, root, **options)
                    self.assertEqual((result.code, result.asked, stored(root)), (1, 0, before))
                    self.assertIn(message, result.screen)
        # The real rule: git ignores both files in this checkout, and a tracked file does not count as ignored.
        if (ROOT/".git").exists():                                       # absent in the extracted project ZIP
            self.assertEqual([set_secrets.ignored(ROOT, name) for name in (*FILES, "README.md")], [True, True, False])
        with patch.object(set_secrets.subprocess, "run", side_effect=OSError):      # git is not installed
            self.assertFalse(set_secrets.ignored(ROOT, FILES[0]))

    def test_typed_values_are_stored_and_every_other_setting_is_kept(self):
        password, key, code, later = made_up(), made_up(), made_up(), made_up()
        with TemporaryDirectory() as temp:
            root = folder(temp)
            result = run(["", password, key, code, "YES"], root)         # keep the server password, then three values
            self.assertEqual((result.code, result.asked), (0, 5))
            wanted = {**OTHER, PASSWORD: password, API_KEY: key, ACCESS_CODE: code}
            self.assertEqual(stored(root), (wanted, {**wanted, "theme": {"base": "light"}}))
            for name in FILES:                                           # replaced in place or added once, never doubled
                text = (root/name).read_text(encoding="utf-8")
                self.assertEqual([text.count("\n"+setting) + text.startswith(setting) for setting in wanted], [1]*7)
            self.assertIn("# class database", (root/FILES[0]).read_text(encoding="utf-8"))
            self.assertIn("Still empty in .env: none.", result.screen)
            self.assertEqual((result.works.call_count, result.change.call_count), (0, 0))   # no database contact
            # A second run that types only a new access code changes that one setting.
            self.assertEqual(run(["", "", "", later, "YES"], root).code, 0)
            self.assertEqual(stored(root), ({**wanted, ACCESS_CODE: later}, {**wanted, ACCESS_CODE: later, "theme": {"base": "light"}}))
        with TemporaryDirectory() as temp:                               # no settings files yet: start from the tracked examples
            root = Path(temp)
            for name in FILES:
                (root/name).parent.mkdir(exist_ok=True)
                (root/(name+".example")).write_bytes((ROOT/(name+".example")).read_bytes())
            result = run(["", "", key, code, "YES"], root)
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

    def test_no_or_bad_answers_change_nothing(self):
        password, new = made_up(), made_up()

        def echoing(prompt):
            """A terminal that cannot hide typing: getpass warns before it reads, and the helper must stop there."""
            warnings.warn("Can not control echo on the terminal.", getpass.GetPassWarning)
            return made_up()

        cases = ((["", password, "", "", "yes"], 0, "Nothing was changed."),            # only YES in capitals goes ahead
                 (["", "", "", ""], 0, "Nothing was typed."),
                 (["", password, "", "short"], 1, "at least 8 characters"),
                 (["", password, password, ""], 1, "Two settings got the same value"),
                 (["", " "+password], 1, "space at either end"),
                 (["CHANGE", password, new, new+"x"], 1, "the same twice"),
                 (["CHANGE", password, "short", "short"], 1, "at least 12 characters"),
                 (["CHANGE", password, password, password], 1, "different from the current one"),
                 (["", KeyboardInterrupt], 1, "Cancelled. Nothing was changed."),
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
        answers = ["CHANGE", current, new, new, "", "", "YES"]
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
            self.assertIn("Stopped (PermissionError). The database password WAS changed. The two files are not complete", result.screen)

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
