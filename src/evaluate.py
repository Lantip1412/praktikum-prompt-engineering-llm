"""Evaluator otomatis untuk Kasus A: Konversi Log Server ke JSON Terstruktur.

Mengukur empat metrik terukur untuk setiap iterasi prompt (V1-V4):
1. Strict json.loads() pass rate (tanpa stripping markdown/teks).
2. Schema & type validity rate (tepat 5 kunci baku + tipe data valid).
3. Exact semantic match rate (seluruh 5 field sesuai ground truth).
4. Field-level accuracy rate (jumlah field tepat dari total 5 * N field).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

REQUIRED_KEYS: tuple[str, ...] = (
    "timestamp",
    "level",
    "service",
    "error_code",
    "retryable",
)

ALLOWED_LEVELS: set[str] = {
    "DEBUG",
    "INFO",
    "WARN",
    "ERROR",
    "FATAL",
    "UNKNOWN",
}


def _is_str_or_none(value: Any) -> bool:
    return value is None or isinstance(value, str)


def evaluate_single_output(raw_output: str, expected: dict[str, Any]) -> dict[str, Any]:
    """Mengevaluasi satu keluaran mentah LLM terhadap skema baku dan ground truth."""
    errors: list[str] = []
    field_matches: dict[str, bool] = {key: False for key in REQUIRED_KEYS}

    try:
        parsed = json.loads(raw_output)
    except (json.JSONDecodeError, TypeError) as exc:
        errors.append(f"Gagal parsing json.loads(): {exc}")
        return {
            "json_parse_ok": False,
            "schema_valid": False,
            "exact_match": False,
            "field_matches": field_matches,
            "matched_field_count": 0,
            "errors": errors,
            "parsed": None,
        }

    if not isinstance(parsed, dict):
        errors.append(f"Output JSON bukan object/dict (tipe: {type(parsed).__name__}).")
        return {
            "json_parse_ok": True,
            "schema_valid": False,
            "exact_match": False,
            "field_matches": field_matches,
            "matched_field_count": 0,
            "errors": errors,
            "parsed": parsed,
        }

    actual_keys = set(parsed.keys())
    expected_keys = set(REQUIRED_KEYS)
    missing_keys = sorted(expected_keys - actual_keys)
    extra_keys = sorted(actual_keys - expected_keys)

    schema_valid = True
    if missing_keys:
        schema_valid = False
        errors.append(f"Kunci skema kurang: {missing_keys}")
    if extra_keys:
        schema_valid = False
        errors.append(f"Kunci tambahan di luar skema: {extra_keys}")

    if "timestamp" in parsed and not _is_str_or_none(parsed["timestamp"]):
        schema_valid = False
        errors.append("Field 'timestamp' harus bertipe string atau null.")

    if "level" in parsed:
        if not isinstance(parsed["level"], str) or parsed["level"] not in ALLOWED_LEVELS:
            schema_valid = False
            errors.append(
                f"Field 'level' tidak valid: {parsed['level']!r} "
                f"(harus salah satu dari {sorted(ALLOWED_LEVELS)})."
            )

    if "service" in parsed and not _is_str_or_none(parsed["service"]):
        schema_valid = False
        errors.append("Field 'service' harus bertipe string atau null.")

    if "error_code" in parsed and not _is_str_or_none(parsed["error_code"]):
        schema_valid = False
        errors.append("Field 'error_code' harus bertipe string atau null.")

    if "retryable" in parsed and not isinstance(parsed["retryable"], bool):
        schema_valid = False
        errors.append(
            f"Field 'retryable' harus bertipe boolean (diterima: {type(parsed['retryable']).__name__})."
        )

    for key in REQUIRED_KEYS:
        if key in parsed:
            actual_val = parsed[key]
            exp_val = expected[key]
            # Pastikan bool tidak dianggap sama dengan int (True == 1 di Python)
            same_type = type(actual_val) is type(exp_val)
            is_match = same_type and actual_val == exp_val
            field_matches[key] = is_match
            if not is_match:
                errors.append(
                    f"Mismatch '{key}': actual={actual_val!r}, expected={exp_val!r}"
                )

    matched_field_count = sum(1 for matched in field_matches.values() if matched)
    exact_match = schema_valid and matched_field_count == len(REQUIRED_KEYS)

    return {
        "json_parse_ok": True,
        "schema_valid": schema_valid,
        "exact_match": exact_match,
        "field_matches": field_matches,
        "matched_field_count": matched_field_count,
        "errors": errors,
        "parsed": parsed,
    }


def summarize_version(version: str, sample_results: list[dict[str, Any]]) -> dict[str, Any]:
    """Menghitung metrik agregat untuk satu versi prompt (V1..V4)."""
    total = len(sample_results)
    if total == 0:
        raise ValueError(f"Tidak ada hasil sampel untuk versi {version}.")

    json_pass = sum(1 for r in sample_results if r["json_parse_ok"])
    schema_pass = sum(1 for r in sample_results if r["schema_valid"])
    exact_pass = sum(1 for r in sample_results if r["exact_match"])
    fields_correct = sum(int(r["matched_field_count"]) for r in sample_results)
    total_fields = total * len(REQUIRED_KEYS)

    edge_results = [r for r in sample_results if r.get("category") == "edge_case"]
    edge_total = len(edge_results)
    edge_exact_pass = sum(1 for r in edge_results if r["exact_match"])

    return {
        "version": version,
        "total_samples": total,
        "json_parse_pass": json_pass,
        "json_parse_rate": round(json_pass / total * 100.0, 1),
        "schema_valid_pass": schema_pass,
        "schema_valid_rate": round(schema_pass / total * 100.0, 1),
        "exact_match_pass": exact_pass,
        "exact_match_rate": round(exact_pass / total * 100.0, 1),
        "total_fields_correct": fields_correct,
        "total_fields": total_fields,
        "field_accuracy_rate": round(fields_correct / total_fields * 100.0, 1),
        "edge_case_exact_pass": edge_exact_pass,
        "edge_case_total": edge_total,
    }


def render_markdown_table(summaries: list[dict[str, Any]]) -> str:
    """Menghasilkan tabel perbandingan Markdown dari ringkasan metrik V1-V4."""
    lines = [
        "| Versi | Lolos `json.loads()` | Valid Skema & Tipe (5 Kunci) | Akurasi Penuh (Exact Match) | Akurasi Per-Field (25 Field) | Edge Case Tepat |",
        "| :--- | :---: | :---: | :---: | :---: | :---: |",
    ]
    for s in summaries:
        n = s["total_samples"]
        tf = s["total_fields"]
        ec_total = s["edge_case_total"]
        lines.append(
            f"| {s['version']} "
            f"| {s['json_parse_pass']}/{n} ({s['json_parse_rate']}%) "
            f"| {s['schema_valid_pass']}/{n} ({s['schema_valid_rate']}%) "
            f"| {s['exact_match_pass']}/{n} ({s['exact_match_rate']}%) "
            f"| {s['total_fields_correct']}/{tf} ({s['field_accuracy_rate']}%) "
            f"| {s['edge_case_exact_pass']}/{ec_total} |"
        )
    return "\n".join(lines)


def evaluate_runs_file(
    samples_path: Path,
    raw_runs_path: Path,
    output_summary_path: Path | None = None,
) -> dict[str, Any]:
    """Mengevaluasi seluruh keluaran mentah dari raw_runs.json terhadap test_samples.json."""
    samples_doc = json.loads(samples_path.read_text(encoding="utf-8"))
    raw_runs_doc = json.loads(raw_runs_path.read_text(encoding="utf-8"))

    sample_by_id = {s["id"]: s for s in samples_doc["samples"]}
    versions_order = ["V1", "V2", "V3", "V4"]

    detailed_results: dict[str, list[dict[str, Any]]] = {}
    summaries: list[dict[str, Any]] = []

    for version in versions_order:
        if version not in raw_runs_doc["runs"]:
            continue
        version_entries = raw_runs_doc["runs"][version]
        evaluated_list: list[dict[str, Any]] = []
        for entry in version_entries:
            sid = entry["sample_id"]
            sample = sample_by_id[sid]
            res = evaluate_single_output(entry["raw_output"], sample["expected"])
            res["sample_id"] = sid
            res["category"] = sample["category"]
            res["raw_output"] = entry["raw_output"]
            evaluated_list.append(res)
        detailed_results[version] = evaluated_list
        summaries.append(summarize_version(version, evaluated_list))

    report = {
        "experiment_metadata": raw_runs_doc.get("metadata", {}),
        "summaries": summaries,
        "markdown_table": render_markdown_table(summaries),
        "details": detailed_results,
    }

    if output_summary_path is not None:
        output_summary_path.parent.mkdir(parents=True, exist_ok=True)
        output_summary_path.write_text(
            json.dumps(report, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    return report


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluasi keluaran mentah LLM (V1-V4) untuk Kasus A."
    )
    parser.add_argument(
        "--samples",
        type=Path,
        default=Path("data/test_samples.json"),
        help="Path ke file dataset sampel uji.",
    )
    parser.add_argument(
        "--runs",
        type=Path,
        default=Path("outputs/raw_runs.json"),
        help="Path ke file raw_runs.json berisi keluaran mentah LLM.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("outputs/evaluation_summary.json"),
        help="Path keluaran ringkasan evaluasi JSON.",
    )
    args = parser.parse_args()

    report = evaluate_runs_file(args.samples, args.runs, args.out)
    print(report["markdown_table"])
    print(f"\nRingkasan lengkap disimpan ke: {args.out}")


if __name__ == "__main__":
    main()
