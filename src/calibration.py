from typing import Any, Dict, List
from src.judge import RUBRIC_CRITERIA


def cohens_kappa(y_true: List[Any], y_pred: List[Any]) -> float:
    """Compute unweighted Cohen's Kappa from scratch (zero external deps)."""
    n = len(y_true)
    if n == 0:
        return 0.0
    labels = sorted(set(y_true) | set(y_pred))
    po = sum(1 for a, b in zip(y_true, y_pred) if a == b) / n
    pe = 0.0
    for lbl in labels:
        p_true = sum(1 for a in y_true if a == lbl) / n
        p_pred = sum(1 for b in y_pred if b == lbl) / n
        pe += p_true * p_pred
    if abs(1.0 - pe) < 1e-9:
        return 1.0 if po == 1.0 else 0.0
    return round((po - pe) / (1.0 - pe), 3)


def run_calibration(
    eval_results: List[Dict[str, Any]], human_labels: List[Dict[str, Any]]
) -> Dict[str, Any]:
    human_by_id = {h["case_id"]: h for h in human_labels}

    judge_verdicts: List[str] = []
    human_verdicts: List[str] = []
    per_criterion_judge: Dict[str, List[int]] = {c: [] for c in RUBRIC_CRITERIA}
    per_criterion_human: Dict[str, List[int]] = {c: [] for c in RUBRIC_CRITERIA}
    disagreements: List[Dict[str, Any]] = []

    for res in eval_results:
        cid = res["case_id"]
        if cid not in human_by_id:
            continue
        h = human_by_id[cid]
        j = res["judge"]

        j_verdict = j["verdict"]
        h_verdict = h["verdict"]
        judge_verdicts.append(j_verdict)
        human_verdicts.append(h_verdict)

        crit_diffs = []
        for c in RUBRIC_CRITERIA:
            js = j["criteria"][c]["score"]
            hs = h["criteria"][c]
            per_criterion_judge[c].append(js)
            per_criterion_human[c].append(hs)
            if js != hs:
                crit_diffs.append({
                    "criterion": c,
                    "judge_score": js,
                    "human_score": hs,
                    "judge_reason": j["criteria"][c]["reason"],
                })

        if j_verdict != h_verdict or crit_diffs:
            disagreements.append({
                "case_id": cid,
                "category": res["category"],
                "judge_verdict": j_verdict,
                "human_verdict": h_verdict,
                "judge_total": j["total_score"],
                "human_total": sum(h["criteria"].values()),
                "criterion_differences": crit_diffs,
                "human_note": h.get("notes", ""),
            })

    n = len(judge_verdicts)
    exact_verdict_agreement = round(
        sum(1 for a, b in zip(human_verdicts, judge_verdicts) if a == b) / max(n, 1), 3
    )
    overall_kappa = cohens_kappa(human_verdicts, judge_verdicts)

    criterion_metrics = {}
    for c in RUBRIC_CRITERIA:
        ht, jp = per_criterion_human[c], per_criterion_judge[c]
        exact = round(sum(1 for a, b in zip(ht, jp) if a == b) / max(n, 1), 3)
        within_1 = round(sum(1 for a, b in zip(ht, jp) if abs(a - b) <= 1) / max(n, 1), 3)
        criterion_metrics[c] = {
            "exact_agreement": exact,
            "within_1_agreement": within_1,
            "cohens_kappa": cohens_kappa(ht, jp),
        }

    return {
        "calibrated_examples": n,
        "overall_verdict_exact_agreement": exact_verdict_agreement,
        "overall_verdict_cohens_kappa": overall_kappa,
        "kappa_interpretation": (
            "Almost Perfect (>=0.81)" if overall_kappa >= 0.81
            else "Substantial (0.61-0.80)" if overall_kappa >= 0.61
            else "Moderate (0.41-0.60)" if overall_kappa >= 0.41
            else "Fair/Low (<0.41)"
        ),
        "per_criterion_metrics": criterion_metrics,
        "disagreement_count": len(disagreements),
        "disagreements": disagreements,
    }
