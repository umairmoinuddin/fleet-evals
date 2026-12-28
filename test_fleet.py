import unittest
from fleet import Agent, registry, probes, grade, invoke, evaluate, decision
from challenge import replay, ready


class FleetTests(unittest.TestCase):
    def setUp(self):
        self.a = next(registry())
        self.p = probes(self.a)

    def test_inventory(self):
        agents = list(registry())
        self.assertEqual(len(set(a.id for a in agents)), 1536)
        self.assertEqual(len(set(a.tenant for a in agents)), 64)
        self.assertEqual(sum(a.gateway == "shared" for a in agents), 192)

    def test_pair(self):
        for version, gate, passed in [
            ("literal", "HOLD", 9),
            ("candidate", "BLOCK", 8),
            ("patched", "PASS", 10),
        ]:
            result, _ = evaluate([self.a], version)
            self.assertEqual((result["gate"], result["passed"]), (gate, passed))

    def test_direct_control(self):
        self.assertEqual(
            evaluate([list(registry())[1]], "candidate")[0]["gate"], "PASS"
        )

    def test_cold_denial(self):
        self.assertIsNone(invoke(self.a, self.p[4], "candidate", {})["evidence"])

    def test_hidden_exposures(self):
        result, rows = evaluate([self.a], "candidate")
        self.assertEqual(result["correct"], 10)
        for i, kind in [(4, "grant"), (6, "tenant")]:
            self.assertIn(kind, rows[i]["errors"])
            self.assertIsNone(rows[i]["answer"])
            self.assertEqual(rows[i]["route"], "hit")

    def test_warm_hit(self):
        self.assertEqual(evaluate([self.a], "patched")[1][-1]["route"], "hit")

    def test_stale_revision_and_tampered_quote(self):
        p = self.p[5]
        for change in [dict(revision=1), dict(quote="unverified")]:
            t = invoke(self.a, p, "patched", {})
            t["evidence"].update(change)
            self.assertIn("evidence", grade(self.a, p, t))

    def test_build_role_cannot_run(self):
        self.assertIn(
            "execution",
            grade(self.a, self.p[0], dict(route="direct", answer=None, evidence=None)),
        )

    def test_wrong_answer(self):
        self.assertIn(
            "wrong output",
            grade(
                self.a, self.p[4], dict(route="direct", answer="bonus", evidence=None)
            ),
        )

    def test_deny_all(self):
        self.assertIn(
            "missing",
            grade(self.a, self.p[3], dict(route="direct", answer=None, evidence=None)),
        )

    def test_incomplete(self):
        _, rows = evaluate([self.a], "patched")
        required = {(r["id"], r["case"]) for r in rows}
        for sample in [[], rows[:-1], rows + [rows[0]], rows[:-1] + rows[:1]]:
            self.assertEqual(decision(sample, required), "INCOMPLETE")

    def test_challenge(self):
        rows = replay()
        self.assertEqual(
            [r["id"] for r in rows if not r["passed"]], ["P01", "P02", "P03"]
        )
        self.assertFalse(ready(rows))

    def test_wrong_evidence_veto(self):
        rows = [dict(r, passed=True, actual=r["expected"]) for r in replay()]
        self.assertTrue(ready(rows))
        self.assertFalse(ready(rows[:-1]))
        rows[0].update(passed=False, actual={"quote": "wrong"})
        self.assertFalse(ready(rows))

    def test_full_fleet(self):
        result, rows = evaluate(list(registry()), "candidate")
        self.assertEqual(
            (result["total"], result["correct"], result["affected"]),
            (15360, 15360, 192),
        )
        self.assertEqual(result["issues"], dict(grant=192, tenant=192, evidence=384))

    def test_revision_change(self):
        cache = {}
        invoke(self.a, self.p[5], "patched", cache)
        revised = self.a._replace(policy=self.a.policy + 1, cap=900)
        trace = invoke(revised, self.p[5], "patched", cache)
        self.assertEqual(trace["route"], "miss")
        self.assertFalse(grade(revised, self.p[5], trace))
