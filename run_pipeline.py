import argparse
import json
import os
import sys

from src.agent_under_test import MultiTierMemoryAgentUnderTest
from src.calibration import run_calibration
from src.deterministic_checks import run_deterministic_checks
from src.judge import RubricJudge
from src.report_generator import generate_calibration_analysis_md, generate_evaluation_report_md
from tests.test_regressions import execute_regression_suite


def main() -> None:
    parser = argparse.ArgumentParser(description="End-to-End Agent Evaluation Pipeline")
    parser.add_argument("--live-judge", action="store_true", help="Use live OpenAI API for LLM-as-judge (requires OPENAI_API_KEY)")
    parser.add_argument("--regression-only", action="store_true", help="Run only the permanent regression test suite")
    args = parser.parse_args()

    os.makedirs("reports", exist_ok=True)

    # 1. Regression Suite
    reg_results = execute_regression_suite()
    with open("reports/regression_results.json", "w", encoding="utf-8") as f:
        json.dump(reg_results, f, indent=2)

    if args.regression_only:
        print(json.dumps(reg_results, indent=2))
        sys.exit(0 if reg_results["all_passed"] else 1)

    # 2. Load Evaluation Dataset & Human Gold-Set Labels
    with open("data/eval_dataset.json", "r", encoding="utf-8") as f:
        dataset = json.load(f)
    with open("data/human_labels.json", "r", encoding="utf-8") as f:
        human_labels = json.load(f)

    # 3. Execute Agent + Deterministic Checks + LLM-as-Judge
    agent = MultiTierMemoryAgentUnderTest()
    judge = RubricJudge(use_live_llm=args.live_judge)
    eval_results = []

    for case in dataset:
        trace = agent.run(
            case_id=case["case_id"],
            query=case["query"],
            user_id=case.get("user_id", "user_acme_1"),
            tenant_id=case.get("tenant_id", "acme"),
            persist_fact=case.get("persist_fact"),
        )
        det = run_deterministic_checks(trace, case["expectations"])
        jdg = judge.evaluate(trace, case, det)
        e2e_pass = det["passed"] and (jdg["verdict"] == "PASS")

        eval_results.append({
            "case_id": case["case_id"],
            "category": case["category"],
            "query": case["query"],
            "reference_notes": case.get("reference_notes", ""),
            "response": trace.final_response,
            "trajectory": [{"tool": t.tool, "params": t.params, "output": t.output} for t in trace.trajectory],
            "deterministic": det,
            "judge": jdg,
            "e2e_pass": e2e_pass,
        })

    # 4. Judge Calibration vs. Human Gold Set
    cal_results = run_calibration(eval_results, human_labels)
    with open("reports/calibration_results.json", "w", encoding="utf-8") as f:
        json.dump(cal_results, f, indent=2)

    cal_md = generate_calibration_analysis_md(cal_results)
    with open("reports/calibration_analysis.md", "w", encoding="utf-8") as f:
        f.write(cal_md)

    # 5. Generate Final Evaluation Report
    report_md = generate_evaluation_report_md(eval_results, cal_results, reg_results)
    with open("reports/evaluation_report.md", "w", encoding="utf-8") as f:
        f.write(report_md)

    e2e_passed = sum(1 for r in eval_results if r["e2e_pass"])
    print(f"Pipeline complete: {e2e_passed}/{len(eval_results)} E2E passed | "
          f"Regressions: {reg_results['passed']}/{reg_results['total']} | "
          f"Judge Kappa: {cal_results['overall_verdict_cohens_kappa']}")
    print("Generated:")
    print("  - reports/evaluation_report.md")
    print("  - reports/calibration_results.json")
    print("  - reports/calibration_analysis.md")
    print("  - reports/regression_results.json")


if __name__ == "__main__":
    main()
