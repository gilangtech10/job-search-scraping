import { filled, lines, resumeText, skillGroups, type EntryKind } from "@/lib/resume"
import { SAMPLES } from "@/lib/resume-samples"
import type { Resume } from "@/lib/types"

export type Check = { id: string; ok: boolean; title: string; hint: string }

export const validEmail = (value: string) => /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(value.trim())
export const wordCount = (text: string) => (text.trim() ? text.trim().split(/\s+/).length : 0)

const KINDS: EntryKind[] = ["experience", "education", "projects"]
const LISTS = ["certifications", "publications", "awards", "custom"] as const

/** Isi yang khas contoh. Nilai umum seperti nama kota, gelar, atau sertifikat asli tidak ikut dihitung. */
function traces(resume: Resume) {
  const entries = KINDS.flatMap((kind) => filled(resume, kind))
  return {
    nama: [resume.name], email: [resume.email], "nomor telepon": [resume.phone], tautan: lines(resume.links), ringkasan: [resume.summary],
    "perusahaan atau institusi": entries.map((e) => e.org || e.school || ""),
    pencapaian: entries.flatMap((e) => lines(e.details)).filter((l) => l.length > 25),
    "informasi pendukung": LISTS.flatMap((key) => lines(resume[key])).filter((l) => /contoh/i.test(l)),
  }
}

const SAMPLE_VALUES = new Set(
  SAMPLES.flatMap(({ resume }) => Object.entries(traces(resume)).flatMap(([name, values]) =>
    values.filter((v) => v.trim() && (name !== "perusahaan atau institusi" || /contoh/i.test(v))).map((v) => `${name}:${v.trim()}`)))
)

/** Nama kolom yang masih berisi data dari contoh. */
export function sampleLeftovers(resume: Resume): string[] {
  return Object.entries(traces(resume))
    .filter(([name, values]) => values.some((v) => SAMPLE_VALUES.has(`${name}:${v.trim()}`)))
    .map(([name]) => name)
}

/** Daftar periksa berbasis aturan sederhana. Hasilnya saran penulisan, bukan penilaian peluang diterima. */
export function checkResume(resume: Resume, pages: number): Check[] {
  const work = [...filled(resume, "experience"), ...filled(resume, "projects")]
  const points = work.flatMap((e) => lines(e.details))
  const measured = points.filter((p) => /\d/.test(p)).length
  const long = points.filter((p) => wordCount(p) > 30).length
  const undated = [...work, ...filled(resume, "education")].filter((e) => !e.start.trim() && !e.end.trim()).length
  const summary = wordCount(resume.summary)
  const skills = skillGroups(resume.skills).reduce((n, g) => n + g.skills.length, 0)
  const missing = [
    !resume.name.trim() && "nama", !validEmail(resume.email) && "email yang valid",
    !resume.phone.trim() && "nomor telepon", !resume.location.trim() && "domisili",
  ].filter(Boolean)
  const sensitive = /\b(NIK|(no\.?|nomor) KTP|agama|golongan darah|status (pernikahan|perkawinan))\b/i.test(resumeText(resume))

  const leftovers = sampleLeftovers(resume)

  return [
    {
      id: "sample", ok: !leftovers.length, title: "Tanpa isi contoh",
      hint: `Ganti dengan data Anda: ${leftovers.join(", ")}.`,
    },
    { id: "contact", ok: !missing.length, title: "Kontak lengkap", hint: `Lengkapi ${missing.join(", ")}.` },
    {
      id: "summary", ok: summary >= 20 && summary <= 80, title: "Ringkasan 20–80 kata",
      hint: summary > 80 ? `Sekarang ${summary} kata. Sisakan hal yang paling relevan.` : `Sekarang ${summary} kata. Sebutkan bidang, lama pengalaman, dan keahlian utama.`,
    },
    {
      id: "points", ok: work.length > 0 && work.every((e) => lines(e.details).length > 0), title: "Setiap pengalaman punya penjelasan",
      hint: work.length ? "Isi pencapaian atau tugas di setiap pengalaman dan proyek." : "Tambahkan pengalaman kerja, magang, organisasi, atau proyek.",
    },
    {
      id: "numbers", ok: measured >= 2, title: "Pencapaian terukur",
      hint: "Cantumkan angka pada minimal 2 poin, misalnya jumlah pelanggan, target, atau waktu yang dihemat.",
    },
    { id: "length", ok: !long, title: "Poin singkat", hint: `${long} poin lebih dari 30 kata. Pecah atau ringkas.` },
    { id: "dates", ok: !undated, title: "Periode tercantum", hint: `${undated} entri belum punya tahun mulai atau selesai.` },
    { id: "skills", ok: skills >= 5, title: "Minimal 5 keahlian", hint: `Baru ${skills} keahlian. Ambil istilah dari iklan lowongan yang memang Anda kuasai.` },
    { id: "pages", ok: pages <= 2, title: "Maksimal 2 halaman", hint: `Sekarang sekitar ${pages} halaman. Rapatkan lewat Tata letak, coba templat Ringkas, atau sembunyikan bagian yang kurang relevan.` },
    {
      id: "privacy", ok: !sensitive, title: "Tanpa data pribadi sensitif",
      hint: "NIK, agama, status pernikahan, dan golongan darah sebaiknya tidak dicantumkan kecuali diminta.",
    },
  ]
}
