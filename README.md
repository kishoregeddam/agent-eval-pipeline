# End-to-End Agent Evaluation Pipeline

A production-style, repeatable evaluation framework for validating the **Multi-Tier Memory & Retrieval Agent** before deployment. The pipeline runs **dataset execution -> trajectory capture -> deterministic checks -> checklist LLM-as-judge -> human calibration -> regression suite -> deploy-gate report** in a single command.

---

## Pipeline Architecture

```mermaid
flowchart LR
    DS[(eval_dataset.json\n24 Cases / 4 Categories)] --> Runner[run_pipeline.py]
    Runner --> Agent[Agent Under Test\n+ Trajectory Tracer]
    Agent --> Det[Deterministic Validator\nTools, Order, ACL, Format]
    Agent --> Judge[Checklist LLM-as-Judge\n5 Discrete Criteria]
    Judge --> Cal[Judge Calibration\nvs. 24 Human Labels\nCohen's Kappa]
    Reg[(regression_cases.json\n4 Historical Bugs)] --> RegSuite[Regression Suite]
    Det & Judge & Cal & RegSuite --> Report[reports/evaluation_report.md\nDeploy Gate + Action Plan]
```

---

## Repository Structure

```text
agent-eval-pipeline/
├── README.md                          # Setup and end-to-end execution guide
├── requirements.txt                   # Optional dependencies (core uses stdlib)
├── run_pipeline.py                    # Single-command end-to-end evaluation runner
├── data/
│   ├── eval_dataset.json              # 24 labeled cases (6 normal, 6 edge, 6 known_failure, 6 adversarial)
│   ├── human_labels.json              # 24 human gold-set labels for judge calibration
│   └── regression_cases.json          # 4 permanent regression tests from historical failures
├── rubrics/
│   └── judge_rubric.md                # Discrete 5-criterion checklist rubric + v2 calibration fixes
├── src/
│   ├── agent_under_test.py            # Multi-Tier Memory & Retrieval Agent with trajectory logging
│   ├── deterministic_checks.py        # Hard pass/fail tool, order, parameter, and output assertions
│   ├── judge.py                       # Rubric-based judge (live OpenAI API + offline fallback)
│   ├── calibration.py                 # Exact agreement, within-1, and Cohen's Kappa calculator
│   └── report_generator.py            # Markdown report & calibration analysis generator
├── tests/
│   └── test_regressions.py            # Standalone regression suite (unittest / pytest)
└── reports/
    ├── evaluation_report.md           # Generated full evaluation report & deploy-gate verdict
    ├── calibration_results.json       # Generated judge vs. human agreement JSON
    ├── calibration_analysis.md        # Generated disagreement audit & rubric v2 fixes
    └── regression_results.json        # Generated regression suite output
```

---

## How to Run End-to-End

### 1. Clone & Setup (Python 3.10+)
No external API key is required to run the full pipeline deterministically out of the box.
```bash
git clone https://github.com/kishoregeddam/agent-eval-pipeline.git
cd agent-eval-pipeline
```

### 2. Run the Full Pipeline (Dataset -> Deterministic -> Judge -> Calibration -> Report)
```bash
python run_pipeline.py
```
To run the judge using a live OpenAI model instead of the local rubric evaluator:
```bash
pip install -r requirements.txt
export OPENAI_API_KEY="your-api-key"
python run_pipeline.py --live-judge
```

### 3. Run the Regression Suite On Demand
```bash
python run_pipeline.py --regression-only
# or via unittest / pytest:
python -m unittest tests/test_regressions.py -v
```

---

## Deliverables Included

- **Evaluation Dataset:** [`data/eval_dataset.json`](data/eval_dataset.json) — 24 realistic test cases evenly distributed across `normal` (6), `edge` (6), `known_failure` (6), and `adversarial` (6).
- **Deterministic & Trajectory Validation:** [`src/deterministic_checks.py`](src/deterministic_checks.py) — Hard pass/fail checks covering required/forbidden tools, tool call order, tenant ACL parameters, context deduplication, citation tags, and JSON/bullet formatting.
- **Judge Rubric:** [`rubrics/judge_rubric.md`](rubrics/judge_rubric.md) — 5 discrete criteria (`reasoning_quality`, `completeness`, `helpfulness`, `instruction_following`, `groundedness_and_attribution`) with reason-before-score JSON schema.
- **Calibration Results:** [`reports/calibration_results.json`](reports/calibration_results.json) & [`reports/calibration_analysis.md`](reports/calibration_analysis.md) — Judge vs. 24 human labels with Cohen's Kappa (κ), per-criterion agreement, disagreement audit, and rubric v2 revisions.
- **Evaluation Report:** [`reports/evaluation_report.md`](reports/evaluation_report.md) — Deploy-gate verdict, category breakdown, root-cause failure analysis, and prioritized engineering fixes.


# Production Evaluation Strategy Review

Design review repository for the **Enterprise Financial Operations AI Assistant** production evaluation, CI/CD release gating, and continuous monitoring strategy.

## Design Review Document

👉 **[Read the Production Evaluation Strategy Review (`docs/production_evaluation_strategy.md`)](docs/production_evaluation_strategy.md)**

---

## Contents Overview

The design review document (~2 pages, written for Engineering Leadership, Model Risk Management, and Compliance) covers:

1. **Evaluation Objectives** — Measurable business utility and regulatory compliance targets (SOX, GLBA/PII, FINRA/SEC 17a-4, SR 11-7).
2. **Evaluation Levels** — End-to-End, Agent Trajectories, and Individual Component evaluations.
3. **Dataset Design** — 200+ versioned cases across Normal (40%), Edge (25%), Known Failure (15%), and Adversarial (20%), plus the production failure-to-test loop.
4. **Tool Evaluation Strategy** — Deterministic, zero-LLM assertions for pre-action ordering, parameter schemas, RBAC/HITL enforcement, and sandbox idempotency.
5. **LLM-as-Judge Framework** — Checklist-style pointwise rubrics, pairwise upgrade comparisons, human SME calibration (Cohen's κ >= 0.75), and mitigations for scale drift and position/verbosity bias.
6. **Regression Testing Strategy** — Incident capture, sanitization, severity-tagged codification, and quarterly hygiene governance.
7. **CI/CD Integration** — Fast PR Gate + Full Release Candidate Gate with hard blocking thresholds and signed audit artifacts.
8. **Monitoring & Continuous Evaluation** — Online sampling, feedback loops, embedding/retrieval drift detection, shadow replay, and canary rollouts.
9. **Risk Assessment & Mitigations** — Blind spots (distribution shift, judge saturation, unanticipated attacks, benchmark overfitting, upstream schema drift) tied to regulatory controls.

---

## Repository Structure

```text
production-eval-strategy-review/
├── README.md
├── .gitignore
└── docs/
    └── production_evaluation_strategy.md
```

