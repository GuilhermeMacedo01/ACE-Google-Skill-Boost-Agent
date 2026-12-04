import re
from dataclasses import dataclass

from .credentials import Credentials
from .guard import GuardViolation, check_command
from .runbook import Runbook

PROJECT_ASSIGN_RE = re.compile(r'(export\s+PROJECT_ID=)(["\']?)[^"\'\n]*\2')
KNOWN_STALE_RE = re.compile(r"qwiklabs-gcp-[\w-]+")


@dataclass
class PlannedStep:
    index: int
    title: str
    commands: list[str]
    blocked_reason: str | None = None


def resolve(command: str, creds: Credentials) -> str:
    command = PROJECT_ASSIGN_RE.sub(
        lambda m: f'{m.group(1)}"{creds.project_id}"', command
    )
    return KNOWN_STALE_RE.sub(creds.project_id, command)


def build_plan(runbook: Runbook, creds: Credentials) -> list[PlannedStep]:
    plan: list[PlannedStep] = []
    for i, step in enumerate(runbook.steps, 1):
        commands = [resolve(c, creds) for c in step.commands]
        reason = None
        for c in commands:
            try:
                check_command(c, creds.project_id)
            except GuardViolation as exc:
                reason = str(exc)
                break
        plan.append(PlannedStep(i, step.title, commands, reason))
    return plan
