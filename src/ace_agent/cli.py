import argparse
import sys

from .credentials import load_credentials
from .planner import build_plan
from .runbook import find_runbook, list_runbooks, parse_runbook


def cmd_list(_args) -> int:
    for path in list_runbooks():
        print(path.name)
    return 0


def cmd_plan(args) -> int:
    creds = load_credentials(args.project_id, interactive=args.interactive)
    runbook = parse_runbook(find_runbook(args.challenge))
    plan = build_plan(runbook, creds)
    print(f"# {runbook.name} — {len(plan)} passos (projeto: {creds.project_id})")
    for step in plan:
        flag = f"  [BLOQUEADO: {step.blocked_reason}]" if step.blocked_reason else ""
        print(f"\n## {step.index}. {step.title}{flag}")
        for cmd in step.commands:
            print(creds.redact(cmd))
    return 1 if any(s.blocked_reason for s in plan) else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ace-agent")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="lista runbooks").set_defaults(func=cmd_list)
    p = sub.add_parser("plan", help="mostra o plano (dry-run)")
    p.add_argument("--challenge", required=True, help="prefixo do runbook, ex.: S2")
    p.add_argument("--project-id")
    p.add_argument("--interactive", action="store_true")
    p.set_defaults(func=cmd_plan)
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (ValueError, LookupError) as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 2
