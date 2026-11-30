"""Store the Price Desk secrets in the two git-ignored settings files. The owner types every value, hidden.

Run it yourself in a terminal:  .\\.venv\\Scripts\\python.exe -B scripts/set_secrets.py
It takes no arguments. The values it stores can only be typed: none comes from a command line,
a pipe or the environment. Every answer is typed hidden, and no typed value is ever printed or
logged: only setting names, file names and error types appear on screen.
"""
import getpass
import io
import json
import re
import subprocess
import sys
import tomllib
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bonus import mysql_store

PASSWORD, API_KEY, ACCESS_CODE = "DB_PASSWORD", "ANTHROPIC_API_KEY", "ADVISOR_ACCESS_CODE"
FILES = (".env", ".streamlit/secrets.toml")
PASSWORD_LENGTH, CODE_LENGTH = 12, 8                             # shortest new password and access code accepted


class Stop(Exception):
    """A reason to stop whose text is safe to show: it never contains a typed value."""


def terminal():
    """True when a person is at a real terminal, so nothing can be fed in by a script or a pipe."""
    return sys.stdin.isatty() and sys.stdout.isatty()


def ignored(root, name):
    """True only when git itself says the file is ignored, so a typed secret cannot be committed."""
    try:
        return subprocess.run(["git", "-C", str(root), "check-ignore", "-q", "--", name],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    except OSError:
        return False


def ask(label):
    """One answer typed with echo off. Every question uses it, so a secret pasted at the wrong one never shows."""
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)   # stop rather than let the typing show
        try:
            value = getpass.getpass(f"{label} (hidden): ")
        except getpass.GetPassWarning:
            raise Stop("This terminal cannot hide what you type. Use a normal terminal window.") from None
    if value != value.strip() or not value.isprintable():
        raise Stop("An answer had a space at either end or a character that cannot be printed.")
    return value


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
        rest = [{key: value for key, value in settings.items() if key not in values} for settings in (before, after)]
        if rest[0] != rest[1] or any(after.get(key) != value for key, value in values.items()):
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
        print("Price Desk secrets. Everything you type here is hidden and is never printed or logged.")
        print("Press Enter at a question to leave that setting as it is.")
        current = new = ""
        if ask("Change the database password on the server first? Type CHANGE, or press Enter to keep it") == "CHANGE":
            current = ask("Current database password")
            new, again = ask(f"New database password, at least {PASSWORD_LENGTH} characters"), ask("New database password again")
            if not current or len(new) < PASSWORD_LENGTH or new != again or new == current:
                raise Stop(f"Type the current password, then a new one of at least {PASSWORD_LENGTH} characters, "
                           "the same twice and different from the current one.")
        values = {PASSWORD: new or ask("Database password to store"),
                  API_KEY: ask("Anthropic API key, optional"), ACCESS_CODE: ask("Advisor access code, optional")}
        values = {name: value for name, value in values.items() if value}
        if 0 < len(values.get(ACCESS_CODE, "")) < CODE_LENGTH:
            raise Stop(f"The access code needs at least {CODE_LENGTH} characters.")
        if len(set(values.values())) < len(values):
            raise Stop("Two settings got the same value. Each one needs its own.")
        if not values:
            print("Nothing was typed. " + state)
            return 0
        texts = plan(root, values)                               # both files are checked before anything changes
        print(f"Ready to write {', '.join(values)} to {' and '.join(FILES)} in {root}."
              + (" The database password is changed on the server first." if new else ""))
        if ask("Type YES to go ahead") != "YES":
            print(state)
            return 0
        if new:
            if not works(current):
                raise Stop("The current database password did not open a connection. Check it, the other "
                           f"database settings in {FILES[0]} and the network.")
            state = "No file was written. The database may hold either password: find out which one works before anything else."
            error = change_password(current, new)
            if not works(new):                                   # the outcome is tested, never assumed
                if works(current):
                    state = "The database still takes the current password and no file was written."
                raise Stop("The new password did not open a connection" + (f" (the change ended in {error})." if error else "."))
        state = (("The database password WAS changed. " if new else "") + "The two files are not complete: run this again"
                 + (", keep the database password" if new else "") + " and store the same values.")
        if new:
            print("The database password was changed and the new one opened a fresh connection.")
            print("Tell your teammate the new password privately, in person or by phone. Never in chat, email or a shared file.")
        for path, text in texts.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="\n")
    except Stop as reason:
        print(f"Stopped: {reason} {state}")
        return 1
    except KeyboardInterrupt:
        print("\nCancelled. " + state)
        return 1
    except Exception as exc:                                     # an error text can quote a value, so only its type is shown
        print(f"Stopped ({type(exc).__name__}). {state}")
        return 1
    stored = read_env(texts[root/FILES[0]])
    empty = [name for name in (*mysql_store.FIELDS, API_KEY, ACCESS_CODE) if not stored.get(name)]
    print(f"Written to {' and '.join(FILES)} in {root}. Every other setting was left as it was.")
    print(f"Still empty in {FILES[0]}: {', '.join(empty) or 'none'}.")
    print("Check the database settings with a read-only look: .\\.venv\\Scripts\\python.exe -B -m bonus.load_mysql")
    print("For a deployed app, enter the same settings in Streamlit Secrets yourself.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
