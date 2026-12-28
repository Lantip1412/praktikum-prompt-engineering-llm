# Praktikum Prompt Engineering Terukur — Kasus A (Log Server ke JSON)

Paket dokumentasi dan kode evaluasi otomatis untuk praktikum peningkatan kualitas keluaran *Large Language Model* (LLM) melalui 4 tahap iterasi prompt (**V1 Zero-Shot → V2 Struktur & Skema → V3 Role & Few-Shot → V4 Verifikasi, Fallback & Parameter `temperature = 0.0`**).

- **Identitas:** `Mahasiswa Praktikum` — `000000000` (`Teknik Informatika` — data identitas pribadi disamarkan untuk publikasi repositori)
- **Laporan Lengkap:** Lihat [`LAPORAN_PRAKTIKUM.md`](LAPORAN_PRAKTIKUM.md)
- **Dokumentasi Teknis & Panduan Runner:** Lihat [`docs/ARSITEKTUR_DAN_PANDUAN_EVALUASI.md`](docs/ARSITEKTUR_DAN_PANDUAN_EVALUASI.md)

## Ringkasan Hasil Evaluasi (5 Sampel × 4 Iterasi = 20 Uji)

| Versi | Lolos `json.loads()` | Valid Skema & Tipe (5 Kunci) | Akurasi Penuh (*Exact Match*) | Akurasi Per-Field (25 Field) | *Edge Case* Tepat |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **V1** | 0/5 (0.0%) | 0/5 (0.0%) | 0/5 (0.0%) | 0/25 (0.0%) | 0/2 |
| **V2** | 5/5 (100.0%) | 5/5 (100.0%) | 3/5 (60.0%) | 23/25 (92.0%) | 1/2 |
| **V3** | 5/5 (100.0%) | 5/5 (100.0%) | 3/5 (60.0%) | 22/25 (88.0%) | 1/2 |
| **V4** | 5/5 (100.0%) | 5/5 (100.0%) | 5/5 (100.0%) | 25/25 (100.0%) | 2/2 |

## Struktur Repositori

```text
.
├── LAPORAN_PRAKTIKUM.md        # Laporan praktikum lengkap (siap kumpul)
├── README.md                   # Ringkasan repositori & panduan verifikasi
├── .env.example                # Templat konfigurasi lokal (tanpa rahasia)
├── .gitignore                  # Mengecualikan .env dan artefak sementara
├── data/
│   ├── test_samples.json       # 5 sampel input sintetis + ground truth
│   └── test_samples.txt        # Versi teks mentah dataset uji
├── prompts/
│   ├── v1_zero_shot.txt        # Prompt V1 (Baseline Zero-Shot)
│   ├── v2_structured_schema.txt# Prompt V2 (+Struktur, Skema & Delimiter """)
│   ├── v3_role_few_shot.txt    # Prompt V3 (+Role Senior SRE & 2 Few-Shot)
│   └── v4_optimized_verified.txt # Prompt V4 (+Verifikasi, Fallback & temp=0.0)
├── outputs/
│   ├── v1/ .. v4/              # 20 file raw output mentah LLM (S1..S5)
│   ├── raw_runs.json           # Agregasi 20 raw output mentah
│   └── evaluation_summary.json # Hasil metrik evaluasi otomatis
├── src/
│   ├── compile_runs.py         # Agregasi raw output ke raw_runs.json
│   ├── evaluate.py             # Validator json.loads(), skema & metrik
│   └── run_api_ollama.py       # Runner opsional untuk Ollama / API (temp=0.0)
└── tests/
    └── test_evaluate.py        # 7 unit test otomatis (unittest)
```

## Cara Menjalankan Verifikasi Lokal

Tidak memerlukan instalasi pustaka pihak ketiga (100% Python Standard Library):

```powershell
python -m unittest discover -s tests -v
python -m src.compile_runs
python -m src.evaluate
```

## Privasi & Keamanan

- Seluruh 5 sampel log uji adalah **data sintetis/dummy** tanpa data pribadi (*PII*), IP produksi, maupun kredensial.
- File `.env` dikecualikan melalui `.gitignore` dan tidak ada API key yang disimpan di repositori ini.
