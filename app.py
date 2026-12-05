from __future__ import annotations
import json
import pandas as pd
import streamlit as st
from spec_tac_tool.config import settings
from spec_tac_tool.data.repository import DatasetRepository
from spec_tac_tool.governance.plan_store import PlanStore, GovernanceError
from spec_tac_tool.governance.followup_classifier import classify_followup_request, FollowupType
from spec_tac_tool.schemas.analysis_plan import AnalysisPlan
from spec_tac_tool.schemas.request import AnalysisRequest, StudyContext
from spec_tac_tool.schemas.common import StudyDesign
from spec_tac_tool.services.workflow import WorkflowService
from spec_tac_tool.services.execution import ExecutionService
from spec_tac_tool.services.session_restore import restore_latest_project_context
st.set_page_config(page_title="SPEC-TAC TOOL", page_icon="🧪", layout="wide")
st.title("🧪 SPEC-TAC TOOL")
st.subheader("Agentic AI-powered statistical research assistant")
st.caption("Plan first • Explicit approval • Deterministic statistics • Transparent exploratory analysis")
# Local SQLite-backed services; Streamlit and FastAPI share the same database configuration.
datasets = DatasetRepository()
plans = PlanStore()
workflow = WorkflowService(datasets, plans)
executor = ExecutionService(plans, datasets)
if "dataset_id" not in st.session_state:
    st.session_state.dataset_id = None
if "draft_plan_id" not in st.session_state:
    st.session_state.draft_plan_id = None
if "locked_plan_id" not in st.session_state:
    st.session_state.locked_plan_id = None
if "locked_plan_version" not in st.session_state:
    st.session_state.locked_plan_version = 1
if "last_execution" not in st.session_state:
    st.session_state.last_execution = None
if "exploratory_plan" not in st.session_state:
    st.session_state.exploratory_plan = None
if "exploratory_execution" not in st.session_state:
    st.session_state.exploratory_execution = None

# Restore the latest stored project context once per fresh Streamlit session.
# This is read-only: it loads saved plans/runs and never re-executes statistics.
if "project_context_restored" not in st.session_state:
    st.session_state.project_context_restored = True
    try:
        restored_context = restore_latest_project_context(plans)
        for state_key, state_value in restored_context.items():
            st.session_state[state_key] = state_value
    except Exception as exc:
        st.session_state.project_context_restore_error = str(exc)

with st.sidebar:
    st.header("Project status")
    st.write("LLM provider:", settings.llm_provider or "none (local mode)")
    st.write("Database:", str(settings.database_path))
    ledger_ok, ledger_error = plans.verify_ledger()
    st.write("Audit ledger:", "✅ valid" if ledger_ok else f"⚠️ {ledger_error}")
    if st.session_state.get("project_context_restore_error"):
        st.warning(f"Saved project context could not be restored: {st.session_state.project_context_restore_error}")
    elif st.session_state.get("project_context_restored") and st.session_state.get("locked_plan_id"):
        st.caption(f"Restored saved plan: {st.session_state.locked_plan_id} · latest exploratory history loaded when available")
    st.caption("Do not upload confidential or identifiable data to a free-tier LLM. Only dataset metadata is sent for plan drafting; raw rows remain local.")
    st.divider()
    st.markdown("**API:** `uvicorn spec_tac_tool.api:app --reload`\n\n**API docs:** `http://127.0.0.1:8000/docs`")
pages = st.tabs(["1 · Upload & profile", "2 · Draft & lock plan", "3 · Execute & report", "4 · Exploratory history", "5 · Experiments"])
with pages[0]:
    st.header("Upload a dataset")
    uploaded = st.file_uploader("Upload a CSV file", type=["csv"])
    if uploaded is not None and st.button("Save dataset and profile", type="primary"):
        try:
            record = datasets.save_upload(uploaded.name, uploaded.getvalue())
            st.session_state.dataset_id = record["dataset_id"]
            st.session_state.draft_plan_id = None
            st.session_state.locked_plan_id = None
            st.session_state.last_execution = None
            st.session_state.exploratory_plan = None
            st.session_state.exploratory_execution = None
            st.success(f"Uploaded {record['file_name']} — dataset ID {record['dataset_id']}")
        except Exception as exc:
            st.error(str(exc))
    available = datasets.list_datasets()
    if available:
        ids = [item["dataset_id"] for item in available]
        labels = {item["dataset_id"]: f"{item['file_name']} · {item['dataset_id'][:8]} · {item['created_at'][:10]}" for item in available}
        selected = st.selectbox("Or select a previously uploaded dataset", ids,
                                index=ids.index(st.session_state.dataset_id) if st.session_state.dataset_id in ids else 0,
                                format_func=lambda value: labels[value])
        st.session_state.dataset_id = selected
    if st.session_state.dataset_id:
        try:
            profile = workflow.profile(st.session_state.dataset_id)
            metadata = profile["dataset"]
            frame_record = datasets.get(st.session_state.dataset_id)
            st.success(f"Active dataset: {metadata['file_name']} · SHA-256 `{metadata['sha256'][:18]}…`")
            col_a, col_b, col_c = st.columns(3)
            col_a.metric("Rows", profile["profile"]["row_count"])
            col_b.metric("Columns", profile["profile"]["column_count"])
            col_c.metric("Duplicate rows", profile["profile"]["duplicate_row_count"])
            st.dataframe(pd.DataFrame(profile["profile"]["columns"]), use_container_width=True, hide_index=True)
            with st.expander("Group counts (metadata only)"):
                import spec_tac_tool.data.profiler as profiler
                frame = pd.read_csv(frame_record["file_path"])
                possible = [c for c in frame.columns if frame[c].nunique(dropna=True) <= 30]
                if possible:
                    group_col = st.selectbox("Categorical column", possible)
                    st.json(profiler.group_counts(frame, group_col))
                else:
                    st.info("No low-cardinality columns detected.")
            st.info("Pre-analysis profiling intentionally does not calculate correlations, significance tests, or outcome associations.")
        except Exception as exc:
            st.error(f"Could not profile dataset: {exc}")
with pages[1]:
    st.header("Research question and study context")
    if not st.session_state.dataset_id:
        st.info("Upload or select a dataset first.")
    else:
        question = st.text_area("Research question", placeholder="Example: Compare sales uplift across the campaign groups.", height=100)
        design_labels = {
            "Unknown / not specified": StudyDesign.UNKNOWN.value,
            "Independent groups": StudyDesign.INDEPENDENT.value,
            "Paired measurements": StudyDesign.PAIRED.value,
            "Repeated measurements": StudyDesign.REPEATED.value,
            "Observational": StudyDesign.OBSERVATIONAL.value,
            "Experimental": StudyDesign.EXPERIMENTAL.value,
        }
        design_label = st.selectbox("Study design", list(design_labels.keys()), index=0)
        design = design_labels[design_label]
        independent_confirmed = st.checkbox("I confirm that observations used in independent-group comparisons are independent", value=False,
                                            disabled=design in {"paired", "repeated", "unknown"})
        unit = st.text_input("Unit of analysis (e.g., participant, transaction, account)", placeholder="For this synthetic dataset: observation", help="For controlled_multi_hypothesis_v1.csv, each row represents one synthetic observation. Enter: observation.")
        already_explored = st.checkbox("I have already inspected outcome results or explored alternatives", value=False)
        study_notes = st.text_area("Additional design context (randomization, sampling, pairing, etc.)", height=70)
        correction = st.selectbox("Planned correction method", ["holm", "bonferroni", "fdr_bh", "none"], index=0)
        alpha = st.number_input("Significance level (alpha)", min_value=0.001, max_value=0.2, value=0.05, step=0.005, format="%.3f")
        if st.button("Draft analysis plan", type="primary", disabled=len(question.strip()) < 8):
            try:
                context = StudyContext(design=design, unit_of_analysis=unit or None,
                    independent_observations_confirmed=independent_confirmed if design not in {"paired", "repeated", "unknown"} else None,
                    already_explored_outcomes=already_explored, notes=study_notes or None)
                request = AnalysisRequest(dataset_id=st.session_state.dataset_id, research_question=question,
                                          study_context=context, preferred_correction=correction, alpha=alpha)
                draft = workflow.draft(request)
                st.session_state.draft_plan_id = draft["plan"]["plan_id"]
                st.session_state.draft_payload = draft["plan"]
                st.session_state.draft_warnings = draft["warnings"]
                st.success("Plan drafted by the LangGraph workflow. Review it before locking.")
            except Exception as exc:
                st.error(str(exc))
        if st.session_state.draft_plan_id:
            st.subheader("Draft plan — review before approval")
            for warning in st.session_state.get("draft_warnings", []):
                st.warning(warning)
            try:
                current_draft = plans.get_draft(st.session_state.draft_plan_id)
                plan_text = st.text_area("Review/edit the complete plan JSON", value=current_draft.model_dump_json(indent=2), height=430,
                                         help="You may adjust hypotheses, columns, group values, method and family membership. The server validates the complete plan before locking.")
                if st.button("Save draft edits"):
                    edited = AnalysisPlan.model_validate_json(plan_text)
                    plans.update_draft(edited, change_note="User edited plan in Streamlit review form")
                    st.success("Draft edits saved. The plan is still unlocked.")
                if st.button("I approve this plan — LOCK CONFIRMATORY PLAN", type="primary"):
                    edited = AnalysisPlan.model_validate_json(plan_text)
                    plans.update_draft(edited, change_note="Final user edits before explicit approval")
                    locked, digest = plans.lock_draft(st.session_state.draft_plan_id, approved_by="streamlit_user")
                    st.session_state.locked_plan_id = locked.plan_id
                    st.session_state.locked_plan_version = locked.version
                    st.session_state.last_execution = None
                    st.session_state.exploratory_plan = None
                    st.session_state.exploratory_execution = None
                    st.success(f"Plan locked. SHA-256: {digest}")
                    st.warning("This locked version cannot be edited or deleted. Changes after results are visible must be recorded as exploratory versions.")
            except Exception as exc:
                st.error(f"Plan validation/locking failed: {exc}")
with pages[2]:
    st.header("Confirmatory execution and report")
    if st.session_state.locked_plan_id:
        st.write(f"Locked plan: `{st.session_state.locked_plan_id}` · version {st.session_state.locked_plan_version}")
        if st.button("Run locked analysis", type="primary"):
            try:
                st.session_state.last_execution = executor.run(st.session_state.locked_plan_id, st.session_state.locked_plan_version)
                st.success("Execution completed. Inspect the audit status before interpreting results.")
            except Exception as exc:
                st.error(str(exc))
        execution = st.session_state.get("last_execution")
        if execution:
            run = execution["run"]
            st.metric("Inference audit", "PASSED" if run["audit"]["passed"] else "FAILED")
            if run["results"]:
                rows = []
                for result in run["results"]:
                    rows.append({"Hypothesis": result["hypothesis_id"], "Method": result["method_id"],
                                 "Statistic": result["statistic"], "Raw p": result["raw_p_value"],
                                 "Adjusted p": result["adjusted_p_value"], "Reject H0": result["rejected"],
                                 "Effect size": result["effect_size"]["value"] if result["effect_size"] else None,
                                 "CI": (f"[{result['confidence_interval']['lower']:.4g}, {result['confidence_interval']['upper']:.4g}]"
                                        if result["confidence_interval"] else "Not available")})
                st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
            for finding in run["audit"]["findings"]:
                if finding["severity"] == "error": st.error(f"{finding['code']}: {finding['message']}")
                else: st.info(f"{finding['code']}: {finding['message']}")
            st.download_button("Download Markdown report", execution["report_markdown"],
                               file_name=f"SPEC_TAC_{run['classification']}_{run['run_id'][:8]}.md", mime="text/markdown")
            with st.expander("Pre-declared diagnostics and tool execution errors"):
                st.json({"diagnostics": execution["diagnostics"], "execution_errors": execution["execution_errors"]})
    else:
        st.info("Draft, review and explicitly lock an analysis plan before running confirmatory inference.")
with pages[3]:
    st.header("Post-result requests and exploratory versions")
    if not st.session_state.locked_plan_id:
        st.info("Lock and run a confirmatory plan before creating an exploratory version.")
    else:
        followup_text = st.text_area("Describe your follow-up request", placeholder="Example: Explore whether the effect differs by age group.", height=80)
        st.caption("A change to hypotheses, outcomes, subgroups, exclusions, covariates or methods is exploratory by default after results are visible.")
        patch_text = st.text_area("Optional plan-change JSON patch (advanced)", value="{}", height=100,
                                  help="Example: {\"hypotheses\": [...], \"correction_families\": [...]} — submit a complete valid replacement for every changed nested object.")
        if st.button("Classify follow-up and record it", disabled=len(followup_text.strip()) < 3):
            try:
                kind = classify_followup_request(followup_text)
                plans.record_followup_request(st.session_state.locked_plan_id, st.session_state.locked_plan_version,
                                              followup_text, kind.value)
                if kind == FollowupType.EXPLORATORY_CHANGE:
                    patch = json.loads(patch_text or "{}")
                    exp_plan, digest = plans.create_exploratory_version(
                        st.session_state.locked_plan_id, change_request=followup_text,
                        exploratory_reason="Requested after the confirmatory analysis was locked; not confirmatory evidence.",
                        plan_changes=patch)
                    st.session_state.exploratory_plan = exp_plan.model_dump(mode="json")
                    # A new plan must never display a report from a previous exploratory version.
                    st.session_state.exploratory_execution = None
                    st.success(f"Recorded EXPLORATORY version {exp_plan.version}. Hash: {digest}")
                elif kind == FollowupType.REPRODUCIBILITY_RERUN:
                    result = executor.run(st.session_state.locked_plan_id, st.session_state.locked_plan_version)
                    st.session_state.last_execution = result
                    st.success("Re-ran the same locked plan. No plan changes were made.")
                else:
                    st.info("Classified as explanation/formatting. The locked plan remains unchanged.")
            except Exception as exc:
                st.error(str(exc))
        if st.session_state.exploratory_plan:
            exp = st.session_state.exploratory_plan
            st.subheader(f"Exploratory plan v{exp['version']}")
            st.json(exp)
            if st.button("Run exploratory version"):
                try:
                    st.session_state.exploratory_execution = executor.run(exp["plan_id"], exp["version"])
                    st.success("Exploratory analysis executed and stored separately.")
                except Exception as exc:
                    st.error(str(exc))
            if st.session_state.get("exploratory_execution"):
                st.markdown(st.session_state.exploratory_execution["report_markdown"])
                st.download_button("Download exploratory report", st.session_state.exploratory_execution["report_markdown"],
                                   file_name="SPEC_TAC_exploratory_report.md", mime="text/markdown")
        st.subheader("Version and event history")
        st.dataframe(pd.DataFrame(plans.list_versions(st.session_state.locked_plan_id)), use_container_width=True, hide_index=True)
        st.dataframe(pd.DataFrame(plans.list_runs(st.session_state.locked_plan_id)), use_container_width=True, hide_index=True)
        with st.expander("Append-only audit events"):
            st.json(plans.list_events(st.session_state.locked_plan_id))
with pages[4]:
    st.header("Reproducible benchmark experiments")
    st.markdown("These are local deterministic experiments. They do not need a Gemini/Groq key and do not imply publication results.")
    col1, col2, col3 = st.columns(3)
    reps = col1.number_input("Replicates", min_value=10, max_value=5000, value=100, step=10)
    n = col2.number_input("Observations per group", min_value=10, max_value=5000, value=80, step=10)
    method = col3.selectbox("Correction", ["holm", "bonferroni", "fdr_bh", "none"])
    eff = st.number_input("Non-null mean difference", min_value=0.0, max_value=3.0, value=0.5, step=0.1)
    if st.button("Run synthetic calibration pilot"):
        try:
            from spec_tac_tool.evaluation.run_experiments import run_calibration
            with st.spinner("Running local simulation..."):
                result = run_calibration(replicates=int(reps), n_per_group=int(n), effect_size=float(eff), correction=method)
            st.session_state.calibration_result = result
            st.success("Pilot finished. This is a generated experiment artifact, not a pre-existing result.")
        except Exception as exc:
            st.error(str(exc))
    if st.session_state.get("calibration_result"):
        result = st.session_state.calibration_result
        st.json({k: v for k, v in result.items() if k not in {"raw_replicates"}})
        st.download_button("Download raw calibration results", json.dumps(result, indent=2),
                           file_name="synthetic_calibration_pilot.json", mime="application/json")
    st.markdown("P-Bench is supported through a task-mapping manifest. Tasks are intentionally not included or auto-counted until each task is mapped to a method that reproduces the benchmark's reference implementation.")
