# Arsitektur & Panduan Evaluasi — Praktikum Prompt Engineering LLM

Dokumen ini menjelaskan komponen perangkat lunak di folder `src/`, `prompts/`, `data/`, dan `tests/`, serta cara mereproduksi eksperimen menggunakan Ollama lokal maupun API *OpenAI-compatible*.

## 1. Alur Pipeline Evaluasi

```text
data/test_samples.json  ──┐
                          ├──► src/run_api_ollama.py (opsional, LLM live)
prompts/v1..v4_*.txt    ──┘              │
                                         ▼
                              outputs/v1..v4/S1..S5.txt
                                         │
                                         ▼
                                src/compile_runs.py
                                         │
                                         ▼
                                outputs/raw_runs.json
                                         │
                                         ▼
                                  src/evaluate.py
                                         │
                                         ▼
                          outputs/evaluation_summary.json
```

## 2. Rincian Modul Kode (`src/`)

| Modul | Peran Utama |
| :--- | :--- |
| `src/compile_runs.py` | Menggabungkan 20 file keluaran mentah (`outputs/v1..v4/S1..S5.txt`) menjadi satu berkas teragregasi `outputs/raw_runs.json`. |
| `src/evaluate.py` | Memvalidasi keluaran mentah secara ketat menggunakan `json.loads()` (tanpa membersihkan *markdown fence*), mengecek tepat 5 kunci skema baku, tipe data, nilai `level` yang diizinkan, serta membandingkan *exact match* & akurasi per-field terhadap *ground truth*. |
| `src/run_api_ollama.py` | Runner opsional berbasis Python Standard Library (`urllib.request`) untuk mengeksekusi ulang prompt V1–V4 pada **Ollama** lokal atau endpoint **OpenAI-compatible** dengan `temperature=0.0` khusus pada V4. |

## 3. Spesifikasi Skema Keluaran Wajib

Setiap keluaran LLM harus berupa satu objek JSON murni dengan tepat 5 kunci:
- `timestamp`: `string` (ISO-8601 bila lengkap atau format syslog asli bila tanpa tahun) atau `null`.
- `level`: salah satu dari `DEBUG`, `INFO`, `WARN`, `ERROR`, `FATAL`, atau `UNKNOWN`.
- `service`: `string` atau `null`.
- `error_code`: `string` atau `null`.
- `retryable`: `boolean` (`true` / `false`).

## 4. Menjalankan Ulang Eksperimen Secara Live

1. Salin `.env.example` menjadi `.env` dan sesuaikan variabel lingkungan (jangan pernah meng-commit `.env`).
2. Jalankan dengan **Ollama lokal**:
   ```bash
   python -m src.run_api_ollama --provider ollama --model llama3.1
   ```
3. Atau dengan **API OpenAI-compatible**:
   ```bash
   python -m src.run_api_ollama --provider openai --model gpt-4o-mini
   ```
4. Kompilasi ulang dan hitung metrik:
   ```bash
   python -m src.compile_runs
   python -m src.evaluate
   ```

## 5. Pengujian Otomatis

Verifikasi integritas logika evaluator menggunakan `unittest`:

```bash
python -m unittest discover -s tests -v
```
