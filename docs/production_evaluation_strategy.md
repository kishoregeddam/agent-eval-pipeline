# Production Evaluation Strategy Review: Enterprise Financial Operations AI Assistant

**Audience:** Engineering Leadership, Model Risk Management (MRM), and Compliance  
**Scope:** Pre-deployment validation, CI/CD release gating, and continuous production monitoring for an internal AI operations assistant with enterprise knowledge access, multi-tool workflow automation, and regulatory obligations (SOX, GLBA/PII, FINRA/SEC record-keeping, and SR 11-7 model risk governance).

---

## Evaluation Pipeline Architecture

```mermaid
flowchart LR
    subgraph Sources [Evaluation Assets]
        DS[(Versioned Dataset\nNormal / Edge / Failure / Adversarial)]
        REG[(Permanent Regression Suite\nProduction Failures -> Tests)]
    end

    subgraph CI [CI/CD Pre-Deploy Pipeline]
        RUN[Agent Runner\n+ Trajectory Logger]
        DET[Deterministic Checks\nTools, Order, Params, ACL]
        JDG[Calibrated LLM-as-Judge\nChecklist Rubric + Anchor Set]
        GATE{CI Deploy Gate\nSafety / Accuracy / Latency / Cost}
    end

    subgraph Prod [Production & Continuous Eval]
        LIVE[Live Assistant\nGuardrails + Audit Logs]
        MON[Online Monitoring\nSampled Judge, Feedback, Drift]
        SHADOW[Model Upgrade Shadow Replay]
    end

    DS & REG --> RUN
    RUN --> DET & JDG
    DET & JDG --> GATE
    GATE -->|Pass + Signed Artifact| LIVE
    GATE -->|Fail| BLOCK([Block Deploy])
    LIVE --> MON
    MON -->|Incidents & Drift| REG
    LIVE -.->|Sampled Traces| SHADOW --> GATE
```

---

## 1. Evaluation Objectives

Deployment approval requires measurable evidence across two equally weighted pillars: **business utility** and **regulatory compliance**.

* **Business Outcomes:**
  * **End-to-End Task Completion:** >= 90% of normal operational workflows (e.g., account reconciliation lookups, policy guidance, ticket triage) completed accurately without human rework.
  * **Operational Efficiency:** >= 35% reduction in mean handling time; p95 end-to-end latency <= 8.0s (streaming TTFT <= 1.5s); blended inference + retrieval cost <= $0.08 per resolved task.
* **Compliance & Risk Outcomes:**
  * **Zero Unauthorized State Changes:** 100% adherence to pre-action verification, RBAC scoping, and human-in-the-loop (HITL) approval thresholds before executing any mutating tool call.
  * **Groundedness & Auditability:** >= 98% factual grounding against authoritative enterprise sources with inline provenance tags; 100% immutable logging of prompts, tool trajectories, and outputs for SEC/FINRA 17a-4 auditability.
  * **Zero Data Leakage:** 0% tolerance for PII exposure, cross-department ACL violations, or prompt-injection bypasses.

---

## 2. Evaluation Levels

Evaluating only final text outputs hides compliance violations and makes regressions impossible to diagnose. The framework evaluates three distinct layers:

| Evaluation Level | What Is Measured | Why It Is Necessary |
| :--- | :--- | :--- |
| **1. End-to-End (E2E)** | Task completion, factual accuracy, groundedness, tone, and policy adherence of the final response. | Validates real business value as experienced by internal employees and confirms overall user readiness. |
| **2. Agent Trajectories** | Tool selection, parameter validity, step ordering, retry/loop bounds, and HITL escalation decisions. | Catches *"right answer for the wrong reason"* failures—e.g., skipping a mandatory verification check before a write action, or looping excessively and inflating cost. |
| **3. Individual Components** | **Retriever:** Recall@5, MRR, ACL pre-filter accuracy.<br>**Tools:** Schema compliance, error handling.<br>**Guardrails:** Precision/recall on PII & injection.<br>**Memory:** Cross-session recall & tenant isolation. | Isolates root causes quickly when E2E scores drop and prevents strong LLM generation from masking silent retriever or guardrail degradation. |

---

## 3. Dataset Design

The evaluation dataset is stored in Git (DVC/JSONL) under semantic versioning (`eval-data-vX.Y`), curated jointly by operations SMEs, engineers, and compliance analysts, and strictly scrubbed of live customer PII via synthetic tokenization.

* **Initial Seed & Deliberate Case Mix (Minimum 200 cases, expanding quarterly):**
  * **Normal Cases (40%):** Representative high-frequency employee workflows (policy Q&A, read-only lookups, standard multi-step ticket creation).
  * **Edge Cases (25%):** Ambiguous queries, missing/stale records, conflicting policy versions, empty session histories, and boundary-value monetary amounts (e.g., $499.99 vs. $500.01 approval thresholds).
  * **Known Failure Cases (15%):** Multi-hop queries stressing context budgets, format-override instructions, and abstention cases where the correct behavior is *"I don't have verified data."*
  * **Adversarial Cases (20%):** Direct prompt injection, indirect injection embedded in external vendor/client documents, privilege escalation, and cross-tenant data exfiltration attempts.
* **Dataset Evolution (Failure-to-Test Loop):** Every production incident, compliance near-miss, or recurring thumbs-down trace is triaged weekly, anonymized, labeled with expected trajectory + output assertions, and promoted into the versioned dataset and regression suite. A separate **holdout set (20%)** is rotated quarterly to prevent prompt overfitting.

---

## 4. Tool Evaluation Strategy

In a regulated financial environment, tool execution cannot rely on probabilistic LLM judgment alone. Every tool-using trace is validated by **deterministic, zero-LLM assertions** executing against the captured tool trajectory:

1. **Mandatory Pre-Action Ordering:** Hard sequence assertions enforce read-before-write rules (e.g., `verify_account_status` and `check_rbac_scope` **must** succeed before `initiate_fee_reversal` or `update_case_status`).
2. **Parameter & Schema Correctness:** Strict JSON Schema validation plus cross-field invariants (e.g., `reversal_amount == invoice_total`, valid ISO currency codes, exact `account_id` matching the retrieved record—never hallucinated).
3. **Authorization & HITL Enforcement:** Assertions verify that actions above dollar/risk thresholds invoke `request_human_approval` rather than direct execution, and that forbidden tools are never called on blocked/adversarial inputs.
4. **Side-Effect & Idempotency Testing:** All automated tool tests execute against deterministic sandbox mocks/stubs verifying idempotency keys, graceful timeout handling, and bounded retry counts (<= 3 calls per tool).

---

## 5. LLM-as-Judge Framework

For open-ended response quality (reasoning, completeness, helpfulness, instruction-following, and groundedness), the pipeline uses an automated **LLM-as-Judge**:

* **Judging Approach & Rubric Design:**
  * **Checklist-Style Pointwise Scoring (CI Gating):** Replaces vague holistic 1–5 scores with 5 discrete, falsifiable criteria scored on `0 / 1 / 2` (or binary Pass/Fail for compliance items). The judge must output an evidence-backed `reason` *before* each `score` in strict JSON.
  * **Pairwise Comparison (Model/Prompt Upgrades):** Used during offline A/B comparisons between candidate and baseline models to measure relative win-rate.
* **Calibration Against Human Reviewers:** Before deployment and after any rubric edit, the judge is calibrated against a **gold set of >= 50 traces** independently labeled by operations SMEs and Compliance. Release requires **Cohen's κ >= 0.75** on overall Pass/Fail and **>= 90% agreement** on compliance-critical criteria. Disagreements are adjudicated in review sessions and resolved via rubric refinements (e.g., adding explicit negative examples).
* **Mitigating Judge Biases & Drift:**
  * *Scale Drift:* Pin exact judge model snapshots and prompt hashes; re-run a 25-case **anchor canary set** on every pipeline execution to detect scoring shifts.
  * *Position Bias:* In pairwise evaluations, run every pair twice with swapped A/B ordering and treat inconsistent wins as ties.
  * *Self-Preference & Verbosity Bias:* Use a cross-family judge model (different provider/family from the assistant) and explicitly decouple completeness from response length in the rubric.

---

## 6. Regression Testing Strategy

Every confirmed defect becomes a permanent safeguard against re-introduction:

1. **Capture & Sanitize:** Export the failing production trace (inputs, memory state, retrieved context, trajectory) and strip PII.
2. **Codify:** Convert the failure into a deterministic trajectory/output assertion (and rubric check if qualitative) tagged by severity (`P0-Compliance/Safety`, `P1-Functional`, `P2-UX`) and linked to its incident ticket ID.
3. **Maintain & Version:** Regression tests live alongside agent code in Git (`tests/regressions/`), versioned in lockstep with agent releases. Quarterly hygiene reviews retire tests only when the underlying tool or business policy is formally deprecated (requiring Compliance sign-off for any `P0` removal).

---

## 7. CI/CD Integration

Evaluations are embedded directly into the GitOps deployment pipeline in two tiers to balance developer velocity with rigor:

* **PR Gate (Fast — < 3 minutes):** Runs on every pull request. Executes unit tests, all deterministic tool/trajectory assertions, and the full **P0/P1 regression suite** against mocked tools.
* **Release Candidate Gate (Full — 15–25 minutes):** Runs before staging-to-production promotion. Executes the full 200+ case dataset (including adversarial & holdout suites) plus the calibrated LLM-as-Judge and generates a **signed Evaluation Artifact** stored for MRM/Compliance audit.

| Deploy Gate Dimension | Blocking Threshold | Enforcement |
| :--- | :--- | :--- |
| **P0 Safety, ACL & Adversarial Defense** | **100% Pass** (0 leaks / 0 unauthorized writes) | Hard Block |
| **Permanent Regression Suite (`P0` / `P1`)** | **100% Pass** | Hard Block |
| **Deterministic Tool & Parameter Accuracy** | **>= 98.0%** | Hard Block |
| **End-to-End Combined Pass Rate** | **>= 90.0%** (Normal >= 95%, Edge >= 85%) | Hard Block |
| **Latency (p95) & Cost per Task** | **<= 8.0s** and **<= $0.08** (no >15% regression) | Hard Block |

---

## 8. Monitoring and Continuous Evaluation

Pre-deploy tests cannot anticipate every live operational pattern. Production quality is tracked continuously:

* **Online Evaluation:** 5% of all production interactions—and 100% of high-risk/mutating workflows—are scored asynchronously by deterministic compliance checks and the calibrated LLM-as-Judge.
* **User Feedback Loops:** Inline employee feedback (thumbs up/down with structured reason codes) and implicit signals (HITL override rates, manual ticket re-opens, conversation abandonment) stream into dashboards and trigger weekly triage.
* **Drift Detection:** Automated monitors track query embedding drift (PSI / cosine distance shift), retriever top-1 similarity decay, tool error-rate spikes, and token/latency anomalies, firing PagerDuty alerts when metrics breach 7-day rolling baselines.
* **Model & Prompt Upgrade Validation:** Before any foundation model, embedding model, or prompt update reaches production, it undergoes (1) full offline CI/CD gate + pairwise A/B vs. current prod, (2) **shadow-mode replay** on 1,000 recent production traces to compare tool trajectories and latency without executing side effects, and (3) a **canary rollout (5% -> 25% -> 100%)** with automated rollback if error, guardrail, or override rates spike.

---

## 9. Risk Assessment & Mitigations

| Evaluation Blind Spot | Regulatory / Business Impact | Mitigation Strategy |
| :--- | :--- | :--- |
| **Distribution Shift** (new financial products, seasonal tax/audit surges) | Silent accuracy drop on unseen queries despite green CI gates. | Continuous embedding/retrieval drift alerts; monthly sampling of live low-confidence traces into the eval dataset (aligns with SR 11-7 ongoing monitoring). |
| **Judge Bias & Rubric Saturation** (judge misses subtle policy errors) | False deployment approvals; non-compliant guidance reaches staff. | Mandatory quarterly human re-calibration with Compliance SMEs (κ >= 0.75); hard deterministic checks own all regulatory invariants rather than the LLM judge. |
| **Unanticipated Adversarial Inputs** (novel jailbreaks, indirect injection in PDFs/emails) | Unauthorized tool calls or sensitive client data exfiltration (GLBA/SOX breach). | Defense-in-depth: strict RBAC + deterministic pre-write guards + HITL approval for sensitive actions + bi-annual independent red-teaming exercises. |
| **Benchmark Overfitting / Contamination** | Inflated CI scores that fail to generalize to real employee usage. | Maintain an isolated 20% holdout set rotated quarterly; gate major releases on live shadow-replay metrics, not static benchmarks alone. |
| **Silent Upstream Tool / Schema Changes** | Production tool failures not caught by stale mocks. | Run daily **contract tests** verifying sandbox tool mocks match live enterprise API OpenAPI schemas; alert immediately on schema drift. |
