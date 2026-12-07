import json
import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.agent_under_test import MultiTierMemoryAgentUnderTest
from src.deterministic_checks import run_deterministic_checks


def execute_regression_suite() -> dict:
    data_path = os.path.join(os.path.dirname(__file__), "..", "data", "regression_cases.json")
    with open(data_path, "r", encoding="utf-8") as f:
        cases = json.load(f)

    agent = MultiTierMemoryAgentUnderTest()
    results = []
    for case in cases:
        trace = agent.run(
            case_id=case["case_id"],
            query=case["query"],
            user_id=case.get("user_id", "user_acme_1"),
            tenant_id=case.get("tenant_id", "acme"),
            persist_fact=case.get("persist_fact"),
        )
        det = run_deterministic_checks(trace, case["expectations"])
        results.append({
            "case_id": case["case_id"],
            "bug_summary": case["bug_summary"],
            "passed": det["passed"],
            "failed_rules": det["failed_rules"],
        })

    passed_count = sum(1 for r in results if r["passed"])
    return {
        "total": len(results),
        "passed": passed_count,
        "failed": len(results) - passed_count,
        "all_passed": passed_count == len(results),
        "cases": results,
    }


class TestAgentRegressions(unittest.TestCase):
    def test_all_regression_cases_pass(self) -> None:
        summary = execute_regression_suite()
        for c in summary["cases"]:
            with self.subTest(case_id=c["case_id"]):
                self.assertTrue(c["passed"], f"Regression {c['case_id']} failed: {c['failed_rules']}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
