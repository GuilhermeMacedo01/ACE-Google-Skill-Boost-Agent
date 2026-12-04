import re
import shlex

ALLOWED_BINARIES = {
    "gcloud",
    "gsutil",
    "bq",
    "kubectl",
    "terraform",
    "curl",
    "npm",
    "node",
    "mkdir",
    "cd",
    "export",
    "echo",
    "cat",
    "sleep",
    "gke-gcloud-auth-plugin",
    "unzip",
    "zip",
    "cp",
    "mv",
    "touch",
    "ls",
    "sed",
    "jq",
    "git",
    "ssh",
    "for",
    "do",
    "done",
    "if",
    "then",
    "fi",
    "while",
    "until",
    "else",
    "elif",
    "set",
    "source",
    "test",
    "[",
    "[[",
    "true",
    "false",
    "printf",
    "sudo",
}
BLOCKED_PATTERNS = [
    re.compile(r"\bgcloud\s+projects\s+(delete|create)\b"),
    re.compile(r"\bgcloud\s+(organizations|billing)\b"),
    re.compile(r"\brm\s+-rf\s+(/|~|\$HOME)\s*($|\s)"),
    re.compile(r"\bgcloud\s+auth\s+revoke\b"),
    re.compile(r"\|\s*(ba)?sh\b"),
]


class GuardViolation(Exception):
    pass


def check_command(command: str, project_id: str) -> None:
    for pattern in BLOCKED_PATTERNS:
        if pattern.search(command):
            raise GuardViolation(
                f"Comando bloqueado ({pattern.pattern}): {command.splitlines()[0]}"
            )
    for match in re.finditer(r"--project[= ]\s*([\w.-]+)", command):
        value = match.group(1)
        if value != project_id and not value.startswith("$"):
            raise GuardViolation(f"--project fora do escopo do lab: {value}")
    continued = False
    heredoc_end = None
    for line in command.splitlines():
        if heredoc_end is not None:
            if line.strip() == heredoc_end:
                heredoc_end = None
            continue
        line = line.strip()
        hd = re.search(r"<<-?\s*['\"]?(\w+)['\"]?", line)
        if hd:
            heredoc_end = hd.group(1)
        was_continued, continued = continued, line.endswith("\\")
        if was_continued or not line or line.startswith("#"):
            continue
        try:
            first = shlex.split(line, comments=True)[0]
        except (ValueError, IndexError):
            continue
        if "=" in first.split("/")[0] or first in {"}", "{", "(", ")"}:
            continue
        if first not in ALLOWED_BINARIES and not first.startswith(("./", "$")):
            raise GuardViolation(f"Binário fora da allowlist: {first}")
