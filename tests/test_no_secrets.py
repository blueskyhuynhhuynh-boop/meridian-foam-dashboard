"""No file that git tracks or would add may hold a secret. The course deducts points for one.

The check looks for the start of an Anthropic API key and for a value given to one of the three secret
settings. A failure names the file, the line and the rule. It never prints what it found.
"""
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
KEY_START = "sk-" + "ant-"                                       # written in two halves so this file passes its own check
SECRET_NAMES = ("DB_PASSWORD", "ANTHROPIC_API_KEY", "ADVISOR_ACCESS_CODE")
SETTINGS_FILES = {".env", ".streamlit/secrets.toml"}             # where real values live: git must never list them
# NAME=value as in .env, TOML, Python or a shell, and NAME: "value" as in JSON or YAML. An empty value is a placeholder.
VALUE = re.compile("(" + "|".join(SECRET_NAMES) + r""")["'\]]*[ \t]*(?:=[ \t]*["']?[^\s"'#`]|:[ \t]*["'][^\s"'])""")


def read(path):
    """A file's bytes as text. Zero bytes are dropped, so a UTF-16 file from PowerShell is read as well."""
    return path.read_bytes().replace(b"\x00", b"").decode("latin-1")


def problems(text):
    """The secrets in one file's text as (line number, rule) pairs. The value itself is never returned."""
    found = []
    for number, line in enumerate(text.splitlines(), 1):
        if KEY_START in line:
            found.append((number, "the start of an Anthropic API key"))
        found += [(number, "a value for " + match.group(1)) for match in VALUE.finditer(line)]
    return found


def scan(root, names):
    """Every finding in the named files under root, each as "file line N: rule"."""
    return [f"{name} line {number}: {rule}" for name in names if (root/name).is_file()
            for number, rule in problems(read(root/name))]


def publishable():
    """Every file git tracks plus every new file it would add, or None when this folder is not a git checkout."""
    if not (ROOT/".git").exists():                               # for example the project ZIP after it is extracted
        return None
    listed = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                            capture_output=True, check=True)
    return [name for name in listed.stdout.decode("utf-8").split("\0") if name]


class NoSecretsTests(unittest.TestCase):
    def test_the_rule_finds_a_planted_value_and_accepts_an_empty_placeholder(self):
        name, planted = SECRET_NAMES[0], "not-a-real-value"
        for line in (f"{name}={planted}", f"export {name}='{planted}'", f'{name} = "{planted}"', f'$env:{name} = "{planted}"',
                     f'os.environ["{name}"] = {planted}', f'"{name}": "{planted}"', f"{name}: '{planted}'",
                     "key " + "-".join(("sk", "ant", "api03", planted))):
            with self.subTest(line=line):
                self.assertEqual(len(problems(line)), 1)
        for line in (f"{name}=", f'{name} = ""', f"{name}=''", f"{name}=  # typed privately", f'"{name}": ""',
                     f"Leave `{name}=` empty.", f"- `{name}`: the database password", f"{name}: the database password",
                     f'FIELDS = ("DB_HOST", "{name}", "DB_NAME")', f'"password": values["{name}"], "database": name',
                     "risk-anticipation"):
            with self.subTest(line=line):
                self.assertEqual(problems(line), [])
        # Every secret setting is covered, and a finding carries the line and the rule but not the value.
        text = "\n".join(f"{setting}={planted}" for setting in SECRET_NAMES)
        self.assertEqual(problems(text), [(place, "a value for " + setting) for place, setting in enumerate(SECRET_NAMES, 1)])
        with TemporaryDirectory() as temp:                               # a file PowerShell wrote with > is UTF-16
            (Path(temp)/"clean.txt").write_text(f"{name}=\n", encoding="utf-8")
            (Path(temp)/"note.txt").write_text(f"first line\n{name}={planted}\n", encoding="utf-16")
            self.assertEqual(scan(Path(temp), ["clean.txt", "note.txt", "deleted.txt"]), [f"note.txt line 2: a value for {name}"])

    def test_no_file_git_could_publish_holds_a_secret(self):
        names = publishable()
        if names is None:
            self.skipTest("Not a git checkout, so git cannot list the files")
        self.assertIn("tests/test_no_secrets.py", names)                 # the list is real, and it covers new files too
        self.assertEqual(SETTINGS_FILES & set(names), set())             # both settings files are ignored, never listed
        self.assertEqual(scan(ROOT, names), [])


if __name__ == "__main__":
    unittest.main()
