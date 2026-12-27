"""Utilitas untuk mengagregasi file raw output outputs/v1..v4/S1..S5.txt ke outputs/raw_runs.json."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path


def build_raw_runs(outputs_dir: Path = Path("outputs")) -> Path:
    versions = ["V1", "V2", "V3", "V4"]
    sample_ids = ["S1", "S2", "S3", "S4", "S5"]
    runs: dict[str, list[dict[str, object]]] = {}

    for version in versions:
        v_dir = outputs_dir / version.lower()
        entries = []
        for sid in sample_ids:
            raw_text = (v_dir / f"{sid}.txt").read_text(encoding="utf-8")
            entries.append(
                {
                    "sample_id": sid,
                    "temperature_target": 0.0 if version == "V4" else "default",
                    "raw_output_file": f"outputs/{version.lower()}/{sid}.txt",
                    "raw_output": raw_text,
                }
            )
        runs[version] = entries

    payload = {
        "metadata": {
            "execution_mode": "Isolated single-turn LLM subagent calls (same underlying model across V1-V4)",
            "model_label": "Gemini (Antigravity isolated runner, consistent across all 20 runs)",
            "temperature_note": (
                "V1-V3 dijalankan dengan parameter default; V4 menyertakan aturan verifikasi langkah "
                "internal dan fallback eksplisit serta target konfigurasi temperature=0.0 "
                "(terimplementasi langsung pada src/run_api_ollama.py untuk eksekusi ulang via Ollama/API)."
            ),
            "compiled_at_utc": datetime.now(timezone.utc).isoformat(),
        },
        "runs": runs,
    }
    target = outputs_dir / "raw_runs.json"
    target.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return target


if __name__ == "__main__":
    out = build_raw_runs()
    print(f"Berhasil menyusun {out}")
