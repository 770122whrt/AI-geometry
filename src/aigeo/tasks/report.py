"""Report writer with mandatory [#call_id] provenance verification against trace.jsonl."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from aigeo.agent import load_trace

# Matches both single [#call_1] and combined [#call_1, #call_2] references with broad call_id chars
CALL_REF_BRACKET_RE = re.compile(r"\[((?:#[^\]\s,]+(?:\s*,\s*)?)+)\]")
CALL_ID_ITEM_RE = re.compile(r"#([^\]\s,]+)")
# Matches signed or unsigned decimals like -0.4700, 1.37, 19.200, 0.0000001
MEASURED_NUM_RE = re.compile(r"(?<![A-Za-z0-9_#\.])(?:-)?\d+\.\d+(?![A-Za-z0-9_\.])")
# Markdown heading line (e.g. "## 1.1 Conclusion") or numbered outline prefix ("  2.1 Foo")
MD_HEADING_RE = re.compile(r"^\s*#{1,6}\s+")
MD_LIST_NUM_PREFIX_RE = re.compile(r"^(\s*(?:[-*+]\s+)?)\d+(?:\.\d+)+(?=\s)")
# Version / task tokens like "v1.0", "Task 04", "1.0m" handled cleanly; strip version tags only
VERSION_TAG_RE = re.compile(r"\bv\d+\.\d+(?:\.\d+)?\b", re.IGNORECASE)


def _extract_numeric_values(obj: Any) -> list[float]:
    """Recursively collect all numeric values stored in a tool details dict."""
    nums: list[float] = []
    if isinstance(obj, bool):
        return nums
    if isinstance(obj, (int, float)):
        nums.append(float(obj))
    elif isinstance(obj, dict):
        for v in obj.values():
            nums.extend(_extract_numeric_values(v))
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            nums.extend(_extract_numeric_values(v))
    return nums


def _extract_call_refs(line: str) -> list[str]:
    refs: list[str] = []
    for bracket in CALL_REF_BRACKET_RE.findall(line):
        refs.extend(CALL_ID_ITEM_RE.findall(bracket))
    return refs


def _extract_measured_decimals(line: str) -> list[str]:
    """Extract decimal numbers while ignoring Markdown headings, list outlines, and version tags."""
    stripped = line.strip()
    if not stripped:
        return []
    # Strip Markdown heading prefix + section numbers like "## 1.1 结论" -> "结论"
    work = line
    if MD_HEADING_RE.match(work):
        work = MD_HEADING_RE.sub("", work)
        work = MD_LIST_NUM_PREFIX_RE.sub(r"\1", work)
    else:
        work = MD_LIST_NUM_PREFIX_RE.sub(r"\1", work)
    work = VERSION_TAG_RE.sub("", work)
    # Strip call refs so dotted call IDs (e.g. [#call.1.2]) are not parsed as decimals
    work = CALL_REF_BRACKET_RE.sub("", work)
    return MEASURED_NUM_RE.findall(work)


def _precision_tolerance(num_str: str, abs_tol: float | None) -> float:
    """Compute rounding-aware tolerance from the printed decimal places of num_str.

    If abs_tol is explicitly passed, use it directly. Otherwise, allow half of the last printed
    decimal place (0.5 * 10^-d + 1e-9):
    - 4.18879 (5 dp) -> tol = 5e-6 + 1e-9 (catches 4.188782 drift!)
    - 0.0000001 (7 dp) -> tol = 5e-8 + 1e-9 (catches 0.0 rounding bug!)
    - 1.20 (2 dp) -> tol = 5e-3 + 1e-9 (allows legitimate 2-dp LLM rounding of 1.1962!)
    """
    if abs_tol is not None:
        return abs_tol
    frac = num_str.split(".", 1)[1]
    decimals = len(frac)
    return 0.5 * (10.0 ** (-decimals)) + 1e-9


def verify_report_provenance_from_details(
    report_md: str,
    details_by_id: dict[str, dict[str, Any]],
    *,
    source_label: str = "trace",
    abs_tol: float | None = None,
) -> dict[str, Any]:
    """Verify every [#call_id] reference and decimal number against an in-memory details map."""
    checked_refs = 0
    checked_numbers = 0

    for line_no, line in enumerate(report_md.splitlines(), start=1):
        refs = _extract_call_refs(line)
        decimals = _extract_measured_decimals(line)
        if not refs and not decimals:
            continue

        for cid in refs:
            if cid not in details_by_id:
                raise ValueError(
                    f"Line {line_no}: referenced call_id '[#{cid}]' not found in {source_label}."
                )
            checked_refs += 1

        if not decimals:
            continue

        if not refs:
            raise ValueError(
                f"Line {line_no}: decimal value(s) {decimals} missing [#call_id]: {line!r}"
            )

        pool: list[float] = []
        for cid in refs:
            pool.extend(_extract_numeric_values(details_by_id[cid]))

        for num_str in decimals:
            val = float(num_str)
            tol = _precision_tolerance(num_str, abs_tol)
            if not any(abs(val - ref_val) <= tol for ref_val in pool):
                raise ValueError(
                    f"Line {line_no}: value {num_str} not backed by details of {refs} "
                    f"(tol={tol:.2e}, available values: {sorted({round(x, 7) for x in pool})})."
                )
            checked_numbers += 1

    return {"checked_refs": checked_refs, "checked_numbers": checked_numbers}


def make_finish_provenance_validator(
    *,
    abs_tol: float | None = None,
):
    """Build a `validate_finish` callback for `agent_loop` so live LLMs self-correct citations."""

    def _validate(report_md: str, details_by_id: dict[str, dict[str, Any]]) -> str | None:
        try:
            verify_report_provenance_from_details(
                report_md,
                details_by_id,
                source_label="prior tool calls",
                abs_tol=abs_tol,
            )
            return None
        except ValueError as exc:
            return str(exc)

    return _validate


def verify_report_provenance(
    report_md: str,
    trace_path: Path | str,
    *,
    abs_tol: float | None = None,
) -> dict[str, Any]:
    """Verify every [#call_id] reference exists in trace.jsonl and decimal numbers on
    referenced lines appear in the referenced tool call's details payload.

    Raises ValueError if any referenced call_id is missing or any decimal number cannot be traced.
    """
    events = load_trace(trace_path)
    details_by_id: dict[str, dict[str, Any]] = {}
    for ev in events:
        if ev.get("type") == "tool_execution_end":
            payload = ev.get("payload", {})
            if not payload.get("is_error", False):
                details_by_id[str(payload["call_id"])] = dict(payload.get("details", {}))

    return verify_report_provenance_from_details(
        report_md,
        details_by_id,
        source_label=str(trace_path),
        abs_tol=abs_tol,
    )
