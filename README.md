# LokerDesk 5 • Pencarian lowongan kerja

## Buka aplikasi Windows

Klik dua kali **`dist\LokerDesk-5\LokerDesk.exe`**. Jika memindahkan aplikasi, salin satu folder `dist\LokerDesk-5` beserta subfolder `_internal`. Paket Windows ini sudah membawa Python dan dependensinya.

Versi 5 membawa tampilan baru yang lebih rapi beserta **mode terang dan gelap**. Klik ikon bulan/matahari di kanan atas atau tekan **Ctrl+Shift+L** untuk berganti tema. Pilihan tersimpan, dan saat pertama dibuka aplikasi mengikuti tema Windows. Pintasan lain: **Ctrl+1–7** berpindah halaman, **Ctrl+Enter** mulai mencari. Opsi --light atau --dark memaksa tema saat aplikasi dibuka.

![LokerDesk mode terang](preview.png)
![LokerDesk mode gelap](preview-dark.png)
![LokerDesk Buat CV](preview-cv.png)

Untuk mencoba tanpa internet, klik **Coba data contoh**. Panduan untuk pengguna ada di [PANDUAN.txt](PANDUAN.txt). Ketiga lowongan di dalamnya fiktif.

1. Pilih dari **169 kata kunci IT** dan **115 lokasi** dengan lokasi awal **Indonesia**. Ketik sebagian kata untuk menyaring saran atau gunakan teks bebas pada kedua kolom. LinkedIn dan Indeed menyaring lokasi di server. Hasil portal lain disaring dari teks lokasinya, termasuk alias seperti DKI Jakarta, South Jakarta, atau Jogja, dan provinsi dari kota-kota umum. Lowongan remote/WFH dan lowongan tanpa lokasi tetap ditampilkan. Pilih **Indonesia** untuk melihat semua lokasi.
2. Pilih satu atau beberapa portal. Mulai dari satu halaman per portal. Filter waktu dan pola kerja di panel kiri khusus LinkedIn.
3. Pencarian desktop hanya meminta daftar lowongan. Untuk menghemat waktu, detail yang sudah ada dalam respons Kalibrr dan Dealls dibaca langsung. Di terminal opsi `--details` tetap tersedia.
4. Klik **Cari lowongan**. Hasil muncul per portal. **Hentikan** membatalkan antrean dan jeda. Permintaan yang sedang dikirim bisa perlu waktu hingga batas tunggu. Hasil portal yang sudah selesai tetap tersedia.
5. Klik dua kali baris untuk melihat detail dan membuka tautan asli. Klik judul kolom untuk mengurutkan. Filter **Gaji tercantum** menampilkan baris yang memiliki informasi gaji.
6. Pilih **Filter** dan centang lowongan yang ingin diproses. Klik **Ambil detail**, pilih cakupan, lalu konfirmasi jumlahnya. **Lihat detail** hanya menampilkan data yang tersedia.
7. Klik **Ekspor** untuk menyimpan baris yang dicentang, atau semua baris yang tampil jika tidak ada centang, ke Excel, CSV, atau JSON. Gunakan **Buka JSON** untuk melihat kembali hasil tanpa internet. Riwayat otomatis menyimpan 30 pencarian terbaru.

**Status portal** — Arahkan kursor ke **Gagal**, **Parsial**, **Ditolak**, atau **Dibatasi** untuk melihat penyebabnya. Parsial berarti sebagian data sudah diperoleh saat terjadi gangguan. Bila halaman portal tidak memuat daftar lowongan yang dikenali dan tidak ada pesan "tidak ada lowongan", status menjadi **Gagal** dengan penyebab "struktur halaman kemungkinan berubah", bukan nol hasil. Jika satu portal mengalami gangguan, coba portal lain. Gunakan akses sesuai ketentuan tiap situs.

## Arsip dan Dashboard di desktop

- Tampilan **Baru** menjadi tampilan awal setiap pencarian. Daftar tetap diminta dari portal untuk menemukan iklan baru dan membaca perubahan seperti perpanjangan tenggat. Aplikasi menyembunyikan iklan lama dan memakai kembali detail yang pernah diambil.
- **Semua** menampilkan hasil sesi ini. **Arsip** memuat lowongan unik lintas sesi dan tetap ada setelah riwayat 30 sesi berganti atau dihapus. Pada penggunaan pertama, versi 4 memindahkan salinan hasil riwayat dan lowongan tersimpan ke arsip. Data contoh dikecualikan.
- Identitas utama memakai portal dan ID iklan. Jika ID tidak ada, aplikasi memakai URL tanpa parameter pelacakan yang dikenali atau informasi posisi, perusahaan, dan lokasi. Dalam satu portal, iklan dengan ID berbeda tidak pernah digabung meskipun posisi, perusahaan, dan lokasinya sama. Di tabel pencarian, iklan antarportal hanya digabung bila ketiga informasi tersebut lengkap dan sama serta gajinya tidak bertentangan.
- **Dashboard** memakai arsip lokal. Pilih portal atau waktu pertama kali ditemukan, lalu klik angka atau batang grafik untuk membuka rinciannya. Grafik gaji memakai batas bawah gaji bulanan dalam rupiah yang terbaca. Data tanpa gaji yang sesuai tidak masuk grafik tersebut.
- **Filter > Batas lamaran** menggunakan kalender lokal. Hari ini masih termasuk dalam tenggat. Rentang tujuh hari mencakup hari ini dan enam hari berikutnya. **Kedaluwarsa** berarti tanggal sudah lewat. **Tanpa tanggal** berarti status belum diketahui. Selalu periksa tautan asli untuk memastikan lowongan masih menerima lamaran.

## Tabel dan pengambilan detail

- Ikon di kiri judul Lowongan menyembunyikan atau membuka panel pencarian. Kolom Posisi mengisi sisa ruang dengan lebar minimum 240 piksel. Bila ruang sempit, kolom lain menyusut sampai batas minimumnya sebelum tabel menggulir ke samping. Lebar kolom lain bisa diseret dan tersimpan saat aplikasi ditutup. Gunakan **Tabel** untuk memilih kolom, termasuk status detail, tanggal, pola kerja, tipe, keahlian, dan tenggat. Baris ringkas memiliki tinggi 40 piksel, sedangkan baris dua tingkat 60 piksel. Kerapatan dan pilihan kolom disimpan di SQLite.
- **Filter** berlaku lokal pada tab Pencarian, Favorit, dan Lamaran. Saring menurut kota, portal, pola kerja, tipe, usia posting, status detail, gaji minimum, persentase kecocokan CV, favorit, status pelacakan, dan tenggat. Klik **Reset** untuk menghapus semua filter. Usia dihitung dalam hari kalender, termasuk hari ini. Filter tanggal memerlukan tanggal yang terbaca. Pilih **Sembunyikan kedaluwarsa** bila ingin tetap melihat lowongan tanpa tanggal tutup.
- Batas gaji membandingkan batas bawah numerik dengan mata uang IDR dan periode bulanan eksplisit. Nilai tanpa satuan atau hanya batas atas tidak lolos. Pada mode ringkas, rentang seperti Rp 7–9 jt/bln ditampilkan lebih pendek. Arahkan kursor ke nilai gaji untuk melihat teks aslinya.
- **Semua** mencentang semua hasil yang tampil, termasuk yang perlu digulir. Jika filter diubah, centang baris yang tersembunyi dilepas. **Favorit +** menambahkan semua baris yang dicentang ke Favorit. **Lacak** dan **Lihat detail** selalu untuk baris aktif.
- **Ambil detail** memproses satu baris aktif, baris yang dicentang, atau semua hasil yang tampil. Aplikasi meminta detail secara berurutan dengan jeda per portal, tanpa mengulang pencarian. Lowongan yang sudah diambil atau tidak punya tujuan yang valid dilewati. Detail dianggap **Diambil** hanya bila deskripsi, kualifikasi, atau tanggung jawab terbaca. Bila halaman hanya memberi kolom lain seperti gaji atau pendidikan, kolom itu tetap disimpan tetapi status menjadi **Gagal** agar bisa dicoba lagi. Data contoh tidak mengirim permintaan.
- Klik **Hentikan** untuk menghentikan antrean setelah permintaan aktif. Perubahan diterapkan saat proses berakhir, termasuk saat dihentikan. Riwayat pencarian aktif beserta favorit dan lamaran yang cocok diperbarui. Ringkasan tetap ada jika gagal. Gunakan filter status detail untuk mencoba kembali baris yang gagal.
- Hasil **Buka JSON** di luar riwayat perlu diekspor ulang untuk menyimpan penambahan detail pada berkas baru. Ekspor dapat memuat `detail_status` supaya status pengambilan terbaca ketika diimpor lagi.

## Buat CV

- Halaman **Buat CV** menyusun CV dari formulir: data diri, ringkasan, pengalaman kerja, pendidikan, proyek & organisasi, keahlian, sertifikasi, dan bahasa. Entri bisa ditambah, dihapus, dan diurutkan dengan tombol panah.
- Pratinjau A4 di kanan dibuat dari dokumen yang sama dengan PDF, jadi hasil ekspor sama dengan yang terlihat. Pilih templat **ATS klasik** (paling aman untuk sistem penyaring otomatis) atau **Modern**, serta judul bagian berbahasa Indonesia atau Inggris.
- **Ekspor PDF** menghasilkan PDF A4 berteks yang dapat dibaca ATS. **DOCX** menghasilkan dokumen Word yang bisa disunting lebih lanjut. Keduanya dibuat lokal tanpa layanan eksternal.
- Bagian Keahlian menampilkan saran **Sering dicari di lowongan Anda** dari arsip lokal yang belum ada di CV. Tambahkan hanya yang benar-benar dikuasai.
- **Pakai untuk Cocokkan CV** langsung mengaktifkan skor kecocokan di tabel lowongan. **Isi contoh** memuat CV fiktif untuk demo.
- Isi CV tersimpan otomatis di basis data lokal (tanpa enkripsi) dan tidak pernah dikirim ke portal atau dicatat di log.

## Ruang kerja

- **Favorit** menyimpan lowongan yang ditandai. **Lamaran** melacak delapan tahap dan catatan pribadi secara terpisah. Aplikasi tidak mengirim lamaran.
- **Riwayat** menyediakan Buka hasil, Cari ulang, dan Log sesi. Penghapusan riwayat tidak menghapus favorit atau catatan lamaran.
- **Log aktivitas** menyimpan 10.000 kejadian terakhir dalam SQLite. Filter level, sumber, teks, dan ID sesi berlaku untuk tampilan maupun CSV. Halaman memuat 250 kejadian. Log GUI mencatat metode HTTP, durasi, kegagalan, jeda dan jumlah hasil. URL, parameter pencarian bebas, isi CV dan catatan tidak dicatat dalam log GUI.
- **Cocokkan CV** menerima PDF berbasis teks (30 halaman pertama), DOCX, TXT, atau teks tempel. Batas dokumen 10 MB. Skor dihitung dari persentase istilah keahlian unik yang ada di CV. Sinonim dihitung sebagai istilah yang sama (JS = JavaScript, English = Bahasa Inggris, k8s = Kubernetes), dan keterampilan yang lebih spesifik memenuhi istilah umum, misalnya PostgreSQL untuk SQL atau Laravel untuk PHP. Kecocokan seperti ini ditandai "lewat …". Jika tidak ada daftar keahlian, aplikasi menggunakan kamus istilah umum pada teks lowongan. Skor tidak mengukur peluang diterima. Teks CV disimpan dalam memori selama sesi saja.
- Basis data lokal berada di `%LOCALAPPDATA%\LokerDesk\lokerdesk.sqlite3`. Bila tidak ada akses tulis, aplikasi menampilkan pemberitahuan dan memakai memori sementara. Basis data tidak dienkripsi oleh aplikasi.
- Ekspor GUI dapat menambahkan tahap lamaran dan skor CV. Catatan pribadi tidak ikut diekspor. Isi JSON yang dibuka kembali digunakan sebagai daftar lowongan, bukan untuk mengganti pelacakan lokal.

## Sumber data

| Sumber | Cakupan | Catatan |
|--------|---------|---------|
| LinkedIn | Global | Endpoint guest, filter lokasi & waktu posting |
| JobStreet | Indonesia | Daftar dan detail, gaji rupiah bila tersedia, jeda saat dibatasi |
| Loker.id | Indonesia | Lowongan lokal, berbagai kategori |
| Indeed | Global | Filter lokasi, gaji rupiah bila tersedia |
| Dealls | Indonesia (fresh grad) | API backend resmi, gaji + jumlah pelamar + skills |
| Glints | Indonesia | GraphQL gateway internal. Tanpa login server membatasi 50 lowongan per kata kunci; halaman tambahan dicoba hanya bila server mengizinkan |
| Kalibrr | Indonesia | API internal job board, gaji Rupiah + kuota + WFH/hybrid |

## Menjalankan dari kode sumber

Gunakan Python 3.10 atau lebih baru dengan versi paket yang sesuai. Klik dua kali **`MULAI GUI.bat`** untuk menjalankan GUI dari kode dan memasang dependensi yang belum tersedia. Mode terminal tetap tersedia melalui **`MULAI SCRAPER.bat`**.

```powershell
python -m pip install -r requirements-desktop.txt
python desktop.py
```

Untuk terminal saja, gunakan `python -m pip install -r requirements.txt`. Untuk membuat ulang paket Windows dari sumber, tutup aplikasi terlebih dahulu, pasang PyInstaller dan jalankan `python -m PyInstaller LokerDesk.spec`. Jalankan `.\dist\LokerDesk-5\LokerDesk.exe --self-test` untuk pemeriksaan awal tanpa akses portal.

## Versi web (backend FastAPI)

Folder `web/` berisi tampilan web (React). `server.py` adalah backend-nya: memakai scraper, arsip SQLite, pencocokan CV, ekspor, dan penyusun CV yang sama dengan aplikasi desktop, serta menyajikan hasil build `web/dist`.

```powershell
python -m pip install -r requirements-web.txt
cd web; npm install; npm run build; cd ..
python server.py            # membuka http://127.0.0.1:8765/
```

Atau klik dua kali **`MULAI WEB.bat`** setelah `web/dist` dibuild. Opsi: `--port`, `--db` (bawaan memakai basis data desktop di `%LOCALAPPDATA%\LokerDesk\lokerdesk.sqlite3`, sehingga arsip, riwayat, favorit, dan CV dipakai bersama), `--no-browser`.

- Untuk pengembangan tampilan, jalankan `python server.py --no-browser` lalu `npm run dev` di folder `web`. Vite meneruskan `/api` ke port 8765.
- Secara bawaan server mendengarkan di `127.0.0.1` dan menolak permintaan API dari origin lain.
- Untuk akses jaringan, berikan sertifikat dan kunci TLS (PEM), serta satu atau beberapa `--allowed-host` yang cocok dengan sertifikat. Gunakan sertifikat yang dipercaya peramban perangkat klien.

  ```powershell
  python server.py --host 0.0.0.0 --allowed-host lokerdesk.example --tls-cert cert.pem --tls-key key.pem
  ```

  Buka alamat HTTPS yang dicetak, lalu masukkan kode akses di halaman masuk. Kode acak dicetak terpisah jika `LOKERDESK_TOKEN` atau `--token` tidak disetel. Gunakan kode acak minimal 24 karakter bila ingin menetapkan sendiri. Sesi peramban berlaku hingga delapan jam atau sampai server dihentikan. Semua pengguna yang masuk mengakses ruang kerja yang sama.
- Tanpa backend (misalnya membuka build statis saja), tampilan otomatis memakai mode demo dengan data fiktif.

## Mode Interaktif

```bash
python scraper.py
```

## Mode Command Line

```bash
# Semua portal sekaligus (default)
python scraper.py -k "data analyst" -l "Indonesia" --sources all

# Pilih sumber tertentu
python scraper.py -k "devops" --sources linkedin,loker
python scraper.py -k "developer" --sources jobstreet,indeed -p 3

# Dengan deskripsi lengkap pada portal yang mendukung
python scraper.py -k "data analyst" --details

# Filter LinkedIn: minggu ini + remote
python scraper.py -k "analyst" --posted-within week --work-type remote
```

## Opsi Lengkap

| Opsi | Keterangan |
|------|-----------|
| `--keywords, -k` | Kata kunci pekerjaan |
| `--location, -l` | Lokasi. LinkedIn & Indeed menyaring di server, portal lain disaring dari teks lokasi hasil |
| `--no-location-filter` | Matikan penyaringan lokasi sisi klien untuk portal selain LinkedIn & Indeed |
| `--sources, -s` | Daftar sumber dipisah koma atau `all` |
| `--pages, -p` | Halaman per portal (~10-30 hasil/halaman, default: 10) |
| `--details` | Deskripsi lengkap per lowongan |
| `--format, -f` | Output `xlsx` (default), `csv`, atau `json` |
| `--output, -o` | Nama file tanpa ekstensi |
| `--delay, -d` | Jeda antar request detik (default 3) |
| `--workers` | Portal berbeda yang berjalan paralel (default 3, gunakan 1 untuk serial) |
| `--table-limit` | Jumlah preview di terminal (default 30, gunakan 0 untuk sembunyikan) |
| `--posted-within` | Usia posting: `day`/`week`/`month` (LinkedIn saja) |
| `--work-type` | `onsite`/`remote`/`hybrid` (LinkedIn saja) |
| `--quiet, -q` | Sembunyikan progress bar pada mode serial |

## Performa dan Keamanan Request

- Secara default maksimal 3 portal **berbeda** dicari bersamaan. Urutan hasil tetap
  mengikuti urutan sumber yang dipilih.
- Request dalam portal yang sama tetap serial dan tetap mematuhi `--delay`.
- `--delay` hanya diterapkan sebelum request berikutnya, sehingga tidak ada waktu
  tunggu sia-sia setelah halaman terakhir.
- Umumnya HTTP 429 dan galat server sementara mendapat hingga 5 percobaan dengan jeda bertingkat. HTTP 404 tidak diulang.
- JobStreet langsung berhenti untuk HTTP 403. Untuk 429, aplikasi mencoba ulang paling banyak sekali setelah 30 detik atau sesuai `Retry-After`. Jika server meminta lebih dari 60 detik, aplikasi langsung menunda akses. Penolakan, pembatasan berulang, atau permintaan tunggu panjang menjeda JobStreet di proses yang sama selama minimal 120 detik atau lebih sesuai permintaan server. Hasil halaman sebelumnya tetap tersedia.
- Pacing adaptif per portal: setiap portal yang mengirim HTTP 429 membuat jeda
  antar-request portal tersebut dinaikkan otomatis (maksimum 45 detik), lalu
  diturunkan perlahan setelah portal kembali normal — mencegah satu halaman
  gagal merusak seluruh portal.
- Gunakan `--workers 1` bila ingin perilaku sepenuhnya serial.

## Data dan ekspor

Pada mode terminal, hasil tersimpan di **folder tanggal scraping** (mis. `2026-09-12/`), sehingga
hasil dari hari berbeda tidak tercampur. Jika `--output` memuat direktori
eksplisit, lokasi itu yang dipakai apa adanya.

Hasil dasar memuat 31 kolom data. Excel menambahkan nomor urut, filter, dan tautan yang dapat diklik. Kolom dasar mencakup portal, ID, posisi, perusahaan, lokasi, tanggal, tipe kerja, level, industri, pelamar, gaji, tag, tautan, dan deskripsi.

Informasi tambahan bergantung pada respons portal dan data terstruktur `JobPosting` (JSON-LD) yang tersedia di halaman detail.

- Pola kerja, keahlian, pendidikan, pengalaman, kualifikasi, tanggung jawab, dan fungsi pekerjaan.
- Tunjangan, batas lamaran, kuota, dan tautan perusahaan. Kuota lowongan terpisah dari jumlah pelamar.
- Batas gaji minimum dan maksimum numerik, mata uang, dan periode jika tersedia. Bandingkan nilai dengan mata uang dan periode yang sama.
- Waktu pengambilan dalam UTC.

Pada mode terminal, duplikat dicocokkan berdasarkan posisi, perusahaan, dan lokasi. Jika sama, hasil dari portal yang lebih dahulu di daftar dipertahankan. Dua iklan berbeda dengan tiga nilai yang sama bisa tergabung.

## Struktur Kode

```
desktop.py            # GUI dan antrean pencarian
desktop_style.py      # Tema terang/gelap, token warna, dan ikon lokal
search_choices.py     # Saran posisi IT dan lokasi Indonesia
vacancies.py          # Arsip SQLite, identitas iklan, dan tenggat
dashboard.py          # Grafik dan ringkasan arsip lokal
resume.py             # Model CV, HTML, teks, PDF, dan DOCX
resume_page.py        # Halaman Buat CV dan pratinjau A4
desk_widgets.py       # Komponen tabel dan kontrol
desk_pages.py         # Riwayat, log, CV, dan lamaran
results_filters.py    # Filter tabel dan gaji ringkas
detail_queue.py       # Pilihan cakupan dan antrean detail
workspace_data.py     # Penyimpanan SQLite
cv_match.py           # Pembacaan dan pencocokan CV
job_schema.py         # Kolom bersama dan label
scraper.py            # CLI utama multi-portal + mode interaktif
server.py             # Backend web FastAPI untuk folder web/
debuglog.py           # Log debug JSONL opsional + ringkasan CLI
export.py             # Tabel terminal + simpan xlsx/csv/json
scrapers/
├── enrichment.py     # Pengambilan detail per lowongan
├── location.py       # Filter lokasi sisi klien dan alias wilayah
├── details.py        # Data terstruktur JobPosting dan gaji
├── common.py         # Session, retry, delay, helper skema data
├── linkedin.py       # LinkedIn guest endpoint
├── jobstreet.py      # JobStreet, penanganan pembatasan akses
├── loker.py          # Loker.id
├── indeed.py         # Indeed (Cloudflare bypass via curl_cffi)
├── dealls.py          # Dealls via API backend
├── glints.py          # Glints via GraphQL gateway internal
├── kalibrr.py         # Kalibrr via API internal job board
```

Menambah portal baru: buat modul di `scrapers/` yang mengekspor `SOURCE`
dan fungsi `scrape(...)`, lalu daftarkan di `scrapers/__init__.py`.

## Log debug (untuk developer dan agen AI)

Log aktivitas di aplikasi sengaja ringkas dan tidak memuat URL. Untuk menelusuri masalah portal, aktifkan log debug terstruktur:

```powershell
python server.py --debug                     # atau: set LOKERDESK_DEBUG=1
python scraper.py -k "data analyst" -s loker --debug
python debuglog.py summary                   # masalah terbaru per portal
python debuglog.py tail --run <id-sesi> -n 50
python debuglog.py tail --portal indeed --level warning
```

- `logs/debug-YYYYMMDD.jsonl` berisi satu objek JSON per baris dengan `event` (`http`, `issue`, `parse`, `parse_unrecognized`, `portal_start`/`portal_end`, `detail`, `run_start`/`run_end`, `exception`) serta konteks `run`, `portal`, dan `kind`. ID sesi sama dengan kolom **Sesi** di log aktivitas.
- Event `http` memuat URL, parameter, status, durasi, ukuran, header diagnostik (mis. `cf-mitigated`, `retry-after`), dan potongan isi bila status bukan 200. `portal_end` memuat jumlah hasil, jumlah yang disaring lokasi, dan penyebab error.
- Bila parser tidak mengenali halaman, HTML mentah disimpan di `logs/snapshots/` (50 terbaru) dan path-nya dicatat di event `parse_unrecognized`.
- Log memuat kata kunci pencarian dan potongan respons portal, tetapi tidak pernah memuat header permintaan, cookie, token, isi CV, atau catatan lamaran. Berkas disimpan lokal dan dihapus setelah 7 hari.

## Pengujian

```powershell
python -m unittest discover -s tests -v
```

Tes lokal memakai respons simulasi. Tes GUI memerlukan dependensi desktop. Untuk mengecek akses jaringan gunakan `python scraper.py -k "data analyst" -p 1 -s all --table-limit 0`. Uji ini mengirim permintaan asli dan menyimpan hasil jika tersedia. Pembatasan jaringan, perubahan format halaman, dan status HTTP dari masing-masing portal dapat memengaruhi hasil.
