from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

ROOT = Path.cwd()
SEARCH_ROOTS = [ROOT / "artifacts" / "experiment_results"]

ALIASES = {
    "replicate_count": {"replicates", "n_replicates", "num_replicates", "replicate_count", "n_runs", "num_runs"},
    "seed": {"seed", "random_seed", "base_seed", "simulation_seed"},
    "software_version": {"software_version", "tool_version", "version", "spec_tac_tool_version"},
    "python_version": {"python_version", "python"},
    "scipy_version": {"scipy_version"},
    "numpy_version": {"numpy_version"},
    "statsmodels_version": {"statsmodels_version"},
    "alpha": {"alpha", "significance_level"},
    "correction": {"correction", "correction_method", "method"},
    "family_size": {"family_size", "n_hypotheses", "hypothesis_count"},
    "n_per_group": {"n_per_group", "sample_size_per_group", "group_size"},
    "outcome_correlation": {"outcome_correlation", "correlation", "rho"},
    "sigma_a": {"sigma_a", "sd_a", "sigma_group_a"},
    "sigma_b": {"sigma_b", "sd_b", "sigma_group_b"},
    "effect_size": {"effect_size", "effect", "standardized_effect"},
    "fwer": {"fwer", "fwer_estimate", "familywise_error_rate"},
    "fdr": {"fdr", "mean_fdr", "mean_false_discovery_rate"},
    "power": {"power", "mean_power"},
    "null_test_false_rejection_rate": {"null_test_false_rejection_rate", "null_false_rejection_rate"},
    "welch_ci_coverage": {"welch_ci_coverage", "ci_coverage", "confidence_interval_coverage"},
    "hedges_g_error": {"hedges_g_mean_absolute_error", "hedges_g_mae", "effect_size_mae"},
}
KEY_TO_LABEL = {alias: label for label, aliases in ALIASES.items() for alias in aliases}
METRIC_KEYWORDS = ("fwer", "fdr", "power", "coverage", "error", "mae", "false_rejection")


def compact(value: Any, limit: int = 180) -> str:
    if isinstance(value, (dict, list)):
        rendered = json.dumps(value, ensure_ascii=False, sort_keys=True)
    else:
        rendered = repr(value)
    return rendered if len(rendered) <= limit else rendered[: limit - 3] + "..."


def summarize(path: Path) -> list[str]:
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    try:
        obj = json.loads(raw.decode("utf-8"))
    except Exception as exc:
        return [f"FILE: {path.relative_to(ROOT)}", f"STATUS: JSON_READ_ERROR {type(exc).__name__}: {exc}"]

    lines = [
        f"FILE: {path.relative_to(ROOT)}",
        f"BYTES: {len(raw)}",
        f"SHA256: {digest}",
        f"TOP_LEVEL_TYPE: {type(obj).__name__}",
    ]
    if isinstance(obj, dict):
        lines.append("TOP_LEVEL_KEYS: " + ", ".join(sorted(map(str, obj.keys()))))
    elif isinstance(obj, list):
        lines.append(f"TOP_LEVEL_LIST_LENGTH: {len(obj)}")

    found: dict[str, list[str]] = {label: [] for label in ALIASES}
    list_sizes: list[str] = []

    def walk(value: Any, prefix: str = "$", depth: int = 0) -> None:
        if depth > 7:
            return
        if isinstance(value, dict):
            for key, child in value.items():
                key_text = str(key)
                norm = key_text.strip().lower().replace("-", "_").replace(" ", "_")
                label = KEY_TO_LABEL.get(norm)
                if label and not isinstance(child, (dict, list)):
                    found[label].append(f"{prefix}.{key_text}={compact(child)}")
                elif any(word in norm for word in METRIC_KEYWORDS) and not isinstance(child, (dict, list)):
                    found["other_metrics"].append(f"{prefix}.{key_text}={compact(child)}")
                if isinstance(child, list) and any(token in norm for token in ("replicate", "result", "record", "run")):
                    first_keys = sorted(map(str, child[0].keys())) if child and isinstance(child[0], dict) else []
                    list_sizes.append(f"{prefix}.{key_text}: length={len(child)}, first_item_keys={first_keys}")
                walk(child, f"{prefix}.{key_text}", depth + 1)
        elif isinstance(value, list):
            # Inspect only the first few objects for structural metadata; never dump task-level rows.
            for i, child in enumerate(value[:3]):
                if isinstance(child, (dict, list)):
                    walk(child, f"{prefix}[{i}]", depth + 1)

    found["other_metrics"] = []
    walk(obj)
    for label, entries in found.items():
        if entries:
            lines.append(label.upper() + ":")
            lines.extend("  " + entry for entry in entries[:12])
            if len(entries) > 12:
                lines.append(f"  ... {len(entries) - 12} additional matching fields omitted")
    if list_sizes:
        lines.append("ARRAY_COUNTS:")
        lines.extend("  " + item for item in list_sizes[:12])
    return lines


def main() -> int:
    files: list[Path] = []
    for root in SEARCH_ROOTS:
        if root.exists():
            files.extend(p for p in root.rglob("*.json") if "5000" in p.name.lower())
    files = sorted(set(files))

    print("========== SPEC-TAC SIMULATION ARTIFACT AUDIT ==========")
    print(f"Repository: {ROOT}")
    print(f"Matching JSON artifacts (*5000*.json): {len(files)}")
    if not files:
        print("No matching files found under artifacts/experiment_results.")
        print("No files were modified.")
        return 0

    for path in files:
        print("\n" + "-" * 78)
        print("\n".join(summarize(path)))

    print("\n========== END AUDIT ==========")
    print("This is a metadata/aggregate-field inventory only; it does not validate calculations or regenerate experiments.")
    print("No files were modified. No API calls were made.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())