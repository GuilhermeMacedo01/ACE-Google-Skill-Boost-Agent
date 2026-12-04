import re
from dataclasses import dataclass, field
from pathlib import Path

RUNBOOKS_DIR = Path(__file__).resolve().parents[2] / "runbooks"
STEP_RE = re.compile(r"^#{2,3}\s+((?:Passo|Tarefa|TAREFA)\s+.+)$", re.IGNORECASE)
FENCE_RE = re.compile(r"^```(\w*)\s*$")
SHELL_LANGS = {"bash", "sh", "shell"}


@dataclass
class Step:
    title: str
    commands: list[str] = field(default_factory=list)


@dataclass
class Runbook:
    name: str
    path: Path
    steps: list[Step]


def list_runbooks(directory: Path = RUNBOOKS_DIR) -> list[Path]:
    return sorted(directory.glob("*_CLI.md"))


def find_runbook(challenge: str, directory: Path = RUNBOOKS_DIR) -> Path:
    matches = [
        p
        for p in list_runbooks(directory)
        if p.name.upper().startswith(challenge.upper())
    ]
    if len(matches) != 1:
        raise LookupError(
            f"Runbook para {challenge!r}: {len(matches)} correspondências em {directory}"
        )
    return matches[0]


def parse_runbook(path: Path) -> Runbook:
    steps: list[Step] = []
    current: Step | None = None
    block: list[str] | None = None
    for line in path.read_text(encoding="utf-8").splitlines():
        fence = FENCE_RE.match(line.strip())
        if block is not None:
            if fence and not fence.group(1):
                if current is not None:
                    current.commands.append("\n".join(block).strip())
                block = None
            else:
                block.append(line.strip() if not block else line)
            continue
        if fence and fence.group(1).lower() in SHELL_LANGS:
            block = []
            continue
        if fence:
            # bloco de outra linguagem: ignorar até o fechamento
            block = None
            continue
        m = STEP_RE.match(line)
        if m:
            current = Step(title=m.group(1).strip())
            steps.append(current)
    return Runbook(name=path.stem, path=path, steps=[s for s in steps if s.commands])
