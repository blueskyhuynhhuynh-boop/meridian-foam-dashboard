"""Store the Price Desk secrets in the two git-ignored settings files. The owner types every value, hidden.

Run it yourself in a terminal:  .\\.venv\\Scripts\\python.exe -B scripts/set_secrets.py
It takes no arguments. The values it stores can only be typed or pasted at its own hidden questions: none
comes from a command line, a pipe or the environment. No typed value, or part of one, is ever printed or
logged. After each answer a line says it was received or left empty, or why it was not used. A reason can
name what the answer looked like, such as an API key, but never shows the answer.
"""
import getpass
import io
import json
import re
import signal
import subprocess
import sys
import time
import tomllib
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bonus import mysql_store

PASSWORD, API_KEY, ACCESS_CODE = "DB_PASSWORD", "ANTHROPIC_API_KEY", "ADVISOR_ACCESS_CODE"
FILES = (".env", ".streamlit/secrets.toml")
PASSWORD_LENGTH, CODE_LENGTH = 12, 8                             # shortest new password and access code accepted
KEY_START = "sk-" + "ant-"                                       # how an Anthropic API key begins, in two halves for the secret scan


class Stop(Exception):
    """A reason to stop whose text is safe to show: it never contains a typed value."""


def terminal():
    """True when Python reports both input and output as a terminal. A pipe or an ordinary file is refused."""
    return sys.stdin.isatty() and sys.stdout.isatty()


def ignored(root, name):
    """True only when git itself says the file is ignored, so a typed secret cannot be committed."""
    try:
        return subprocess.run(["git", "-C", str(root), "check-ignore", "-q", "--", name],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    except OSError:
        return False


def discard_waiting_keys(quiet=0.5):
    """Throw away keys nobody has read yet, such as the rest of a pasted note, until none comes for `quiet` seconds.

    Without this, one paste of several lines could answer the next questions, even the last YES, and lines left over
    at the end would reach the shell, which shows them. Elsewhere than on Windows, getpass throws waiting keys away itself.
    """
    try:
        import msvcrt
    except ImportError:
        return
    end = time.monotonic() + quiet
    while time.monotonic() < end:
        if msvcrt.kbhit():
            msvcrt.getch()                                       # getwch() would leave half of an arrow key behind
            end = time.monotonic() + quiet
        else:
            time.sleep(0.02)


def ask(label, problem=lambda value: None):
    """One answer typed with echo off. Every question uses it, so a secret pasted at the wrong one never shows.

    `problem` names what is wrong with an answer, or returns None. A wrong answer is thrown away and the same question
    is asked again. Stopping there would leave the owner at the shell's own prompt, where the next paste would show.
    """
    while True:
        discard_waiting_keys()
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)   # stop rather than let the typing show
            try:
                value = getpass.getpass(f"{label} (hidden): ")
            except getpass.GetPassWarning:
                raise Stop("This terminal cannot hide what you type. Use a normal terminal window.") from None
        if value != value.strip() or not value.isprintable():
            wrong = ("It had a space at either end or a character that cannot be printed. "
                     "If you pasted with Ctrl+V, try a right-click.")
        else:
            wrong = problem(value)
        if wrong is None:
            print("    (received)" if value else "    (left empty)")
            return value
        print(f"    (not used) {wrong} Please answer again.")


def holds_key(value):
    """True when an answer holds an Anthropic API key anywhere, also after a quote or a label, and in capitals or not."""
    return KEY_START in value.lower()


def key_problem(value):
    """What is wrong with the answer to question 1, or None. It takes one answer that looks like a whole API key, or Enter to skip."""
    whole = re.fullmatch(KEY_START + "[!-~]{20,}", value) and value.count(KEY_START) == 1   # no spaces, pasted once
    if value and not whole:
        return "That is not one whole Anthropic API key. Paste only the key, all of it, once."


def code_problem(value):
    """What is wrong with the answer to question 2, or None. Enter skips it."""
    if holds_key(value):
        return "That looks like an Anthropic API key. Make up a code of your own here."
    if 0 < len(value) < CODE_LENGTH:
        return f"The access code needs at least {CODE_LENGTH} characters."


def change_problem(value):
    """What is wrong with the answer to question 3, or None. Only Enter or CHANGE, in capitals or not."""
    if value.upper() not in ("", "CHANGE"):
        return "Only the word CHANGE or the Enter key works here."


def password_problem(value, code=""):
    """What is wrong with a database password, or None. It may not hold an API key. One that will be stored may
    not be the access code either."""
    if holds_key(value):
        return "That looks like an Anthropic API key. This question is about the database password."
    if value and value == code:
        return "That is the same as the access code. Each one needs its own."


def new_problem(value, code, current):
    """What is wrong with a new database password, or None."""
    if len(value) < PASSWORD_LENGTH or value == current:
        return f"It needs at least {PASSWORD_LENGTH} characters and must differ from the current one."
    return password_problem(value, code)


def save_problem(value):
    """What is wrong with the last answer, or None. Only yes, y, no or n, in capitals or not."""
    if value.upper() not in ("YES", "Y", "NO", "N"):
        return "Only YES or NO works here."


def ask_change(code):
    """The current and the new database password, or two empty answers when the owner keeps the current one after all.
    The new one is typed twice, until both are the same."""
    current = ask("Current database password, or press Enter to keep it after all", password_problem)
    if not current:
        return "", ""
    while True:
        new = ask(f"New database password, at least {PASSWORD_LENGTH} characters",
                  lambda value: new_problem(value, code, current))
        if ask("New database password again") == new:
            return current, new
        print("    (not used) The two did not match, so neither is used. Type the new password twice again.")


def env_line(name, value):
    """NAME='value' for .env. python-dotenv reads a single-quoted value as typed; only \\ and ' take a backslash."""
    return f"{name}='" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"


def toml_line(name, value):
    """NAME = "value" for secrets.toml. A TOML quoted string takes the same escapes as a JSON string."""
    return f"{name} = {json.dumps(value, ensure_ascii=False)}"


def read_env(text):
    """The settings in a .env text, read the way bonus/mysql_store.py reads the file."""
    from dotenv import dotenv_values
    return dict(dotenv_values(stream=io.StringIO(text), interpolate=False))


def updated(text, values, line):
    """The file text with each typed setting replaced on its own line, or added as the first line if it has none."""
    lines = text.splitlines()
    for name, value in values.items():
        spots = [i for i, old in enumerate(lines) if re.match(rf"\s*(?:export\s+)?{name}\s*=", old)]
        for i in spots:
            lines[i] = line(name, value)
        if not spots:
            lines.insert(0, line(name, value))                   # first, so it stays a top-level setting in TOML
    return "\n".join(lines) + "\n"


def plan(root, values):
    """The new text of both files, proven before anything is written: read back with the app's own readers,
    each typed value is exact and every other setting is unchanged. A missing file starts from its example."""
    texts = {}
    for name, line, read in ((FILES[0], env_line, read_env), (FILES[1], toml_line, tomllib.loads)):
        path = root/name
        source = path if path.is_file() else path.with_name(path.name+".example")
        old = source.read_text(encoding="utf-8") if source.is_file() else ""
        new = updated(old, values, line)
        try:
            before, after = read(old), read(new)
        except ValueError:
            raise Stop(f"{name} could not be read. Fix it by hand.") from None
        if after != {**before, **values}:                        # each typed value exact, every other setting unchanged
            raise Stop(f"{name} could not be updated safely. Edit it by hand.")
        texts[path] = new
    return texts


def works(password):
    """True when this password opens a fresh connection that passes the app's own checks. Only yes or no leaves here."""
    try:
        with mysql_store.connected(mysql_store.config({PASSWORD: password})):
            return True
    except Exception:
        return False


def change_password(current, new):
    """Ask the server to change the signed-in user's own password over the app's verified TLS settings.
    Returns None, or the type of the error. The caller then tests which password works instead of assuming."""
    try:
        with mysql_store.connected(mysql_store.config({PASSWORD: current})) as (_, cursor):
            cursor.execute("ALTER USER USER() IDENTIFIED BY %s", (new,))   # the driver quotes the value itself
    except Exception as exc:                                     # a driver error can quote the statement: keep its type only
        return type(exc).__name__
    return None


def main(argv=None, root=ROOT):
    if (sys.argv[1:] if argv is None else argv) or not terminal():
        print("Run this yourself in a terminal, with no arguments. Every value is typed by hand and hidden.")
        return 1
    if not all(ignored(root, name) for name in FILES):
        print(f"Stopped: git did not confirm that it ignores both {' and '.join(FILES)}. Nothing was asked or written.")
        return 1
    try:
        import dotenv, mysql.connector                           # both come from requirements.txt
    except ImportError:
        print("Install requirements.txt first, then run this with that Python. Nothing was asked or written.")
        return 1
    state = "Nothing was changed."
    try:
        print("Price Desk secrets. Nothing you type or paste at a question shows here, not even dots. That is normal.")
        print("After each answer, a line says it was received or left empty, or why it was not used.")
        print("Wait for each question, then paste or type one value. Press Enter to skip a numbered question.")
        print("Before the last YES, Ctrl+C leaves without saving anything.")
        current = new = ""
        key = ask("1 of 4. Paste your Anthropic API key and press Enter", key_problem)
        code = ask(f"2 of 4. Make up an access code for the chat, at least {CODE_LENGTH} characters, and write it down for yourself",
                   code_problem)
        if ask("3 of 4. Press Enter to keep the database password on the server, or type CHANGE to change it there",
               change_problem):
            current, new = ask_change(code)
        if new:
            print("Question 4 is skipped: after YES, the new password is saved once the server has taken it.")
        password = new or ask("4 of 4. Database password to store on this computer, or press Enter to skip",
                              lambda value: password_problem(value, code))
        values = {API_KEY: key, ACCESS_CODE: code, PASSWORD: password}
        values = {name: value for name, value in values.items() if value}
        if not values:
            print("There is nothing to save. " + state)
            return 0
        plan(root, values)                                       # both files are checked before anything changes
        print(f"Ready to save {', '.join(values)} to {' and '.join(FILES)} in {root}."
              + (" After YES, the database password is changed on the server first." if new else ""))
        if ask("Type YES to save, or NO to cancel", save_problem).upper() not in ("YES", "Y"):   # only a yes goes ahead
            print("Cancelled. " + state)
            return 0
        if new:
            print("Checking with the server. Please wait and do not type.")
            if not works(current):
                raise Stop("The current database password did not open a connection. Check it, the other "
                           f"database settings in {FILES[0]} and the network.")
            state = "No file was written. The database may hold either password: find out which one works before anything else."
            error = change_password(current, new)
            if not works(new):                                   # the outcome is tested, never assumed
                if works(current):
                    state = "The database still takes the current password and no file was written."
                raise Stop("The new password did not open a connection" + (f" (the change ended in {error})." if error else "."))
            state = ("The database password WAS changed. One or both files may be incomplete: check their other settings, "
                     "then run this again, keep the database password and save the same values.")
            print("The database password was changed and the new one opened a fresh connection.")
            print("Tell your teammate the new password privately, in person or by phone. Never in chat, email or a shared file.")
        else:
            state = ("One or both files may be incomplete: check their other settings, then run this again and save the "
                     "same values.")
        texts = plan(root, values)                               # read again: a file edited in the meantime keeps its change
        for path, text in texts.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="\n")
    except Stop as reason:
        print(f"Stopped: {reason} {state}")
        return 1
    except KeyboardInterrupt:
        print("\nStopped by Ctrl+C. " + state)
        return 1
    except Exception as exc:                                     # an error text can quote a value, so only its type is shown
        print(f"Stopped ({type(exc).__name__}). {state}")
        return 1
    stored = read_env(texts[root/FILES[0]])
    empty = [name for name in (*mysql_store.FIELDS, API_KEY, ACCESS_CODE) if not stored.get(name)]
    print(f"Written to {' and '.join(FILES)} in {root}. Every other setting was left as it was.")
    print(f"Still empty in {FILES[0]}: {', '.join(empty) or 'none'}.")
    print("Check the database settings with a read-only look: .\\.venv\\Scripts\\python.exe -B -m bonus.load_mysql")
    print("For the deployed app, paste only the five DB_ settings into Streamlit Secrets. The API key and access code would turn its chat on.")
    return 0


def start():
    """Run main(). At the end, throw away keys still waiting, so that they cannot reach the shell's own prompt."""
    try:
        return main()
    finally:
        if terminal():
            signal.signal(signal.SIGINT, signal.SIG_IGN)         # a second Ctrl+C must not cut this short
            discard_waiting_keys()
            print("The helper has ended. Do not paste anything at the next prompt: it would show on screen.")


if __name__ == "__main__":
    raise SystemExit(start())
