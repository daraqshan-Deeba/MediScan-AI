"""Multi-agent Orchestrator implemented with LangGraph (with fallback linear runner)."""

from __future__ import annotations

from typing import Any, Callable, Optional, TypedDict

from PIL import Image

from agents.explainer import generate_explanation
from agents.extractor import extract_label_from_image
from agents.safety_guard import run_safety_guard
from agents.verifier import verify_extraction
from schemas.label import (
    AgentStepTrace,
    DrugLookupResult,
    ExpiryStatusResult,
    ImageQualityResult,
    MedicineLabel,
    SafetyCheckResult,
    VerificationResult,
)
from tools.drug_lookup import lookup_drug_info
from tools.expiry import check_expiry
from tools.image_quality import check_image_quality


class ScanPipelineState(TypedDict, total=False):
    image: Any
    file_size_bytes: int
    language: str
    skip_quality_gate: bool
    prefer_online_lookup: bool
    use_llm_safety_audit: bool
    attempt: int
    max_retries: int
    retry_hint: str
    quality: ImageQualityResult
    label: MedicineLabel
    verification: VerificationResult
    expiry: ExpiryStatusResult
    lookup: DrugLookupResult
    draft_explanation: str
    safety: SafetyCheckResult
    needs_retake: bool
    retake_message: str
    error: str
    traces: list[AgentStepTrace]


def _append_trace(
    state: ScanPipelineState,
    step: str,
    agent: str,
    status: str,
    detail: str,
) -> list[AgentStepTrace]:
    traces = list(state.get("traces") or [])
    traces.append(AgentStepTrace(step=step, agent=agent, status=status, detail=detail))
    return traces


def run_scan_pipeline(
    *,
    image: Image.Image,
    file_size_bytes: int = 0,
    language: str = "English",
    skip_quality_gate: bool = False,
    prefer_online_lookup: bool = True,
    use_llm_safety_audit: bool = False,
    max_retries: int = 2,
    extractor_fn: Callable[[Image.Image, str], MedicineLabel] = extract_label_from_image,
    lookup_fn: Callable[[Optional[str], bool], DrugLookupResult] = lookup_drug_info,
) -> ScanPipelineState:
    """Execute the MediScan AI agent workflow using LangGraph."""
    initial_state: ScanPipelineState = {
        "image": image,
        "file_size_bytes": file_size_bytes,
        "language": language,
        "skip_quality_gate": skip_quality_gate,
        "prefer_online_lookup": prefer_online_lookup,
        "use_llm_safety_audit": use_llm_safety_audit,
        "attempt": 0,
        "max_retries": max_retries,
        "retry_hint": "",
        "needs_retake": False,
        "retake_message": "",
        "traces": [],
    }

    def node_quality(state: ScanPipelineState) -> ScanPipelineState:
        quality = check_image_quality(state["image"], state.get("file_size_bytes", 0))
        if not quality.passed and not state.get("skip_quality_gate", False):
            traces = _append_trace(
                state,
                "1. Image Quality Gate",
                "check_image_quality",
                "blocked",
                quality.guidance,
            )
            return {
                "quality": quality,
                "needs_retake": True,
                "retake_message": quality.guidance,
                "traces": traces,
            }
        status = "completed" if quality.passed else "warning"
        detail = (
            f"Passed ({quality.width}x{quality.height}, blur={quality.blur_score}, "
            f"brightness={quality.brightness})"
            if quality.passed
            else f"Overridden by user despite issues: {', '.join(quality.issues)}"
        )
        traces = _append_trace(state, "1. Image Quality Gate", "check_image_quality", status, detail)
        return {"quality": quality, "needs_retake": False, "traces": traces}

    def node_extract(state: ScanPipelineState) -> ScanPipelineState:
        attempt = state.get("attempt", 0) + 1
        hint = state.get("retry_hint", "")
        try:
            label = extractor_fn(state["image"], hint)
            traces = _append_trace(
                state,
                f"2. Vision Extraction (Attempt {attempt})",
                "Vision Extractor",
                "retried" if attempt > 1 else "completed",
                f"Brand={label.brand_name or 'null'}, Generic={label.generic_name or 'null'}, "
                f"Exp={label.expiry_date or 'null'}, Legibility={label.legibility}",
            )
            return {"attempt": attempt, "label": label, "traces": traces}
        except Exception as exc:
            traces = _append_trace(
                state,
                f"2. Vision Extraction (Attempt {attempt})",
                "Vision Extractor",
                "blocked",
                str(exc),
            )
            return {"attempt": attempt, "error": str(exc), "traces": traces}

    def node_verify(state: ScanPipelineState) -> ScanPipelineState:
        label = state["label"]
        attempt = state.get("attempt", 1)
        max_r = state.get("max_retries", 2)
        verif = verify_extraction(label, attempt=attempt, max_retries=max_r)
        if verif.needs_retry:
            traces = _append_trace(
                state,
                "3. Verification & Reflection",
                "Verifier / Critic",
                "retried",
                "; ".join(verif.issues),
            )
            return {"verification": verif, "retry_hint": verif.retry_hint, "traces": traces}
        if verif.needs_retake:
            traces = _append_trace(
                state,
                "3. Verification & Reflection",
                "Verifier / Critic",
                "blocked",
                verif.retry_hint,
            )
            return {
                "verification": verif,
                "needs_retake": True,
                "retake_message": verif.retry_hint,
                "traces": traces,
            }
        detail = "All checks passed." if not verif.issues else f"Passed with notes: {'; '.join(verif.issues)}"
        traces = _append_trace(state, "3. Verification & Reflection", "Verifier / Critic", "completed", detail)
        return {"verification": verif, "traces": traces}

    def node_expiry(state: ScanPipelineState) -> ScanPipelineState:
        label = state["label"]
        expiry = check_expiry(label.expiry_date)
        traces = _append_trace(
            state,
            "4. Deterministic Expiry Check",
            "check_expiry (code)",
            "warning" if expiry.status in {"Expired", "Expiring within 30 days", "Unknown"} else "completed",
            f"{expiry.status}: {expiry.message}",
        )
        return {"expiry": expiry, "traces": traces}

    def node_lookup(state: ScanPipelineState) -> ScanPipelineState:
        label = state["label"]
        query = label.generic_name or label.brand_name
        lookup = lookup_fn(query, state.get("prefer_online_lookup", True))
        traces = _append_trace(
            state,
            "5. Trusted Drug Lookup",
            "Lookup Agent",
            "completed" if lookup.found else "warning",
            f"Query='{query or ''}' -> {lookup.source}",
        )
        return {"lookup": lookup, "traces": traces}

    def node_explain(state: ScanPipelineState) -> ScanPipelineState:
        draft = generate_explanation(
            state["label"],
            state["expiry"],
            state["lookup"],
            language=state.get("language", "English"),
        )
        traces = _append_trace(
            state,
            "6. Plain-Language Explanation",
            "Explainer",
            "completed",
            f"Generated explanation in {state.get('language', 'English')}.",
        )
        return {"draft_explanation": draft, "traces": traces}

    def node_safety(state: ScanPipelineState) -> ScanPipelineState:
        expiry = state["expiry"]
        safety = run_safety_guard(
            state.get("draft_explanation", ""),
            language=state.get("language", "English"),
            is_expired=(expiry.status == "Expired"),
            grounded_context={
                "label": state["label"].model_dump(),
                "lookup": state["lookup"].model_dump(),
            },
            use_llm_audit=state.get("use_llm_safety_audit", False),
        )
        status = "completed" if safety.is_safe else "warning"
        detail = (
            "Safety rules verified and disclaimer attached."
            if safety.is_safe
            else f"Safety Guard adjusted output: {'; '.join(safety.violations)}"
        )
        traces = _append_trace(state, "7. Safety Guard", "Safety Guard", status, detail)
        return {"safety": safety, "traces": traces}

    def route_after_quality(state: ScanPipelineState) -> str:
        return "end" if state.get("needs_retake") else "extract"

    def route_after_extract(state: ScanPipelineState) -> str:
        return "end" if state.get("error") else "verify"

    def route_after_verify(state: ScanPipelineState) -> str:
        verif = state.get("verification")
        if verif and verif.needs_retry:
            return "extract"
        if verif and verif.needs_retake:
            return "end"
        return "expiry"

    try:
        from langgraph.graph import END, StateGraph

        graph = StateGraph(ScanPipelineState)
        graph.add_node("quality", node_quality)
        graph.add_node("extract", node_extract)
        graph.add_node("verify", node_verify)
        graph.add_node("expiry", node_expiry)
        graph.add_node("lookup", node_lookup)
        graph.add_node("explain", node_explain)
        graph.add_node("safety", node_safety)

        graph.set_entry_point("quality")
        graph.add_conditional_edges("quality", route_after_quality, {"extract": "extract", "end": END})
        graph.add_conditional_edges("extract", route_after_extract, {"verify": "verify", "end": END})
        graph.add_conditional_edges(
            "verify",
            route_after_verify,
            {"extract": "extract", "expiry": "expiry", "end": END},
        )
        graph.add_edge("expiry", "lookup")
        graph.add_edge("lookup", "explain")
        graph.add_edge("explain", "safety")
        graph.add_edge("safety", END)

        compiled = graph.compile()
        return compiled.invoke(initial_state)
    except ImportError:
        # Clean fallback if langgraph is not installed in a minimal environment
        state = dict(initial_state)
        state.update(node_quality(state))
        if state.get("needs_retake"):
            return state
        while True:
            state.update(node_extract(state))
            if state.get("error"):
                return state
            state.update(node_verify(state))
            verif = state["verification"]
            if verif.needs_retry:
                continue
            if verif.needs_retake:
                return state
            break
        state.update(node_expiry(state))
        state.update(node_lookup(state))
        state.update(node_explain(state))
        state.update(node_safety(state))
        return state
