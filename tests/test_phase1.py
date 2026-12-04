import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ace_agent.credentials import Credentials  # noqa: E402
from ace_agent.guard import GuardViolation, check_command  # noqa: E402
from ace_agent.planner import build_plan  # noqa: E402
from ace_agent.runbook import find_runbook, parse_runbook  # noqa: E402


class Phase1Tests(unittest.TestCase):
    def test_credentials_masked(self):
        c = Credentials("p1", "u", "s3cret")
        self.assertNotIn("s3cret", repr(c))
        self.assertEqual(c.redact("pw=s3cret"), "pw=***")

    def test_guard(self):
        with self.assertRaises(GuardViolation):
            check_command("gcloud projects delete x", "p1")
        with self.assertRaises(GuardViolation):
            check_command("wget http://x", "p1")
        with self.assertRaises(GuardViolation):
            check_command("gcloud compute instances list --project=other", "p1")
        check_command("gcloud compute instances list --project=p1", "p1")

    def test_plan_resolves_project(self):
        rb = parse_runbook(find_runbook("S2"))
        self.assertGreater(len(rb.steps), 3)
        plan = build_plan(rb, Credentials("my-lab-123"))
        text = "\n".join(c for s in plan for c in s.commands)
        self.assertIn("my-lab-123", text)
        self.assertNotIn("qwiklabs-gcp-02-5fefdcf8c210", text)


if __name__ == "__main__":
    unittest.main()
