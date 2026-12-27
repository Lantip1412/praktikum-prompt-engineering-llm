"""Skrip runner opsional untuk menjalankan ulang eksperimen V1-V4 via Ollama / API.

Mendukung kontrol parameter generasi (termasuk temperature=0.0 pada V4)
menggunakan pustaka standar Python tanpa dependensi eksternal.
Kredensial dibaca hanya dari variabel lingkungan / file .env lokal dan
tidak pernah dicetak ke terminal maupun disimpan ke file log output.
"""

from __future__ import annotations

import argparse
import json
import os
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROMPT_FILES: dict[str, tuple[Path, float | None]] = {
    "V1": (Path("prompts/v1_zero_shot.txt"), None),
    "V2": (Path("prompts/v2_structured_schema.txt"), None),
    "V3": (Path("prompts/v3_role_few_shot.txt"), None),
    "V4": (Path("prompts/v4_optimized_verified.txt"), 0.0),
}


def load_local_env(env_path: Path = Path(".env")) -> None:
    """Memuat pasangan KEY=VALUE dari file .env lokal jika tersedia."""
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def call_ollama(prompt: str, model: str, base_url: str, temperature: float | None) -> str:
    payload: dict[str, Any] = {
        "model": model,
        "prompt": prompt,
        "stream": False,
    }
    if temperature is not None:
        payload["options"] = {"temperature": temperature}
    req = urllib.request.Request(
        f"{base_url.rstrip('/')}/api/generate",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return str(data.get("response", ""))


def call_openai_compatible(
    prompt: str,
    model: str,
    base_url: str,
    api_key: str,
    temperature: float | None,
) -> str:
    payload: dict[str, Any] = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
    }
    if temperature is not None:
        payload["temperature"] = temperature
    req = urllib.request.Request(
        f"{base_url.rstrip('/')}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return str(data["choices"][0]["message"]["content"])


def run_all(provider: str, out_dir: Path) -> Path:
    load_local_env()
    samples_doc = json.loads(Path("data/test_samples.json").read_text(encoding="utf-8"))
    samples = samples_doc["samples"]

    runs: dict[str, list[dict[str, Any]]] = {}
    model_used = ""

    for version, (prompt_path, temp) in PROMPT_FILES.items():
        template = prompt_path.read_text(encoding="utf-8")
        version_dir = out_dir / version.lower()
        version_dir.mkdir(parents=True, exist_ok=True)
        runs[version] = []

        for sample in samples:
            rendered = template.replace("{log_input}", sample["raw_log"])
            if provider == "ollama":
                model_used = os.environ.get("OLLAMA_MODEL", "llama3.2")
                base_url = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
                raw_output = call_ollama(rendered, model_used, base_url, temp)
            elif provider == "openai_compatible":
                model_used = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
                base_url = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")
                api_key = os.environ.get("OPENAI_API_KEY", "")
                if not api_key:
                    raise RuntimeError("Variabel lingkungan OPENAI_API_KEY belum diset.")
                raw_output = call_openai_compatible(
                    rendered, model_used, base_url, api_key, temp
                )
            else:
                raise ValueError(f"Provider tidak didukung: {provider}")

            (version_dir / f"{sample['id']}.txt").write_text(raw_output, encoding="utf-8")
            runs[version].append(
                {
                    "sample_id": sample["id"],
                    "temperature": "default" if temp is None else temp,
                    "raw_output": raw_output,
                }
            )

    bundle = {
        "metadata": {
            "provider": provider,
            "model": model_used,
            "executed_at_utc": datetime.now(timezone.utc).isoformat(),
            "v4_temperature": 0.0,
        },
        "runs": runs,
    }
    raw_runs_path = out_dir / "raw_runs.json"
    raw_runs_path.write_text(json.dumps(bundle, indent=2, ensure_ascii=False), encoding="utf-8")
    return raw_runs_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Jalankan eksperimen prompt V1-V4 ke LLM.")
    parser.add_argument(
        "--provider",
        choices=["ollama", "openai_compatible"],
        default=os.environ.get("LLM_PROVIDER", "ollama"),
    )
    parser.add_argument("--out-dir", type=Path, default=Path("outputs"))
    args = parser.parse_args()
    out_file = run_all(args.provider, args.out_dir)
    print(f"Eksekusi selesai. Raw output tersimpan di: {out_file}")


if __name__ == "__main__":
    main()
