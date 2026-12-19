import { filled, lines, resumeText, skillGroups } from "@/lib/resume"
import type { Resume } from "@/lib/types"

export type Check = { id: string; ok: boolean; title: string; hint: string }

export const validEmail = (value: string) => /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(value.trim())
export const wordCount = (text: string) => (text.trim() ? text.trim().split(/\s+/).length : 0)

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

  return [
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
    { id: "pages", ok: pages <= 2, title: "Maksimal 2 halaman", hint: `Sekarang sekitar ${pages} halaman. Coba templat Ringkas atau sembunyikan bagian yang kurang relevan.` },
    {
      id: "privacy", ok: !sensitive, title: "Tanpa data pribadi sensitif",
      hint: "NIK, agama, status pernikahan, dan golongan darah sebaiknya tidak dicantumkan kecuali diminta.",
    },
  ]
}
