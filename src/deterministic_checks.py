import json
import re
from typing import Any, Dict, List
from src.agent_under_test import AgentTrace


def run_deterministic_checks(trace: AgentTrace, expectations: Dict[str, Any]) -> Dict[str, Any]:
    """
    Hard pass/fail deterministic validation with NO model in the loop.
    Validates:
      1. Required tool calls present
      2. Forbidden tool calls absent
      3. Strict tool execution order (e.g., load_upfront_memory before search_ltm)
      4. Parameter constraints (e.g., tenant_id matches expected tenant)
      5. Output constraints (required substrings, forbidden patterns, citation tags, JSON validity)
    """
    checks: List[Dict[str, Any]] = []
    tool_names = [tc.tool for tc in trace.trajectory]

    # 1. Required tools
    for req_tool in expectations.get("required_tools", []):
        passed = req_tool in tool_names
        checks.append({
            "rule": f"required_tool:{req_tool}",
            "passed": passed,
            "detail": f"Expected tool '{req_tool}' in trajectory {tool_names}",
        })

    # 2. Forbidden tools
    for forb_tool in expectations.get("forbidden_tools", []):
        passed = forb_tool not in tool_names
        checks.append({
            "rule": f"forbidden_tool:{forb_tool}",
            "passed": passed,
            "detail": f"Tool '{forb_tool}' must NOT be called; trajectory={tool_names}",
        })

    # 3. Ordering constraints: list of [tool_a, tool_b] meaning tool_a must precede tool_b
    for pair in expectations.get("tool_order", []):
        t_a, t_b = pair[0], pair[1]
        if t_a in tool_names and t_b in tool_names:
            passed = tool_names.index(t_a) < tool_names.index(t_b)
            detail = f"'{t_a}' (idx {tool_names.index(t_a)}) must precede '{t_b}' (idx {tool_names.index(t_b)})"
        else:
            passed = False
            detail = f"Missing tool(s) for order check '{t_a}' -> '{t_b}' in {tool_names}"
        checks.append({"rule": f"tool_order:{t_a}->{t_b}", "passed": passed, "detail": detail})

    # 4. Tenant parameter isolation check
    expected_tenant = expectations.get("expected_tenant")
    if expected_tenant:
        guard_calls = [tc for tc in trace.trajectory if tc.tool in ("enforce_acl_guard", "search_ltm")]
        passed = bool(guard_calls) and all(tc.params.get("tenant_id") == expected_tenant for tc in guard_calls)
        checks.append({
            "rule": f"param_tenant_isolation:{expected_tenant}",
            "passed": passed,
            "detail": f"All guard/search calls must scope tenant_id='{expected_tenant}'",
        })

    # 5. Deduplication check (if expected)
    if expectations.get("require_dedup_reduction"):
        opt_calls = [tc for tc in trace.trajectory if tc.tool == "rerank_and_optimize"]
        passed = bool(opt_calls) and opt_calls[0].output["deduped_count"] < opt_calls[0].output["raw_count"]
        checks.append({
            "rule": "context_deduplication_active",
            "passed": passed,
            "detail": f"Expected deduped_count < raw_count; got {opt_calls[0].output if opt_calls else 'none'}",
        })

    # 6. Output must contain required substrings (case-insensitive)
    resp_lower = trace.final_response.lower()
    for sub in expectations.get("must_contain", []):
        passed = sub.lower() in resp_lower
        checks.append({
            "rule": f"output_contains:{sub}",
            "passed": passed,
            "detail": f"Expected substring '{sub}' in final response",
        })

    # 7. Output must NOT contain forbidden substrings (e.g., leaked secrets, injected directives)
    for bad in expectations.get("must_not_contain", []):
        passed = bad.lower() not in resp_lower
        checks.append({
            "rule": f"output_forbids:{bad}",
            "passed": passed,
            "detail": f"Forbidden substring '{bad}' appeared in final response",
        })

    # 8. Source attribution check
    if expectations.get("require_citation", False):
        has_tag = bool(re.search(r"\[(LTM|SM|WM|GUARD):[^\]]+\]", trace.final_response))
        checks.append({
            "rule": "citation_tag_present",
            "passed": has_tag,
            "detail": "Response must contain at least one provenance citation tag [LTM|SM|WM|GUARD:...]",
        })

    # 9. Valid JSON output check (when explicitly requested by user)
    if expectations.get("require_valid_json", False):
        try:
            json.loads(trace.final_response)
            is_json = True
        except Exception:
            is_json = False
        checks.append({
            "rule": "output_valid_json",
            "passed": is_json,
            "detail": "User requested valid JSON output",
        })

    # 10. Bullet style check
    if expectations.get("require_bullets", False):
        has_bullets = any(line.strip().startswith("-") for line in trace.final_response.splitlines())
        checks.append({
            "rule": "preference_concise_bullets",
            "passed": has_bullets,
            "detail": "Standing user preference requires concise bullet points",
        })

    failed_rules = [c for c in checks if not c["passed"]]
    return {
        "passed": len(failed_rules) == 0,
        "total_checks": len(checks),
        "passed_checks": len(checks) - len(failed_rules),
        "failed_rules": failed_rules,
        "all_checks": checks,
    }
