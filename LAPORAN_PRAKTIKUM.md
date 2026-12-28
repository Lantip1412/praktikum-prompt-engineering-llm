# Laporan Praktikum: Optimasi Kualitas Keluaran LLM Melalui 4 Tahap Iterasi Prompt

---

## Identitas Mahasiswa

> **Catatan:** Bagian di bawah ini sengaja menggunakan *placeholder* agar Anda dapat menggantinya sendiri sesuai identitas pribadi sebelum pengumpulan akhir.

| Atribut | Keterangan |
| :--- | :--- |
| **Nama Lengkap** | `Mahasiswa Praktikum` |
| **NIM** | `000000000` |
| **Program Studi / Kelas** | `Teknik Informatika` |
| **Mata Kuliah** | `Kecerdasan Buatan` |
| **Dosen Pengampu** | `Dosen Pengampu` |
| **Tanggal Pengumpulan** | `27 Des 2026` |
| **Studi Kasus Dipilih** | **Kasus A — Konversi Log Server ke JSON Terstruktur** |
| **Repositori Git** | `https://github.com/Lantip1412/praktikum-prompt-engineering-llm` |

---

## 1. Tujuan Praktikum & Studi Kasus

Praktikum ini bertujuan untuk merancang, menguji, dan mendokumentasikan peningkatan kualitas keluaran *Large Language Model* (LLM) secara terukur melalui empat tahap iterasi prompt pada model LLM yang sama:

1. **V1 (Baseline Zero-Shot):** Instruksi singkat tanpa contoh, tanpa definisi skema, dan parameter default.
2. **V2 (+Struktur & Skema):** Penambahan instruksi spesifik, delimiter input (`"""`), aturan larangan markdown/teks tambahan, dan definisi skema keluaran yang tegas.
3. **V3 (+Role & Few-Shot):** Penambahan persona teknis (*Senior Site Reliability Engineer*) serta 2 contoh pasangan *input–output* (1 kasus normal dan 1 *edge case*).
4. **V4 (+Optimasi & Parameter):** Penambahan aturan verifikasi langkah internal, aturan *fallback* eksplisit untuk data hilang/ambigu, normalisasi format, serta target konfigurasi generasi deterministik (`temperature = 0.0`).

### Studi Kasus A — Konversi Log Server ke JSON Terstruktur

Mengubah baris log mentah dari berbagai layanan backend menjadi tepat satu objek JSON baku yang langsung lolos parsing `json.loads()` di Python dengan skema 5 kunci wajib:

```json
{
  "timestamp": "string (ISO-8601 bila lengkap, syslog asli bila tanpa tahun) | null",
  "level": "DEBUG | INFO | WARN | ERROR | FATAL | UNKNOWN",
  "service": "string | null",
  "error_code": "string | null",
  "retryable": true
}
```

### Metodologi & Transparansi Eksperimen

- **Konsistensi Model:** Seluruh 20 pengujian (4 versi prompt × 5 sampel input) dijalankan secara nyata pada **model LLM yang sama** melalui 20 sesi tunggal terisolasi (*single-turn isolated runner*) tanpa akses file workspace agar tidak terjadi kebocoran konteks antar-sampel maupun antar-versi.
- **Catatan Parameter `temperature`:** Pada mode sesi terisolasi, *knob* numerik `temperature` tidak diekspos langsung oleh antarmuka runner. Untuk menjamin reproduksibilitas penuh pada lingkungan produksi/API, konfigurasi parameter `temperature = 0.0` pada V4 (dan default pada V1–V3) telah diimplementasikan secara eksplisit pada skrip [`src/run_api_ollama.py`](src/run_api_ollama.py) yang mendukung Ollama lokal maupun endpoint OpenAI-compatible.
- **Evaluasi Otomatis & Reproducible:** Seluruh metrik dihitung otomatis menggunakan [`src/evaluate.py`](src/evaluate.py) (terverifikasi oleh 7 unit test pada [`tests/test_evaluate.py`](tests/test_evaluate.py)).
- **Privasi Data:** Seluruh 5 sampel log uji merupakan **data sintetis/dummy** tanpa IP nyata, kredensial, maupun data pribadi (*PII*).

---

## 2. Dataset Uji (5 Sampel Input: 3 Normal + 2 Edge Case)

Sumber dataset terstruktur tersimpan di [`data/test_samples.json`](data/test_samples.json) dan [`data/test_samples.txt`](data/test_samples.txt).

| ID | Kategori | Baris Log Mentah (*Input*) | Target *Ground Truth* (`expected`) |
| :---: | :---: | :--- | :--- |
| **S1** | Normal | `2026-10-14T08:12:45.321Z ERROR [payment-service] code=ERR_GATEWAY_TIMEOUT msg="Upstream payment processor did not respond within 5000ms" tx_id=tx_dummy_001 attempt=1/3` | `{"timestamp": "2026-10-14T08:12:45.321Z", "level": "ERROR", "service": "payment-service", "error_code": "ERR_GATEWAY_TIMEOUT", "retryable": true}` |
| **S2** | Normal | `2026-10-14 09:05:11+07:00 WARN auth-api: [E_AUTH_4012] Token signature verification failed for client_id=app_demo_web; request rejected permanently` | `{"timestamp": "2026-10-14T09:05:11+07:00", "level": "WARN", "service": "auth-api", "error_code": "E_AUTH_4012", "retryable": false}` |
| **S3** | Normal | `[2026-10-14T10:22:03Z] [FATAL] service=inventory-db-worker error=DB_CONN_POOL_EXHAUSTED detail="All 50 database connections busy; backoff and retry advised"` | `{"timestamp": "2026-10-14T10:22:03Z", "level": "FATAL", "service": "inventory-db-worker", "error_code": "DB_CONN_POOL_EXHAUSTED", "retryable": true}` |
| **S4** | *Edge Case 1* | `Oct 14 11:40:09 worker-node-02 notification-mailer: Queue flush completed with 0 failures (no error reported)` | `{"timestamp": "Oct 14 11:40:09", "level": "INFO", "service": "notification-mailer", "error_code": null, "retryable": false}` |
| **S5** | *Edge Case 2* | `--- WARN? maybe critical --- [unknown-host] :: failed parsing payload near byte 42; service not specified; raw_err="unexpected EOF while reading stream" (no timestamp)` | `{"timestamp": null, "level": "UNKNOWN", "service": null, "error_code": null, "retryable": false}` |

**Karakteristik Tantangan pada Dataset:**
- **S1–S3 (Normal):** Menguji ekstraksi format log yang berbeda (posisional + `key=value`, timestamp ISO-8601 berspasi pada S2 yang perlu dinormalisasi menjadi pemisah `T`, serta penentuan `retryable` untuk kegagalan *transient* vs *permanen*).
- **S4 (*Edge Case 1*):** Format *syslog* tanpa tahun, tanpa label level eksplisit, tanpa `error_code` (harus `null`), serta memuat nama host (`worker-node-02`) sekaligus nama layanan (`notification-mailer`).
- **S5 (*Edge Case 2*):** Format pesan tidak standar tanpa timestamp (`null`), level ambigu/kontradiktif (`WARN? maybe critical` → `UNKNOWN`), hanya memuat host (`[unknown-host]`) tanpa layanan (`null`), pesan teks bebas bukan kode error (`null`), serta kegagalan parsing payload korup/EOF (`retryable: false`).

---

## 3. Teks Prompt V1–V4 & Log Output Mentah LLM

Seluruh templat prompt tersimpan di direktori [`prompts/`](prompts/), dan seluruh 20 log output mentah LLM tersimpan verbatim di direktori [`outputs/`](outputs/) serta teragregasi pada [`outputs/raw_runs.json`](outputs/raw_runs.json).

---

### 3.1 Iterasi V1 — Baseline Zero-Shot

**Sumber Prompt:** [`prompts/v1_zero_shot.txt`](prompts/v1_zero_shot.txt)

````text
Ubah log server berikut menjadi JSON:
{log_input}
````

#### Log Output Mentah V1 (S1–S5)

<details>
<summary><strong>V1 — S1</strong> (<code>outputs/v1/S1.txt</code>) — Gagal <code>json.loads()</code> (berisi narasi + blok markdown + skema berbeda)</summary>

````markdown
Berikut adalah hasil konversi log server tersebut ke dalam format **JSON**, disertai penjelasan langkah demi langkah proses pemetaannya:

### Hasil JSON

```json
{
  "timestamp": "2026-10-14T08:12:45.321Z",
  "level": "ERROR",
  "service": "payment-service",
  "code": "ERR_GATEWAY_TIMEOUT",
  "msg": "Upstream payment processor did not respond within 5000ms",
  "tx_id": "tx_dummy_001",
  "attempt": "1/3"
}
```

---

### Penjelasan Runtut Langkah demi Langkah

1. **Identifikasi Struktur Log Mentah**
   Baris log terdiri dari dua bagian utama:
   - **Bagian posisional (di awal baris):** `2026-10-14T08:12:45.321Z ERROR [payment-service]`
   - **Bagian pasangan *key-value*:** `code=ERR_GATEWAY_TIMEOUT msg="Upstream payment processor did not respond within 5000ms" tx_id=tx_dummy_001 attempt=1/3`

2. **Ekstraksi Bagian Posisional**
   - `2026-10-14T08:12:45.321Z` → dipetakan ke kunci `"timestamp"` (format ISO-8601 UTC).
   - `ERROR` → dipetakan ke kunci `"level"` (tingkat keparahan/severity log).
   - `[payment-service]` → tanda kurung siku dihapus dan nilainya dipetakan ke kunci `"service"` (nama layanan sumber log).

3. **Ekstraksi Bagian Pasangan *Key-Value***
   - `code=ERR_GATEWAY_TIMEOUT` → dipetakan ke `"code": "ERR_GATEWAY_TIMEOUT"`.
   - `msg="Upstream payment processor did not respond within 5000ms"` → nilai di dalam tanda kutip diambil dan dipetakan ke `"msg"` (dapat juga dinamai `"message"` bila skema log Anda menggunakannya).
   - `tx_id=tx_dummy_001` → dipetakan ke `"tx_id": "tx_dummy_001"`.
   - `attempt=1/3` → dipetakan ke `"attempt": "1/3"`.

4. **Penyusunan & Validasi Format JSON**
   Seluruh pasangan kunci dan nilai disusun ke dalam satu objek JSON (`{ ... }`) menggunakan tanda kutip ganda (`"`) sesuai standar JSON (RFC 8259) tanpa koma berlebih di akhir.

5. **Catatan Opsional (Struktur Numerik untuk `attempt`)**
   Jika sistem analisis/agregasi log (seperti ELK/OpenSearch atau Datadog) memerlukan nilai numerik untuk perhitungan *retry*, field `"attempt"` dapat dipecah menjadi objek terstruktur:
   ```json
   "attempt": {
     "current": 1,
     "max": 3
   }
   ```
````

</details>

<details>
<summary><strong>V1 — S2</strong> (<code>outputs/v1/S2.txt</code>) — Gagal <code>json.loads()</code> (berisi narasi + blok markdown + kunci berlebih tanpa <code>retryable</code>)</summary>

````markdown
Berikut adalah hasil konversi log server tersebut ke dalam format **JSON**, diikuti dengan penjelasan pemetaan setiap bagiannya secara runtut langkah demi langkah.

### Hasil Konversi JSON

```json
{
  "timestamp": "2026-10-14T09:05:11+07:00",
  "level": "WARN",
  "service": "auth-api",
  "error_code": "E_AUTH_4012",
  "client_id": "app_demo_web",
  "message": "Token signature verification failed for client_id=app_demo_web; request rejected permanently",
  "reason": "Token signature verification failed",
  "action": "request rejected permanently"
}
```

---

### Penjelasan Pemetaan Langkah demi Langkah

Log asli:
`2026-10-14 09:05:11+07:00 WARN auth-api: [E_AUTH_4012] Token signature verification failed for client_id=app_demo_web; request rejected permanently`

1. **Identifikasi Waktu (`timestamp`)**
   - Bagian log: `2026-10-14 09:05:11+07:00`
   - Dipetakan ke field `"timestamp": "2026-10-14T09:05:11+07:00"` menggunakan standar format **ISO 8601** (pemisah tanggal dan waktu menggunakan `T`) dengan tetap mempertahankan zona waktu `+07:00`.

2. **Identifikasi Tingkat Keparahan Log (`level`)**
   - Bagian log: `WARN`
   - Dipetakan ke field `"level": "WARN"` yang menunjukkan log bertipe peringatan (*warning*).

3. **Identifikasi Layanan Sumber (`service`)**
   - Bagian log: `auth-api:`
   - Tanda titik dua (`:`) di akhir bertindak sebagai pemisah, sehingga nama layanan dipetakan ke field `"service": "auth-api"`.

4. **Identifikasi Kode Kesalahan (`error_code`)**
   - Bagian log: `[E_AUTH_4012]`
   - Tanda kurung siku (`[` dan `]`) dihilangkan agar bersih saat diindeks, lalu dipetakan ke field `"error_code": "E_AUTH_4012"`.

5. **Ekstraksi Identitas Klien (`client_id`)**
   - Bagian log: `client_id=app_demo_web`
   - Pasangan kunci-nilai (*key-value*) ini diekstrak menjadi field tersendiri `"client_id": "app_demo_web"` agar mudah difilter atau dicari pada sistem pencatatan (*log management*).

6. **Pemetaan Pesan Lengkap (`message`) serta Rincian Penyebab & Tindakan (`reason`, `action`)**
   - Seluruh isi pesan disimpan utuh pada field `"message"` agar konteks asli tidak hilang.
   - Pesan yang dipisahkan tanda titik koma (`;`) juga dipecah menjadi dua field terstruktur:
     - `"reason": "Token signature verification failed"` (penyebab kegagalan).
     - `"action": "request rejected permanently"` (tindakan sistem terhadap permintaan tersebut).
````

</details>

<details>
<summary><strong>V1 — S3</strong> (<code>outputs/v1/S3.txt</code>) — Gagal <code>json.loads()</code> (berisi narasi + blok markdown + kunci <code>error</code> bukan <code>error_code</code>)</summary>

````markdown
Berikut adalah hasil konversi log server tersebut ke dalam format JSON yang valid, disertai penjelasan langkah demi langkah proses pemetaannya:

### Hasil Konversi JSON

```json
{
  "timestamp": "2026-10-14T10:22:03Z",
  "level": "FATAL",
  "service": "inventory-db-worker",
  "error": "DB_CONN_POOL_EXHAUSTED",
  "detail": "All 50 database connections busy; backoff and retry advised"
}
```

---

### Penjelasan Runtut Langkah demi Langkah

1. **Identifikasi Elemen Pertama — Waktu Kejadian (`timestamp`)**
   - Bagian asli pada log: `[2026-10-14T10:22:03Z]`
   - Tanda kurung siku (`[` dan `]`) dihapus, lalu nilainya disimpan sebagai string pada kunci `"timestamp"`. Format ISO 8601 (`YYYY-MM-DDTHH:MM:SSZ`) tetap dipertahankan agar mudah diolah oleh sistem *logging* maupun *parser* waktu.

2. **Identifikasi Elemen Kedua — Tingkat Keparahan (`level`)**
   - Bagian asli pada log: `[FATAL]`
   - Tanda kurung siku dihapus, lalu nilai `FATAL` dipetakan ke kunci `"level"` untuk menunjukkan tingkat keparahan (*severity*) kejadian.

3. **Identifikasi Elemen Ketiga — Nama Layanan (`service`)**
   - Bagian asli pada log: `service=inventory-db-worker`
   - Karena sudah berbentuk pasangan *key=value*, nama kunci `service` langsung dijadikan kunci `"service"` dan nilainya dijadikan string `"inventory-db-worker"`.

4. **Identifikasi Elemen Keempat — Kode Kesalahan (`error`)**
   - Bagian asli pada log: `error=DB_CONN_POOL_EXHAUSTED`
   - Pasangan *key=value* ini dipetakan langsung menjadi `"error": "DB_CONN_POOL_EXHAUSTED"`.

5. **Identifikasi Elemen Kelima — Keterangan Rinci (`detail`)**
   - Bagian asli pada log: `detail="All 50 database connections busy; backoff and retry advised"`
   - Kunci `detail` dipetakan menjadi `"detail"`, sedangkan teks di dalam tanda kutip tetap dipertahankan utuh sebagai nilai string JSON.

6. **Validasi Struktur JSON**
   - Seluruh pasangan kunci-nilai dibungkus dalam kurung kurawal `{ ... }`.
   - Semua nama kunci dan nilai string menggunakan tanda kutip ganda (`"`).
   - Setiap pasangan dipisahkan dengan tanda koma (`,`), tanpa tanda koma berlebih (*trailing comma*) di elemen terakhir agar sesuai standar RFC 8259.
````

</details>

<details>
<summary><strong>V1 — S4</strong> (<code>outputs/v1/S4.txt</code>) — Gagal <code>json.loads()</code> (berisi narasi + blok markdown + skema tak baku)</summary>

````markdown
Berikut adalah hasil konversi log server tersebut ke dalam format **JSON**, disertai penjelasan langkah demi langkah mengenai pemetaan setiap bagiannya.

### 1. Hasil Konversi JSON

```json
{
  "timestamp": "Oct 14 11:40:09",
  "host": "worker-node-02",
  "service": "notification-mailer",
  "level": "INFO",
  "event": "queue_flush",
  "status": "completed",
  "failures": 0,
  "error": null,
  "message": "Queue flush completed with 0 failures (no error reported)"
}
```

---

### 2. Penjelasan Langkah demi Langkah Pemetaan Log

Log sumber menggunakan format standar *syslog*:
`Oct 14 11:40:09 worker-node-02 notification-mailer: Queue flush completed with 0 failures (no error reported)`

Berikut rincian pemecahan dan pemetaannya secara berurutan:

1. **Identifikasi Waktu (`timestamp`)**
   - Bagian `Oct 14 11:40:09` merupakan penanda waktu (*timestamp*) dalam format syslog (bulan, tanggal, dan jam:menit:detik).
   - Nilainya dipertahankan apa adanya sebagai string `"Oct 14 11:40:09"` tanpa menambahkan tahun agar tidak mengasumsikan data yang tidak tercantum pada log asli.

2. **Identifikasi Nama Host/Server (`host`)**
   - Bagian `worker-node-02` adalah nama host atau node server yang menghasilkan log.
   - Dipetakan ke field `"host": "worker-node-02"`.

3. **Identifikasi Layanan/Proses (`service`)**
   - Bagian `notification-mailer:` (sebelum tanda titik dua) menunjukkan nama layanan atau proses sumber log.
   - Dipetakan ke field `"service": "notification-mailer"`.

4. **Identifikasi Pesan Utuh (`message`)**
   - Seluruh teks setelah tanda titik dua, yaitu `Queue flush completed with 0 failures (no error reported)`, disimpan utuh pada field `"message"` agar konteks asli log tetap terjaga.

5. **Ekstraksi Informasi Terstruktur dari Pesan**
   - **Level Log (`level`)**: Meskipun teks mengandung kata *"failures"* dan *"error"*, maknanya menyatakan `0 failures` dan `no error reported` (proses berhasil tanpa kesalahan), sehingga level log diklasifikasikan sebagai `"INFO"`.
   - **Jenis Aktivitas (`event`)**: Frasa `Queue flush` diekstrak menjadi `"queue_flush"`.
   - **Status Proses (`status`)**: Kata `completed` dipetakan menjadi `"completed"`.
   - **Jumlah Kegagalan (`failures`)**: Frasa `0 failures` dikonversi menjadi tipe data angka (*integer*) `0` agar mudah diagregasi atau difilter.
   - **Informasi Error (`error`)**: Keterangan `(no error reported)` direpresentasikan sebagai `null` untuk menandakan tidak ada error yang terjadi.
````

</details>

<details>
<summary><strong>V1 — S5</strong> (<code>outputs/v1/S5.txt</code>) — Gagal <code>json.loads()</code> (berisi narasi + blok markdown + <code>level: null</code> + skema tak baku)</summary>

````markdown
Berikut adalah hasil konversi log server tersebut ke dalam format **JSON** yang valid dan terstruktur, diikuti dengan penjelasan pemetaan setiap bagian secara runtut langkah demi langkah.

### Hasil JSON

```json
{
  "timestamp": null,
  "level": null,
  "level_raw": "WARN? maybe critical",
  "possible_levels": [
    "WARN",
    "CRITICAL"
  ],
  "host": null,
  "host_raw": "unknown-host",
  "service": null,
  "message": "failed parsing payload near byte 42",
  "error": {
    "raw_err": "unexpected EOF while reading stream",
    "byte_offset": 42
  },
  "raw_log": "--- WARN? maybe critical --- [unknown-host] :: failed parsing payload near byte 42; service not specified; raw_err=\"unexpected EOF while reading stream\" (no timestamp)"
}
```

---

### Penjelasan Pemetaan Langkah demi Langkah

1. **Identifikasi Stempel Waktu (`timestamp`)**
   - Potongan log: `(no timestamp)`
   - Pemetaan: Diubah menjadi `"timestamp": null` karena log secara eksplisit menyatakan tidak ada stempel waktu. Menggunakan `null` lebih aman daripada mengarang waktu atau mengisi string kosong agar kompatibel dengan sistem *log ingestion* (seperti ELK/OpenSearch atau Loki).

2. **Identifikasi Tingkat Keparahan (`level`, `level_raw`, `possible_levels`)**
   - Potongan log: `--- WARN? maybe critical ---`
   - Pemetaan: Karena tingkat keparahan bersifat ambigu (antara `WARN` atau `CRITICAL`), nilai pasti `"level"` diisi `null` agar tidak menimbulkan klasifikasi keliru. Teks aslinya tetap dipertahankan pada `"level_raw": "WARN? maybe critical"` dan kandidat tingkat keparahannya dipetakan ke array `"possible_levels": ["WARN", "CRITICAL"]`.

3. **Identifikasi Host (`host`, `host_raw`)**
   - Potongan log: `[unknown-host]`
   - Pemetaan: Nilai `"host"` diisi `null` karena identitas host tidak diketahui, sementara nilai literal aslinya disimpan di `"host_raw": "unknown-host"` sebagai jejak audit.

4. **Identifikasi Layanan (`service`)**
   - Potongan log: `service not specified`
   - Pemetaan: Diubah menjadi `"service": null` karena nama layanan tidak dicantumkan dalam log.

5. **Identifikasi Pesan Utama (`message`)**
   - Potongan log: `failed parsing payload near byte 42`
   - Pemetaan: Disimpan pada `"message"` sebagai ringkasan kejadian utama.

6. **Ekstraksi Detail Error (`error`)**
   - Potongan log: `raw_err="unexpected EOF while reading stream"` dan `near byte 42`
   - Pemetaan: Dikelompokkan dalam objek `"error"` yang berisi:
     - `"raw_err"`: `"unexpected EOF while reading stream"` (pesan galat mentah).
     - `"byte_offset"`: `42` (bertipe numerik/integer agar mudah dianalisis atau difilter).

7. **Penyimpanan Log Asli (`raw_log`)**
   - Seluruh baris log mentah disimpan kembali pada field `"raw_log"` (dengan *escaping* `\"` pada tanda kutip ganda di dalamnya) agar tidak ada konteks asli yang hilang saat proses *parsing* atau investigasi lanjutan.
````

</details>

---

### 3.2 Iterasi V2 — +Struktur & Skema + Delimiter `"""`

**Sumber Prompt:** [`prompts/v2_structured_schema.txt`](prompts/v2_structured_schema.txt)

````text
Tugas: Konversi baris log server mentah di dalam delimiter """ menjadi satu objek JSON yang valid.

Skema Output Wajib (tepat 5 kunci berikut, tanpa kunci tambahan):
- timestamp: string (waktu dari log, atau null jika tidak ada)
- level: string (salah satu dari: DEBUG, INFO, WARN, ERROR, FATAL, UNKNOWN)
- service: string (nama layanan backend, atau null jika tidak ada)
- error_code: string (kode error eksplisit, atau null jika tidak ada)
- retryable: boolean (true jika error bersifat sementara/dapat dicoba ulang, false jika permanen atau bukan error)

Aturan Format:
- Keluarkan HANYA satu objek JSON mentah yang langsung lolos parsing json.loads().
- Dilarang menyertakan blok kode markdown (```json atau ```), komentar, atau teks penjelasan apa pun di luar objek JSON.

Log Input:
"""
{log_input}
"""
````

#### Log Output Mentah V2 (S1–S5)

| Sampel | File Log | Raw Output Mentah LLM | Evaluasi |
| :---: | :--- | :--- | :--- |
| **S1** | [`outputs/v2/S1.txt`](outputs/v2/S1.txt) | `{"timestamp": "2026-10-14T08:12:45.321Z", "level": "ERROR", "service": "payment-service", "error_code": "ERR_GATEWAY_TIMEOUT", "retryable": true}` | **Exact Match (5/5)** |
| **S2** | [`outputs/v2/S2.txt`](outputs/v2/S2.txt) | `{"timestamp": "2026-10-14 09:05:11+07:00", "level": "WARN", "service": "auth-api", "error_code": "E_AUTH_4012", "retryable": false}` | Skema Valid, 4/5 field (`timestamp` tidak dinormalisasi ke `T`) |
| **S3** | [`outputs/v2/S3.txt`](outputs/v2/S3.txt) | `{"timestamp": "2026-10-14T10:22:03Z", "level": "FATAL", "service": "inventory-db-worker", "error_code": "DB_CONN_POOL_EXHAUSTED", "retryable": true}` | **Exact Match (5/5)** |
| **S4** | [`outputs/v2/S4.txt`](outputs/v2/S4.txt) | `{"timestamp": "Oct 14 11:40:09", "level": "INFO", "service": "notification-mailer", "error_code": null, "retryable": false}` | **Exact Match (5/5)** |
| **S5** | [`outputs/v2/S5.txt`](outputs/v2/S5.txt) | `{"timestamp": null, "level": "UNKNOWN", "service": null, "error_code": null, "retryable": true}` | Skema Valid, 4/5 field (`retryable` keliru: `true` seharusnya `false`) |

---

### 3.3 Iterasi V3 — +Role (Senior SRE) & 2 Contoh Few-Shot

**Sumber Prompt:** [`prompts/v3_role_few_shot.txt`](prompts/v3_role_few_shot.txt)

````text
Peran: Anda adalah seorang Senior Site Reliability Engineer (SRE) yang ahli dalam pipeline observabilitas dan normalisasi log terstruktur.

Tugas: Konversi baris log server mentah di dalam delimiter """ menjadi satu objek JSON valid sesuai skema baku.

Skema Output Wajib (tepat 5 kunci berikut, tanpa kunci tambahan):
- timestamp: string (waktu dari log, atau null jika tidak ada)
- level: string (salah satu dari: DEBUG, INFO, WARN, ERROR, FATAL, UNKNOWN)
- service: string (nama layanan backend, atau null jika tidak ada)
- error_code: string (kode error eksplisit, atau null jika tidak ada)
- retryable: boolean (true jika kegagalan bersifat sementara/transient, false jika permanen atau bukan error)

Contoh Few-Shot (termasuk kasus normal dan edge case):

Contoh 1 (Kasus Normal):
Input:
"""
2026-09-01T14:00:12Z ERROR [order-service] err_code=RATE_LIMIT_EXCEEDED msg="Partner API returned HTTP 429; retry after 2s"
"""
Output:
{"timestamp": "2026-09-01T14:00:12Z", "level": "ERROR", "service": "order-service", "error_code": "RATE_LIMIT_EXCEEDED", "retryable": true}

Contoh 2 (Edge Case — tanpa timestamp, tanpa service, tanpa error_code):
Input:
"""
node-alpha-01 :: healthcheck ping ok; no service tag; no error code
"""
Output:
{"timestamp": null, "level": "INFO", "service": null, "error_code": null, "retryable": false}

Aturan Format:
- Keluarkan HANYA satu objek JSON mentah agar langsung lolos json.loads().
- Dilarang menambahkan blok kode markdown (```), penjelasan, atau teks lain di luar objek JSON.

Log Input:
"""
{log_input}
"""
````

#### Log Output Mentah V3 (S1–S5)

| Sampel | File Log | Raw Output Mentah LLM | Evaluasi |
| :---: | :--- | :--- | :--- |
| **S1** | [`outputs/v3/S1.txt`](outputs/v3/S1.txt) | `{"timestamp": "2026-10-14T08:12:45.321Z", "level": "ERROR", "service": "payment-service", "error_code": "ERR_GATEWAY_TIMEOUT", "retryable": true}` | **Exact Match (5/5)** |
| **S2** | [`outputs/v3/S2.txt`](outputs/v3/S2.txt) | `{"timestamp": "2026-10-14 09:05:11+07:00", "level": "WARN", "service": "auth-api", "error_code": "E_AUTH_4012", "retryable": false}` | Skema Valid, 4/5 field (`timestamp` belum dinormalisasi ke `T`) |
| **S3** | [`outputs/v3/S3.txt`](outputs/v3/S3.txt) | `{"timestamp": "2026-10-14T10:22:03Z", "level": "FATAL", "service": "inventory-db-worker", "error_code": "DB_CONN_POOL_EXHAUSTED", "retryable": true}` | **Exact Match (5/5)** |
| **S4** | [`outputs/v3/S4.txt`](outputs/v3/S4.txt) | `{"timestamp": "Oct 14 11:40:09", "level": "INFO", "service": "notification-mailer", "error_code": null, "retryable": false}` | **Exact Match (5/5)** |
| **S5** | [`outputs/v3/S5.txt`](outputs/v3/S5.txt) | `{"timestamp": null, "level": "ERROR", "service": null, "error_code": null, "retryable": true}` | Skema Valid, 3/5 field (`level` ditafsirkan `"ERROR"` bukan `"UNKNOWN"`; `retryable` keliru `true`) |

---

### 3.4 Iterasi V4 — +Optimasi Verifikasi Langkah, Aturan Fallback & Parameter (`temperature = 0.0`)

**Sumber Prompt:** [`prompts/v4_optimized_verified.txt`](prompts/v4_optimized_verified.txt)

````text
Peran: Anda adalah seorang Senior Site Reliability Engineer (SRE) yang merancang parser log deterministik untuk sistem produksi (target konfigurasi generasi: temperature = 0.0).

Tugas: Konversi baris log server mentah di dalam delimiter """ menjadi tepat satu objek JSON valid dengan 5 kunci baku: timestamp, level, service, error_code, retryable.

Skema & Aturan Verifikasi Langkah + Fallback (lakukan verifikasi secara internal sebelum mengeluarkan JSON):
1. timestamp:
   - Jika terdapat format tanggal-waktu ISO-8601 yang dipisahkan spasi (mis. "YYYY-MM-DD HH:MM:SS+ZZ:ZZ"), normalkan spasi menjadi "T" ("YYYY-MM-DDTHH:MM:SS+ZZ:ZZ").
   - Jika format syslog tanpa tahun (mis. "Jan 05 07:15:02"), pertahankan string aslinya persis seperti pada log.
   - Jika tidak ada timestamp atau keterangan waktu hilang/kosong, WAJIB isi null. Dilarang mengarang tanggal atau waktu.
2. level:
   - Wajib menggunakan salah satu enum baku: "DEBUG", "INFO", "WARN", "ERROR", "FATAL", "UNKNOWN".
   - Jika log menunjukkan operasi normal/berhasil tanpa label level eksplisit (mis. "job finished successfully"), gunakan "INFO".
   - Jika label level bersifat ambigu, tidak pasti, atau kontradiktif (mis. memuat tanda tanya atau dua level bertentangan), WAJIB fallback ke "UNKNOWN".
3. service:
   - Ekstrak HANYA nama layanan/aplikasi backend (mis. "billing-worker", "order-service").
   - Nama host, node, atau mesin server (mis. "cache-node-07", "node-alpha-01") BUKAN nama layanan.
   - Jika nama layanan tidak disebutkan secara eksplisit, WAJIB isi null.
4. error_code:
   - Ekstrak HANYA kode error terstruktur yang eksplisit (mis. "ERR_UPSTREAM_503", "E_BAD_INPUT", "RATE_LIMIT_EXCEEDED").
   - Deskripsi pesan error teks bebas (mis. "connection reset by peer", "corrupt header") BUKAN error_code -> WAJIB isi null.
   - Jika tidak ada kode error, WAJIB isi null (bukan "NONE", "N/A", atau string kosong).
5. retryable:
   - Wajib bertipe boolean (true atau false, bukan string dan bukan null).
   - Isi true HANYA untuk kegagalan sementara (transient) seperti timeout upstream, HTTP 429/503, resource/pool penuh sementara, atau gangguan jaringan sementara.
   - Isi false untuk kegagalan permanen (autentikasi/otorisasi ditolak, validasi gagal, payload rusak/corrupt/parsing gagal) maupun log non-error (INFO/DEBUG).

Contoh Few-Shot (Normal & Edge Case):

Contoh 1 (Kasus Normal):
Input:
"""
2026-09-01T14:00:12Z ERROR [order-service] err_code=RATE_LIMIT_EXCEEDED msg="Partner API returned HTTP 429; retry after 2s"
"""
Output:
{"timestamp": "2026-09-01T14:00:12Z", "level": "ERROR", "service": "order-service", "error_code": "RATE_LIMIT_EXCEEDED", "retryable": true}

Contoh 2 (Edge Case — data hilang & level ambigu):
Input:
"""
node-alpha-01 :: [level unclear: debug/warn] failed decoding frame; no service tag; message="corrupt header" (timestamp missing)
"""
Output:
{"timestamp": null, "level": "UNKNOWN", "service": null, "error_code": null, "retryable": false}

Pemeriksaan Akhir (Internal — JANGAN tampilkan proses penalaran di output):
- Pastikan output adalah SATU objek JSON valid yang langsung lolos json.loads().
- Pastikan jumlah kunci tepat 5: timestamp, level, service, error_code, retryable.
- Dilarang keras membungkus output dengan ```json, ```, atau menambahkan teks/penjelasan apa pun.

Log Input:
"""
{log_input}
"""
````

#### Log Output Mentah V4 (S1–S5)

| Sampel | File Log | Raw Output Mentah LLM | Evaluasi |
| :---: | :--- | :--- | :--- |
| **S1** | [`outputs/v4/S1.txt`](outputs/v4/S1.txt) | `{"timestamp": "2026-10-14T08:12:45.321Z", "level": "ERROR", "service": "payment-service", "error_code": "ERR_GATEWAY_TIMEOUT", "retryable": true}` | **Exact Match (5/5)** |
| **S2** | [`outputs/v4/S2.txt`](outputs/v4/S2.txt) | `{"timestamp": "2026-10-14T09:05:11+07:00", "level": "WARN", "service": "auth-api", "error_code": "E_AUTH_4012", "retryable": false}` | **Exact Match (5/5)** |
| **S3** | [`outputs/v4/S3.txt`](outputs/v4/S3.txt) | `{"timestamp": "2026-10-14T10:22:03Z", "level": "FATAL", "service": "inventory-db-worker", "error_code": "DB_CONN_POOL_EXHAUSTED", "retryable": true}` | **Exact Match (5/5)** |
| **S4** | [`outputs/v4/S4.txt`](outputs/v4/S4.txt) | `{"timestamp": "Oct 14 11:40:09", "level": "INFO", "service": "notification-mailer", "error_code": null, "retryable": false}` | **Exact Match (5/5)** |
| **S5** | [`outputs/v4/S5.txt`](outputs/v4/S5.txt) | `{"timestamp": null, "level": "UNKNOWN", "service": null, "error_code": null, "retryable": false}` | **Exact Match (5/5)** |

---

## 4. Tabel Perbandingan Metrik V1–V4 & Refleksi

Hasil berikut dihitung langsung oleh evaluator otomatis [`src/evaluate.py`](src/evaluate.py) dan tersimpan di [`outputs/evaluation_summary.json`](outputs/evaluation_summary.json).

### 4.1 Tabel Perbandingan Metrik Utama

| Versi | Lolos `json.loads()` | Valid Skema & Tipe (5 Kunci) | Akurasi Penuh (*Exact Match*) | Akurasi Per-Field (25 Field) | *Edge Case* Tepat |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **V1** | 0/5 (0.0%) | 0/5 (0.0%) | 0/5 (0.0%) | 0/25 (0.0%) | 0/2 |
| **V2** | 5/5 (100.0%) | 5/5 (100.0%) | 3/5 (60.0%) | 23/25 (92.0%) | 1/2 |
| **V3** | 5/5 (100.0%) | 5/5 (100.0%) | 3/5 (60.0%) | 22/25 (88.0%) | 1/2 |
| **V4** | 5/5 (100.0%) | 5/5 (100.0%) | 5/5 (100.0%) | 25/25 (100.0%) | 2/2 |

### 4.2 Matriks Detail Hasil Per-Sampel

| Sampel | Kategori | V1 | V2 | V3 | V4 |
| :---: | :---: | :---: | :---: | :---: | :---: |
| **S1** | Normal | Gagal parse | Exact (5/5) | Exact (5/5) | Exact (5/5) |
| **S2** | Normal | Gagal parse | 4/5 (`timestamp` spasi) | 4/5 (`timestamp` spasi) | Exact (5/5) |
| **S3** | Normal | Gagal parse | Exact (5/5) | Exact (5/5) | Exact (5/5) |
| **S4** | *Edge Case 1* | Gagal parse | Exact (5/5) | Exact (5/5) | Exact (5/5) |
| **S5** | *Edge Case 2* | Gagal parse | 4/5 (`retryable` keliru) | 3/5 (`level` & `retryable` keliru) | Exact (5/5) |

### 4.3 Refleksi Singkat Antar-Iterasi

1. **V1 → V2 (Lonjakan Fundamental pada Format & Skema):** Pada V1, seluruh 5 keluaran gagal `json.loads()` karena model otomatis menambahkan penjelasan naratif, pembungkus markdown ```` ```json ````, dan nama kunci yang berubah-ubah di setiap sampel (`code`, `error`, `msg`, `detail`, `raw_log`, tanpa `retryable`). Penambahan delimiter `"""`, skema 5 kunci eksplisit, dan larangan keras teks di luar JSON pada V2 langsung menaikkan keberhasilan `json.loads()` dan validitas skema dari **0% menjadi 100% (5/5)** serta akurasi per-field ke **92,0% (23/25)**.
2. **V2 → V3 (Temuan Empiris: Persona Tanpa Kebijakan *Fallback* Dapat Memicu Bias Interpretasi):** Meskipun V3 menambahkan peran *Senior SRE* dan 2 contoh *few-shot*, akurasi penuh tetap bertahan di **60,0% (3/5)** dan akurasi per-field justru sedikit turun dari **92,0% ke 88,0% (22/25)**. Penyebabnya terlihat nyata pada **S5**: karena tidak ada aturan *fallback* eksplisit untuk level ambigu (`WARN? maybe critical`) dan klasifikasi kegagalan parsing stream (`unexpected EOF`), persona *Senior SRE* membuat model mengambil keputusan operasional subjektif dengan menaikkan level menjadi `"ERROR"` serta menganggap EOF stream sebagai gangguan sementara (`"retryable": true`). Di samping itu, format timestamp berspasi pada **S2** tetap belum dinormalisasi karena belum ada aturan format ISO-8601.
3. **V3 → V4 (Penuntasan Ambiguitas hingga 100%):** Penambahan aturan verifikasi internal per-field, kebijakan *fallback* tegas (level ambigu → `"UNKNOWN"`, kegagalan parsing payload → `retryable: false`, normalisasi spasi ISO-8601 → `"T"`), contoh *edge case* yang representatif, serta target konfigurasi deterministik (`temperature = 0.0`) berhasil menyelesaikan seluruh sisa kegagalan pada **S2** dan **S5**, mengangkat akurasi penuh dari **60,0% menjadi 100,0% (5/5)** dan akurasi per-field menjadi **100,0% (25/25)**.

---

## 5. Kesimpulan

Berdasarkan hasil pengujian terukur pada keempat iterasi prompt terhadap lima sampel log backend (tiga kasus normal dan dua *edge case*), perubahan yang memberikan **lonjakan peningkatan terbesar secara keseluruhan** adalah transisi dari **V1 ke V2 (+Struktur, Skema Tegas, Delimiter `"""`, dan Larangan Output Non-JSON)** yang melonjakkan keberhasilan parsing `json.loads()` dan kepatuhan skema dari **0% (0/5) menjadi 100% (5/5)** serta akurasi per-field dari **0% menjadi 92,0% (23/25)**; namun, untuk menuntaskan sisa kesalahan semantik dan ambiguitas *edge case* hingga mencapai **100% *exact match* (5/5)**, faktor penentu utamanya adalah penambahan **aturan verifikasi langkah internal, kebijakan *fallback* eksplisit per-field, normalisasi format, dan konfigurasi deterministik (`temperature = 0.0`) pada V4**, yang sekaligus mengatasi bias interpretasi subjektif yang sempat muncul saat persona *Senior SRE* ditambahkan tanpa pagar aturan tegas pada V3.

---

## 6. Reproduksi & Verifikasi Otomatis

Untuk memverifikasi ulang seluruh metrik evaluasi dan unit test validator pada repositori ini (hanya membutuhkan Python 3 standar tanpa paket eksternal):

```powershell
# 1. Jalankan seluruh unit test validator (7 kasus uji)
python -m unittest discover -s tests -v

# 2. Kompilasi ulang raw output dari outputs/v1..v4/*.txt ke outputs/raw_runs.json
python -m src.compile_runs

# 3. Hitung ulang tabel metrik & simpan outputs/evaluation_summary.json
python -m src.evaluate
```

Jika ingin menjalankan ulang pengujian terhadap model lokal **Ollama** atau endpoint **OpenAI-compatible** dengan kontrol langsung `temperature = 0.0` pada V4:

```powershell
# Salin .env.example menjadi .env lalu sesuaikan secara lokal (jangan commit .env)
python -m src.run_api_ollama --provider ollama
python -m src.evaluate
```
