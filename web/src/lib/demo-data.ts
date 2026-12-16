import type { Job, Resume } from "@/lib/types"

/** Data contoh fiktif untuk mode demo. Nama perusahaan dan lowongan tidak nyata. */

const COMPANIES = [
  "PT Nusantara Data Solusi", "Arunika Teknologi", "PT Sinar Digital Mandiri", "Kopi Kode Studio",
  "PT Bentala Logistik", "Rimba Finansial Digital", "Lentera Edukasi Indonesia", "Samudra Retail Group",
  "PT Cakra Awan Nusantara", "Mitra Sehat Digital", "PT Garuda Sistem Integrasi", "Pelita Agro Tech",
]
const LOCATIONS = [
  "Jakarta Selatan, DKI Jakarta", "Jakarta Pusat, DKI Jakarta", "Bandung, Jawa Barat", "Surabaya, Jawa Timur",
  "Yogyakarta, DI Yogyakarta", "Tangerang Selatan, Banten", "Semarang, Jawa Tengah", "Denpasar, Bali", "Remote",
]
const ROLES: [string, string][] = [
  ["Data Analyst", "SQL, Python, Power BI, Excel"],
  ["Senior Data Analyst", "SQL, Python, Tableau, Statistik, dbt"],
  ["Business Intelligence Analyst", "Power BI, SQL, DAX, Excel"],
  ["Data Engineer", "Python, Airflow, SQL, Spark, GCP"],
  ["Backend Engineer (Golang)", "Go, PostgreSQL, Docker, Kubernetes, gRPC"],
  ["Frontend Developer React", "React, TypeScript, Tailwind CSS, Git"],
  ["Full Stack Developer", "Node.js, React, PostgreSQL, Docker"],
  ["IT Support Staff", "Troubleshooting, Windows, Jaringan, Helpdesk"],
  ["DevOps Engineer", "AWS, Terraform, Kubernetes, CI/CD, Linux"],
  ["QA Engineer", "Selenium, Cypress, API Testing, Jira"],
  ["UI/UX Designer", "Figma, User Research, Prototyping, Design System"],
  ["Mobile Developer (Flutter)", "Flutter, Dart, Firebase, REST API"],
  ["Machine Learning Engineer", "Python, PyTorch, MLOps, SQL"],
  ["Product Analyst", "SQL, Amplitude, Excel, A/B Testing"],
  ["System Administrator", "Linux, Bash, Jaringan, Virtualisasi"],
]
const PORTALS = ["linkedin", "jobstreet", "glints", "kalibrr", "dealls", "indeed", "loker"]
const MODES = ["Hybrid", "Remote", "On-site", ""]
const TYPES = ["Penuh waktu", "Kontrak", "Magang", "Penuh waktu"]

function seeded(seed: number) {
  let value = seed
  return () => {
    value = (value * 16807) % 2147483647
    return (value - 1) / 2147483646
  }
}

function iso(offset: number) {
  const d = new Date()
  d.setDate(d.getDate() + offset)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`
}

function key(job: Job) {
  return `${job.source}-${job.job_id}`
}

export function makeJobs(count = 84, seed = 7): Job[] {
  const rand = seeded(seed)
  const pick = <T,>(list: T[]) => list[Math.floor(rand() * list.length)]
  const jobs: Job[] = []
  for (let i = 0; i < count; i++) {
    const [title, skills] = ROLES[i % ROLES.length]
    const source = PORTALS[Math.floor(rand() * PORTALS.length)]
    const hasPay = rand() > 0.35
    const low = Math.round((5 + rand() * 18) * 2) / 2
    const high = low + Math.round(rand() * 8)
    const deadline = rand() > 0.3 ? iso(Math.floor(rand() * 24) - 4) : ""
    const base: Job = {
      _key: "",
      source,
      job_id: `${1000 + i}`,
      title: i % 7 === 0 ? `${title} — Tim Pembayaran` : title,
      company: pick(COMPANIES),
      location: pick(LOCATIONS),
      url: `https://example.com/lowongan/${1000 + i}`,
      posted_date: iso(-Math.floor(rand() * 21)),
      employment_type: pick(TYPES),
      work_arrangement: pick(MODES),
      salary: hasPay ? `Rp ${low.toLocaleString("id-ID")} – ${high.toLocaleString("id-ID")} juta / bulan` : rand() > 0.5 ? "Kompetitif" : "",
      salary_min: hasPay ? low * 1_000_000 : "",
      salary_max: hasPay ? high * 1_000_000 : "",
      currency: hasPay ? "IDR" : "",
      salary_period: hasPay ? "MONTH" : "",
      deadline,
      skills,
      experience: pick(["Fresh graduate", "1–2 tahun", "2–4 tahun", "3–5 tahun", "5+ tahun"]),
      education: pick(["D3", "S1", "S1 Informatika / Sistem Informasi", ""]),
      applicants: source === "dealls" ? Math.floor(rand() * 180) : "",
      description:
        `Contoh fiktif untuk mode demo. Sebagai ${title} Anda akan bekerja bersama tim lintas fungsi ` +
        "untuk membangun produk digital, menganalisis kebutuhan, dan memastikan kualitas hasil kerja.",
      qualifications: `Menguasai ${skills}.\nMampu berkomunikasi dengan baik.\nTerbiasa bekerja dalam tim agile.`,
      benefits: rand() > 0.5 ? "BPJS Kesehatan & Ketenagakerjaan\nTunjangan internet\nCuti 14 hari" : "",
    }
    const detail = rand()
    jobs.push({
      ...base,
      _key: key({ ...base }),
      _state: detail > 0.75 ? "Diambil" : detail > 0.6 ? "Tersedia" : "Ringkas",
    })
  }
  return jobs
}

export const SAMPLE_RESUME: Resume = {
  lang: "id",
  template: "ats",
  name: "Rina Putri Lestari",
  headline: "Data Analyst · SQL, Python, Power BI",
  email: "rina.lestari@email.com",
  phone: "0812-3456-7890",
  location: "Bandung, Jawa Barat",
  links: "linkedin.com/in/rinalestari\ngithub.com/rinalestari",
  summary:
    "Data analyst dengan pengalaman 3 tahun mengolah data penjualan dan operasional. Terbiasa membangun " +
    "dashboard Power BI dan otomatisasi laporan dengan Python sehingga keputusan bisnis dapat diambil lebih cepat.",
  experience: [
    {
      role: "Data Analyst", org: "PT Contoh Niaga Digital", place: "Jakarta (Hybrid)", start: "Mar 2023", end: "",
      details:
        "Membangun 12 dashboard Power BI untuk tim penjualan dan keuangan\n" +
        "Mengotomatiskan laporan mingguan dengan Python, menghemat 6 jam kerja per minggu\n" +
        "Menganalisis churn pelanggan dan menurunkan angka churn 8% dalam dua kuartal",
    },
    {
      role: "Junior Data Analyst", org: "CV Contoh Retail", place: "Bandung", start: "Jan 2022", end: "Feb 2023",
      details: "Menyusun query SQL untuk laporan stok harian 40 cabang\nMembersihkan dan memvalidasi data transaksi",
    },
  ],
  education: [
    { degree: "S1 Sistem Informasi", school: "Universitas Contoh", place: "Bandung", start: "2017", end: "2021", details: "IPK 3,62 / 4,00" },
  ],
  projects: [
    { role: "Dashboard Harga Pangan", org: "Proyek pribadi", place: "", start: "2024", end: "2024", details: "Mengolah data harga dari 34 provinsi dan menyajikannya di Tableau Public" },
  ],
  skills: "SQL, Python, Power BI, Tableau, Excel, Statistik, Data Cleaning, Komunikasi",
  certifications: "Google Data Analytics Professional Certificate (2023)\nMicrosoft PL-300 Power BI Data Analyst (2024)",
  languages: "Indonesia — penutur asli\nInggris — profesional (TOEFL ITP 560)",
}

export const ROLE_SUGGESTIONS = [
  "Data Analyst", "Data Scientist", "Data Engineer", "Business Intelligence", "Software Engineer",
  "Backend Developer", "Frontend Developer", "Full Stack Developer", "Mobile Developer", "Flutter Developer",
  "DevOps Engineer", "Cloud Engineer", "IT Support", "System Administrator", "Network Engineer",
  "QA Engineer", "UI/UX Designer", "Product Manager", "Product Analyst", "Machine Learning Engineer",
  "Cyber Security", "Database Administrator", "Scrum Master", "Technical Writer", "IT Project Manager",
]

export const LOCATION_SUGGESTIONS = [
  "Indonesia", "Jakarta", "Jakarta Selatan", "Bandung", "Surabaya", "Yogyakarta", "Semarang", "Medan",
  "Makassar", "Denpasar", "Tangerang", "Bekasi", "Depok", "Bogor", "Malang", "Batam", "Remote",
]
