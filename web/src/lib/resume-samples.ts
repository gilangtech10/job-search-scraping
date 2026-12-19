import { blankResume } from "@/lib/resume"
import type { Resume, ResumeEntry } from "@/lib/types"

/** Contoh CV fiktif untuk berbagai bidang. Dipakai sebagai titik awal yang disunting pengguna. */

const job = (role: string, org: string, place: string, start: string, end: string, ...details: string[]): ResumeEntry =>
  ({ role, org, place, start, end, details: details.join("\n") })
const school = (degree: string, name: string, place: string, start: string, end: string, details = ""): ResumeEntry =>
  ({ degree, school: name, place, start, end, details })
const sample = (data: Partial<Resume>): Resume => ({ ...blankResume(), phone: "0812-3456-7890", ...data })

export const SAMPLES: { key: string; label: string; hint: string; resume: Resume }[] = [
  {
    key: "fresh", label: "Fresh graduate", hint: "Pendidikan, magang, dan organisasi",
    resume: sample({
      template: "modern",
      order: ["summary", "education", "experience", "projects", "skills", "certifications", "publications", "awards", "languages", "custom"],
      name: "Dimas Arya Pratama", headline: "Lulusan Manajemen · Pemasaran",
      email: "dimas.pratama@email.com", location: "Semarang, Jawa Tengah", links: "linkedin.com/in/dimascontoh",
      summary:
        "Lulusan S1 Manajemen dengan minat di bidang pemasaran. Berpengalaman magang 4 bulan mengelola konten media " +
        "sosial dan memimpin divisi acara kampus dengan 300 peserta. Terbiasa bekerja dengan tenggat dan target.",
      education: [
        school("S1 Manajemen", "Universitas Contoh", "Semarang", "2022", "2026",
          "IPK 3,58 / 4,00\nSkripsi: Pengaruh ulasan daring terhadap keputusan pembelian"),
      ],
      experience: [
        job("Magang Pemasaran", "PT Contoh Kreasi", "Semarang", "Feb 2025", "Jun 2025",
          "Menyusun 40 konten Instagram dan menaikkan jangkauan akun 25% dalam 4 bulan",
          "Merekap hasil kampanye mingguan di Excel untuk rapat tim"),
      ],
      projects: [
        job("Ketua Divisi Acara", "Himpunan Mahasiswa Manajemen", "", "2024", "2025",
          "Memimpin 12 anggota menyelenggarakan seminar dengan 300 peserta",
          "Mengelola anggaran acara Rp15 juta"),
      ],
      skills: "Alat: Microsoft Excel, PowerPoint, Canva, Google Analytics\nKeahlian: Media Sosial, Copywriting, Presentasi, Kerja Sama Tim",
      awards: "Juara 2 Lomba Rencana Bisnis tingkat universitas (2024)",
      languages: "Indonesia — penutur asli\nInggris — menengah",
    }),
  },
  {
    key: "smk", label: "Lulusan SMA/SMK", hint: "Praktik kerja, keterampilan, dan kesiapan kerja",
    resume: sample({
      order: ["summary", "education", "experience", "skills", "certifications", "projects", "publications", "awards", "languages", "custom"],
      name: "Andi Saputra", headline: "Operator Produksi", email: "andi.saputra@email.com", location: "Bekasi, Jawa Barat",
      summary:
        "Lulusan SMK Teknik Pemesinan dengan pengalaman praktik kerja 6 bulan di lini produksi. Terbiasa bekerja sesuai " +
        "SOP, teliti memeriksa hasil, dan siap bekerja dengan sistem sif.",
      education: [school("SMK Teknik Pemesinan", "SMK Contoh 1", "Bekasi", "2022", "2025", "Nilai uji kompetensi 88")],
      experience: [
        job("Praktik Kerja Lapangan", "PT Contoh Manufaktur", "Cikarang", "Jul 2024", "Des 2024",
          "Mengoperasikan mesin bubut dan frais untuk 150 komponen per hari",
          "Memeriksa ukuran 30 sampel produk per sif dengan jangka sorong dan mencatat hasilnya"),
      ],
      skills: "Mesin Bubut, Mesin Frais, Gambar Teknik, K3, 5R, Jangka Sorong, Microsoft Excel",
      certifications: "Sertifikat Kompetensi Teknik Pemesinan (2025)",
      languages: "Indonesia — penutur asli",
      customTitle: "Lisensi & Kesediaan", custom: "SIM C\nBersedia bekerja sistem sif dan lembur",
    }),
  },
  {
    key: "admin", label: "Administrasi & keuangan", hint: "Dokumen, pembukuan, dan laporan",
    resume: sample({
      template: "formal",
      name: "Siti Rahmawati", headline: "Staf Administrasi & Keuangan",
      email: "siti.rahmawati@email.com", location: "Surabaya, Jawa Timur",
      summary:
        "Staf administrasi dengan pengalaman 4 tahun menangani dokumen, pembukuan, dan penagihan. Teliti mengelola data " +
        "dan terbiasa menyelesaikan laporan bulanan tepat waktu.",
      experience: [
        job("Staf Administrasi Keuangan", "PT Contoh Sejahtera", "Surabaya", "Agu 2023", "",
          "Memproses rata-rata 200 faktur per bulan dengan selisih di bawah 1%",
          "Menyusun laporan kas dan rekonsiliasi bank setiap bulan",
          "Merapikan arsip digital sehingga pencarian dokumen turun dari 10 menit menjadi 2 menit"),
        job("Admin Gudang", "CV Contoh Logistik", "Sidoarjo", "Jan 2022", "Jul 2023",
          "Mencatat barang masuk dan keluar untuk 1.200 jenis barang",
          "Menjalankan stok opname bulanan bersama 5 petugas gudang"),
      ],
      education: [school("D3 Akuntansi", "Politeknik Contoh", "Surabaya", "2018", "2021", "IPK 3,45 / 4,00")],
      skills: "Alat: Microsoft Excel, Accurate, Google Sheets\nKeahlian: Pembukuan, Rekonsiliasi Bank, Penagihan, Pengarsipan, Surat Menyurat",
      certifications: "Brevet Pajak A & B (2022)",
      languages: "Indonesia — penutur asli\nInggris — dasar",
    }),
  },
  {
    key: "sales", label: "Penjualan & layanan pelanggan", hint: "Target, toko, dan pelanggan",
    resume: sample({
      template: "modern", accent: "green",
      name: "Yohanes Nugroho", headline: "Sales Executive", email: "yohanes.nugroho@email.com", location: "Medan, Sumatera Utara",
      summary:
        "Tenaga penjualan dengan pengalaman 5 tahun di ritel dan distribusi. Konsisten melampaui target, membangun " +
        "hubungan jangka panjang dengan pelanggan, dan membimbing anggota tim baru.",
      experience: [
        job("Sales Executive", "PT Contoh Distribusi", "Medan", "Mar 2023", "",
          "Mencapai 115% target penjualan tahunan pada 2024",
          "Membuka 35 toko mitra baru di 4 kabupaten",
          "Melatih 6 tenaga penjualan baru"),
        job("Pramuniaga", "Toko Contoh Elektronik", "Medan", "Jun 2020", "Feb 2023",
          "Melayani sekitar 50 pelanggan per hari dan menangani keluhan purnajual",
          "Meraih penjualan aksesori tertinggi selama 3 kuartal"),
      ],
      education: [school("SMA IPS", "SMA Contoh 3", "Medan", "2017", "2020")],
      skills: "Negosiasi, Prospek Pelanggan, Layanan Pelanggan, Penanganan Keluhan, CRM, Microsoft Office",
      awards: "Sales Terbaik Wilayah Sumatera, PT Contoh Distribusi (2024)",
      languages: "Indonesia — penutur asli",
      customTitle: "Lisensi", custom: "SIM A dan SIM C",
    }),
  },
  {
    key: "nurse", label: "Tenaga kesehatan", hint: "STR, asuhan pasien, dan pelatihan",
    resume: sample({
      template: "formal", accent: "green",
      order: ["summary", "experience", "education", "certifications", "skills", "projects", "publications", "awards", "languages", "custom"],
      name: "Maria Kristina", headline: "Perawat", email: "maria.kristina@email.com", location: "Makassar, Sulawesi Selatan",
      summary:
        "Perawat dengan pengalaman 3 tahun di ruang rawat inap dan gawat darurat. Terbiasa melakukan asuhan keperawatan, " +
        "triase, dan edukasi pasien sesuai standar keselamatan pasien.",
      experience: [
        job("Perawat Rawat Inap", "RS Contoh Sehat", "Makassar", "Jan 2023", "",
          "Merawat 8–10 pasien per sif bersama dokter dan tim gizi",
          "Mendokumentasikan asuhan keperawatan di rekam medis elektronik",
          "Membimbing 4 mahasiswa praktik setiap semester"),
      ],
      education: [
        school("Profesi Ners", "Universitas Contoh", "Makassar", "2021", "2022"),
        school("S1 Keperawatan", "Universitas Contoh", "Makassar", "2017", "2021", "IPK 3,60 / 4,00"),
      ],
      skills: "Asuhan Keperawatan, Triase, Pemasangan Infus, Perawatan Luka, Rekam Medis Elektronik, Komunikasi Pasien",
      certifications: "Surat Tanda Registrasi (STR) aktif\nBasic Trauma Cardiac Life Support (2024)",
      languages: "Indonesia — penutur asli\nInggris — dasar",
    }),
  },
  {
    key: "academic", label: "Akademisi & peneliti", hint: "Publikasi, penelitian, dan pengajaran",
    resume: sample({
      template: "formal",
      order: ["summary", "education", "experience", "publications", "projects", "awards", "skills", "certifications", "languages", "custom"],
      name: "Bagas Wicaksono", headline: "Dosen & Peneliti Ilmu Lingkungan",
      email: "bagas.wicaksono@email.com", location: "Yogyakarta", links: "orcid.org/0000-0000-0000-0000",
      summary:
        "Dosen dan peneliti dengan pengalaman 4 tahun di bidang kualitas air. Menulis di jurnal nasional dan internasional, " +
        "membimbing tugas akhir, serta mengelola penelitian bersama pemerintah daerah.",
      education: [
        school("S2 Ilmu Lingkungan", "Universitas Contoh", "Yogyakarta", "2019", "2021", "Tesis: Pemetaan kualitas air sungai perkotaan"),
        school("S1 Biologi", "Universitas Contoh", "Yogyakarta", "2015", "2019", "IPK 3,70 / 4,00"),
      ],
      experience: [
        job("Dosen", "Universitas Contoh", "Yogyakarta", "Agu 2022", "",
          "Mengampu 4 mata kuliah dengan total 160 mahasiswa per semester",
          "Membimbing 18 tugas akhir hingga lulus"),
      ],
      projects: [
        job("Ketua Peneliti", "Hibah Penelitian Contoh", "", "2023", "2024",
          "Memimpin 5 peneliti memantau kualitas air di 12 titik sungai"),
      ],
      publications:
        "Wicaksono, B., & Contoh, A. (2024). Kualitas air sungai perkotaan. Jurnal Contoh Lingkungan, 12(2), 45–58. https://doi.org/10.0000/contoh.2024\n" +
        "Wicaksono, B. (2023). Pemantauan air berbasis warga. Prosiding Seminar Contoh, 101–110.",
      skills: "Alat: SPSS, R, QGIS, Mendeley\nKeahlian: Metodologi Penelitian, Penulisan Ilmiah, Analisis Statistik",
      languages: "Indonesia — penutur asli\nInggris — profesional",
    }),
  },
  {
    key: "data", label: "IT & data", hint: "Keahlian teknis, proyek, dan portofolio",
    resume: sample({
      name: "Rina Putri Lestari", headline: "Data Analyst · SQL, Python, Power BI",
      email: "rina.lestari@email.com", location: "Bandung, Jawa Barat",
      links: "linkedin.com/in/rinalestari\ngithub.com/rinalestari",
      summary:
        "Data analyst dengan pengalaman 3 tahun mengolah data penjualan dan operasional. Terbiasa membangun " +
        "dashboard Power BI dan otomatisasi laporan dengan Python sehingga keputusan bisnis dapat diambil lebih cepat.",
      experience: [
        job("Data Analyst", "PT Contoh Niaga Digital", "Jakarta (Hybrid)", "Mar 2023", "",
          "Membangun 12 dashboard Power BI untuk tim penjualan dan keuangan",
          "Mengotomatiskan laporan mingguan dengan Python, menghemat 6 jam kerja per minggu",
          "Menganalisis churn pelanggan dan menurunkan angka churn 8% dalam dua kuartal"),
        job("Junior Data Analyst", "CV Contoh Retail", "Bandung", "Jan 2022", "Feb 2023",
          "Menyusun query SQL untuk laporan stok harian 40 cabang",
          "Membersihkan dan memvalidasi data transaksi"),
      ],
      education: [school("S1 Sistem Informasi", "Universitas Contoh", "Bandung", "2017", "2021", "IPK 3,62 / 4,00")],
      projects: [
        job("Dashboard Harga Pangan", "Proyek pribadi", "", "2024", "2024",
          "Mengolah data harga dari 34 provinsi dan menyajikannya di Tableau Public"),
      ],
      skills: "Analisis: SQL, Python, Statistik, Data Cleaning\nVisualisasi: Power BI, Tableau, Excel",
      certifications: "Google Data Analytics Professional Certificate (2023)\nMicrosoft PL-300 Power BI Data Analyst (2024)",
      languages: "Indonesia — penutur asli\nInggris — profesional (TOEFL ITP 560)",
    }),
  },
]
