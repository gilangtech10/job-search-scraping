# LokerDesk • Pencarian lowongan kerja (web)

[English](README.md) · **Bahasa Indonesia**

![LokerDesk](.github/assets/banner.webp)

LokerDesk mencari lowongan dari tujuh portal sekaligus, menyimpan arsip lokal, mencocokkan lowongan dengan CV, dan membantu menyusun CV ramah ATS. Aplikasi ini terdiri dari backend **FastAPI** (`server.py`) dan frontend **React** (`web/`). Keduanya berjalan di komputer Anda sendiri.

## Mulai cepat

Kebutuhan: **Python 3.10+** dan **Node.js 20.19+ atau 22.12+**.

Klik dua kali **`MULAI WEB.bat`**. Skrip ini memasang dependensi Python yang belum ada, membuild tampilan web bila `web/dist` belum tersedia, lalu membuka `http://127.0.0.1:8765/`.

Cara manual:

```powershell
python -m pip install -r requirements-web.txt
cd web; npm install; npm run build; cd ..
python server.py            # membuka http://127.0.0.1:8765/
```

Opsi server: `--port`, `--db` (bawaan `%LOCALAPPDATA%\LokerDesk\lokerdesk.sqlite3`), `--no-browser`, `--debug`.

Untuk mencoba tanpa internet, klik **Coba data contoh** di halaman Pencarian. Lowongan di dalamnya fiktif. Jika frontend dibuka tanpa backend (misalnya hosting statis), tampilan otomatis memakai mode demo dengan data fiktif.

## Fitur

| Halaman | Pintasan | Isi |
|---|---|---|
| **Pencarian** | Alt+1 | Cari dari beberapa portal sekaligus. Tampilan **Baru** menyembunyikan iklan yang pernah ditemukan, **Semua** menampilkan hasil sesi ini, dan **Arsip** memuat lowongan unik lintas sesi. |
| **Favorit** | Alt+2 | Lowongan yang ditandai untuk ditinjau lagi. |
| **Lamaran** | Alt+3 | Pelacakan tahap lamaran beserta catatan pribadi. Aplikasi tidak mengirim lamaran. |
| **Dashboard** | Alt+4 | Ringkasan arsip: tenggat, perusahaan, keahlian, portal, dan sebaran gaji. Klik angka atau batang grafik untuk melihat rinciannya. |
| **Riwayat** | Alt+5 | 30 pencarian terakhir. Bisa dibuka ulang tanpa internet. |
| **Log aktivitas** | Alt+6 | 10.000 kejadian terakhir, bisa disaring dan diekspor ke CSV. Tidak memuat URL, isi CV, atau catatan. |
| **Buat CV** | Alt+7 | Simpan beberapa CV, mulai dari contoh berbagai bidang, pilih templat dan warna, lalu ekspor ke PDF atau DOCX. |

**Ctrl+K** membuka menu perintah.

- **Pilihan pencarian:** tersedia 169 kata kunci IT dan 115 lokasi, atau ketik teks sendiri. LinkedIn dan Indeed menyaring lokasi di server. JobStreet juga menerima lokasi, tetapi ikut menyertakan area sekitar. Bila lokasinya tidak dikenali JobStreet, aplikasi mencari di seluruh Indonesia. Hasil JobStreet dan portal lain disaring ulang dari teks lokasi, termasuk alias seperti DKI Jakarta atau Jogja. Lowongan remote dan tanpa lokasi tetap tampil.
- **Ambil detail:** dijalankan setelah pencarian, untuk baris yang dipilih. Permintaan dikirim berurutan dengan jeda per portal. **Hentikan** membatalkan sisa antrean, dan hasil yang sudah selesai tetap tersimpan.
- **Cocokkan CV:** unggah PDF berteks, DOCX, TXT, atau tempel teks CV (maksimal 10 MB). Skor adalah persentase istilah keahlian lowongan yang ada di CV, termasuk sinonim (JS = JavaScript, k8s = Kubernetes) dan keahlian spesifik yang memenuhi istilah umum (PostgreSQL untuk SQL). Skor ini tidak mengukur peluang diterima. Teks CV hanya disimpan selama tab terbuka.
- **Buat CV:** delapan templat dengan foto opsional. Tujuh templat satu kolom (Klasik, Modern, Formal, Ringkas, Minimalis, Linimasa, Spanduk) cocok untuk ATS; templat Dua Kolom lebih cocok dikirim langsung ke perekrut. Foto dipotong 3:4 di peramban. **Tata letak** mengatur ukuran huruf, jarak, margin, dan jenis huruf dalam batas aman, berlaku untuk pratinjau, PDF, dan Word. Urutan bagian bisa diatur, dan bagian bisa disembunyikan. Keahlian bisa dikelompokkan per baris, misalnya `Alat: Excel, Canva`. Bagian opsional mencakup publikasi, penghargaan, dan satu bagian berjudul bebas. **Periksa CV** memberi saran berbasis aturan sederhana, termasuk bila isi contoh masih tertinggal, bukan penilaian peluang diterima. **Unduh CV** menyediakan PDF dan Word. Penanda halaman di pratinjau adalah perkiraan; hasil PDF yang menentukan.
- **Ekspor dan impor:** ekspor ke Excel, CSV, atau JSON, bisa menyertakan tahap lamaran dan skor CV. Catatan pribadi tidak ikut diekspor. **Buka JSON** memuat ulang hasil ekspor tanpa internet.
- **Identitas iklan:** dihitung dari portal dan ID iklan. Bila ID tidak ada, aplikasi memakai URL tanpa parameter pelacakan, atau gabungan posisi, perusahaan, dan lokasi. Iklan antarportal hanya digabung bila ketiga informasi itu lengkap dan sama, serta gajinya tidak bertentangan.

## Sumber data

| Sumber | Cakupan | Catatan |
|--------|---------|---------|
| LinkedIn | Global | Endpoint guest, filter lokasi dan waktu posting |
| JobStreet | Indonesia | Daftar dan detail, filter lokasi di server, gaji rupiah bila tersedia, jeda saat dibatasi |
| Loker.id | Indonesia | Lowongan lokal, berbagai kategori |
| Indeed | Global | Filter lokasi, gaji rupiah bila tersedia |
| Dealls | Indonesia (fresh grad) | API backend, gaji, jumlah pelamar, dan skills |
| Glints | Indonesia | GraphQL gateway internal. Tanpa login dibatasi 50 lowongan per kata kunci |
| Kalibrr | Indonesia | API internal job board, gaji rupiah, kuota, WFH/hybrid |

Arahkan kursor ke kartu portal berstatus **Gagal** atau **parsial** untuk melihat penyebabnya. Bila halaman portal tidak memuat daftar yang dikenali, statusnya **Gagal** dengan penyebab "struktur halaman kemungkinan berubah", bukan nol hasil. Gunakan akses sesuai ketentuan tiap situs.

## Performa dan keamanan request

- Paling banyak 3 portal berbeda dicari bersamaan. Request ke portal yang sama tetap berurutan, dengan jeda 3 detik.
- HTTP 429 dan galat server sementara dicoba ulang hingga 5 kali dengan jeda yang makin panjang. HTTP 404 tidak dicoba ulang.
- Jeda menyesuaikan per portal: setiap HTTP 429 menaikkan jeda portal itu (maksimal 45 detik), lalu jeda turun perlahan setelah portal kembali normal.
- JobStreet langsung berhenti saat menerima HTTP 403, atau saat Cloudflare meminta verifikasi peramban (`cf-mitigated: challenge`, biasanya muncul di halaman ke-3 bila halaman diminta beruntun). Hasil halaman sebelumnya tetap disimpan dan status portal menjadi parsial. Untuk 429 biasa, aplikasi mencoba ulang sekali setelah 30 detik atau sesuai `Retry-After`. Setiap penolakan menjeda JobStreet minimal 120 detik. Untuk JobStreet, 1–2 halaman per pencarian paling andal.

## Akses dari perangkat lain

Secara bawaan server hanya menerima koneksi dari `127.0.0.1` dan menolak permintaan API dari origin lain. Untuk akses jaringan, wajib menyertakan sertifikat TLS, host yang diizinkan, dan kode akses:

```powershell
python server.py --host 0.0.0.0 --allowed-host lokerdesk.example --tls-cert cert.pem --tls-key key.pem
```

Kode akses acak dicetak saat server dimulai bila `LOKERDESK_TOKEN` atau `--token` tidak disetel. Bila ingin menetapkan sendiri, gunakan minimal 24 karakter acak. Sesi peramban berlaku 8 jam. Semua pengguna yang masuk memakai ruang kerja yang sama.

## Penyimpanan

Arsip, 30 riwayat terakhir, log aktivitas, favorit, lamaran, dan isi CV tersimpan di `%LOCALAPPDATA%\LokerDesk\lokerdesk.sqlite3`, **tanpa enkripsi**. Hindari menyimpan kata sandi di catatan. Bila basis data tidak bisa dibuka, server memakai memori sementara.

## Pengembangan

```powershell
python server.py --no-browser --debug   # backend di :8765
cd web; npm run dev                     # frontend di :5173, /api diteruskan ke :8765
```

Pemeriksaan sebelum commit:

```powershell
python -m unittest discover -s tests    # tes backend (respons portal disimulasikan)
cd web; npm run lint; npm run build     # lint, typecheck, dan build frontend
```

### Struktur kode

```
server.py             # Backend FastAPI: API, proses pencarian/detail, penyaji web/dist
scraper.py            # Orkestrasi portal + CLI terminal
vacancies.py          # Arsip SQLite, identitas iklan, dan tenggat
workspace_data.py     # Penyimpanan SQLite: riwayat, favorit, lamaran, log, preferensi
cv_match.py           # Pembacaan dan pencocokan CV
resume.py             # Model CV, ekspor PDF dan DOCX (templat: web/src/lib/resume-spec.json)
export.py             # Simpan xlsx/csv/json
job_schema.py         # Kolom bersama dan label
job_rules.py          # Nama portal dan aturan gaji
choices.py            # Saran posisi IT dan lokasi
debuglog.py           # Log debug JSONL + ringkasan CLI
scrapers/
├── common.py         # Session, retry, jeda, helper skema
├── enrichment.py     # Pengambilan detail per lowongan
├── details.py        # Data terstruktur JobPosting dan gaji
├── location.py       # Filter lokasi sisi klien dan alias wilayah
└── linkedin.py, jobstreet.py, loker.py, indeed.py, dealls.py, glints.py, kalibrr.py
web/src/
├── pages/            # Satu berkas per halaman (dimuat saat dibuka, kecuali Pencarian)
├── components/       # Komponen aplikasi; ui/ berisi komponen shadcn
└── lib/              # Klien API, mode demo, store, dan util
```

Untuk menambah portal baru, buat modul di `scrapers/` yang mengekspor `SOURCE` dan fungsi `scrape(...)`, lalu daftarkan di `scrapers/__init__.py`.

### Log debug

```powershell
python server.py --debug                     # atau: set LOKERDESK_DEBUG=1
python debuglog.py summary                   # masalah terbaru per portal
python debuglog.py tail --run <id-sesi> -n 50
python debuglog.py tail --portal indeed --level warning
```

`logs/debug-YYYYMMDD.jsonl` berisi satu event JSON per baris (`http`, `issue`, `parse`, `parse_unrecognized`, `portal_start`/`portal_end`, `detail`, `run_start`/`run_end`, `exception`). Bila parser tidak mengenali halaman, HTML mentahnya disimpan di `logs/snapshots/` (50 terbaru). Log ini memuat kata kunci pencarian dan potongan respons portal, tetapi tidak pernah memuat header, cookie, token, isi CV, atau catatan. Berkas log dihapus setelah 7 hari.

### Mode terminal (opsional)

Scraper juga bisa dijalankan tanpa tampilan web. Pasang dependensi dengan `python -m pip install -r requirements.txt`, lalu:

```bash
python scraper.py                                         # mode interaktif
python scraper.py -k "data analyst" -l "Indonesia" --sources all
python scraper.py -k "devops" --sources linkedin,loker -p 3 --details
python scraper.py -k "analyst" --posted-within week --work-type remote
```

Opsi lain: `--format xlsx|csv|json`, `--output`, `--delay`, `--workers`, `--no-location-filter`, `--table-limit`, `--quiet`, `--debug`. Hasil disimpan di folder bertanggal (mis. `2026-12-16/`). Jalankan `python scraper.py --help` untuk daftar lengkap.
