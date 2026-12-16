import type { Resume, ResumeEntry } from "@/lib/types"

/** Model CV yang sama dengan resume.py: dipakai untuk pratinjau dan teks pencocokan. */

export const HEADINGS = {
  id: { summary: "Ringkasan", experience: "Pengalaman Kerja", education: "Pendidikan", projects: "Proyek & Organisasi", skills: "Keahlian", certifications: "Sertifikasi", languages: "Bahasa", present: "Sekarang" },
  en: { summary: "Summary", experience: "Work Experience", education: "Education", projects: "Projects & Organizations", skills: "Skills", certifications: "Certifications", languages: "Languages", present: "Present" },
} as const

export type EntryKind = "experience" | "education" | "projects"

export function blankResume(): Resume {
  return {
    lang: "id", template: "ats", name: "", headline: "", email: "", phone: "", location: "", links: "",
    summary: "", skills: "", certifications: "", languages: "",
    experience: [blankEntry("experience")], education: [blankEntry("education")], projects: [],
  }
}

export function blankEntry(kind: EntryKind): ResumeEntry {
  return kind === "education"
    ? { degree: "", school: "", place: "", start: "", end: "", details: "" }
    : { role: "", org: "", place: "", start: "", end: "", details: "" }
}

export function normalizeResume(value: Partial<Resume> | null | undefined): Resume {
  const base = blankResume()
  if (!value) return base
  return {
    ...base,
    ...Object.fromEntries(Object.entries(value).filter(([, v]) => v !== null && v !== undefined)),
    experience: value.experience ?? [],
    education: value.education ?? [],
    projects: value.projects ?? [],
  } as Resume
}

export const lines = (text: string) =>
  text.split("\n").map((l) => l.replace(/^\s*[-•*·]\s*/, "").trim()).filter(Boolean)

export const items = (text: string) => text.split(/[,;\n]/).map((p) => p.trim()).filter(Boolean)

export function period(entry: ResumeEntry, lang: Resume["lang"]) {
  const start = entry.start.trim()
  let end = entry.end.trim()
  if (start && !end) end = HEADINGS[lang].present
  return [start, end].filter(Boolean).join(" – ")
}

export function filled(resume: Resume, kind: EntryKind) {
  return resume[kind].filter((e) => Object.values(e).some((v) => String(v ?? "").trim()))
}

export function contacts(resume: Resume) {
  return [resume.email, resume.phone, resume.location].map((v) => v.trim()).filter(Boolean).concat(lines(resume.links))
}

export function isEmpty(resume: Resume) {
  const text = [resume.name, resume.headline, resume.summary, resume.skills, resume.email].join("").trim()
  return !text && !(["experience", "education", "projects"] as EntryKind[]).some((k) => filled(resume, k).length)
}

export function resumeText(resume: Resume) {
  const words = HEADINGS[resume.lang]
  const parts = [resume.name, resume.headline, contacts(resume).join(" | ")]
  if (resume.summary.trim()) parts.push("", words.summary.toUpperCase(), resume.summary.trim())
  for (const kind of ["experience", "projects", "education"] as EntryKind[]) {
    const entries = filled(resume, kind)
    if (entries.length) parts.push("", words[kind].toUpperCase())
    for (const e of entries) {
      parts.push([e.role ?? e.degree, e.org ?? e.school, e.place, period(e, resume.lang)].filter((v) => v?.trim()).join(" — "))
      parts.push(...lines(e.details).map((l) => `- ${l}`))
    }
  }
  if (items(resume.skills).length) parts.push("", words.skills.toUpperCase(), items(resume.skills).join(", "))
  for (const key of ["certifications", "languages"] as const)
    if (lines(resume[key]).length) parts.push("", words[key].toUpperCase(), ...lines(resume[key]).map((l) => `- ${l}`))
  return parts.join("\n").trim()
}
