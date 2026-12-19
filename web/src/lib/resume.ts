import spec from "@/lib/resume-spec.json"
import type { Resume, ResumeEntry, ResumeSection } from "@/lib/types"

/** Model CV yang sama dengan resume.py. Nama bagian, warna, dan templat berasal dari resume-spec.json. */

export const HEADINGS = spec.headings
export const SECTIONS = spec.sections as ResumeSection[]
export const DEFAULT_LABEL = "CV saya"

export type TemplateKey = Resume["template"]
export type AccentKey = Exclude<Resume["accent"], "">
export type Template = {
  label: string; hint: string; accent: string; font: string; align: string; colored: boolean; heading: string
  upper: boolean; entry: string; header: string; nameBold: boolean; photo: number; marginX: number; marginY: number; nameSize: number; headingSize: number
  size: number; leading: number; gap: number
  /** Bagian di kolom samping beserta ukurannya (mm); hanya untuk templat dua kolom. */
  sidebar?: string[]; sidebarWidth?: number; sidebarGap?: number
}
export const TEMPLATES: Record<TemplateKey, Template> = spec.templates
export const ACCENTS: Record<AccentKey, { label: string; color: string }> = spec.accents

/** Bawaan templat untuk semua pengaturan tata letak. */
export const DEFAULT_LAYOUT = { textSize: "", spacing: "", margin: "", font: "" } satisfies Partial<Resume>

const half = (value: number) => Math.floor(value * 2 + 0.5) / 2

/** Templat setelah pengaturan tata letak pengguna diterapkan. Hitungannya harus sama dengan _design di resume.py. */
export function design(resume: Resume): Template & { gapScale: number } {
  const base = TEMPLATES[resume.template]
  const text = resume.textSize ? spec.layout.textSize[resume.textSize] : 1
  const margin = resume.margin ? spec.layout.margin[resume.margin] : 1
  const spacing = resume.spacing ? spec.layout.spacing[resume.spacing] : { leading: 1, gap: 1 }
  return {
    ...base,
    font: resume.font || base.font,
    size: half(base.size * text), headingSize: half(base.headingSize * text), nameSize: half(base.nameSize * text),
    marginX: half(base.marginX * margin), marginY: half(base.marginY * margin),
    leading: base.leading * spacing.leading, gap: base.gap * spacing.gap, gapScale: spacing.gap,
  }
}

export type EntryKind = "experience" | "education" | "projects"
export type SkillGroup = { label: string; skills: string[] }
export type SectionBlock = { key: ResumeSection; title: string } & (
  | { kind: "text"; text: string }
  | { kind: "skills"; groups: SkillGroup[] }
  | { kind: "entries"; entries: ResumeEntry[] }
  | { kind: "lines"; lines: string[] }
)

export function blankResume(): Resume {
  return {
    lang: "id", template: "ats", accent: "", ...DEFAULT_LAYOUT, photo: "", order: [...SECTIONS], hidden: [],
    name: "", headline: "", email: "", phone: "", location: "", links: "",
    summary: "", skills: "", certifications: "", publications: "", awards: "", languages: "", customTitle: "", custom: "",
    experience: [blankEntry("experience")], education: [blankEntry("education")], projects: [],
  }
}

export function blankEntry(kind: EntryKind): ResumeEntry {
  return kind === "education"
    ? { degree: "", school: "", place: "", start: "", end: "", details: "" }
    : { role: "", org: "", place: "", start: "", end: "", details: "" }
}

/** Lengkapi data dari versi lama yang belum punya semua kolom. */
export function normalizeResume(value: Partial<Resume>): Resume {
  return {
    ...blankResume(),
    ...Object.fromEntries(Object.entries(value).filter(([, v]) => v !== null && v !== undefined)),
    order: [...new Set([...(value.order ?? []), ...SECTIONS])],
    experience: value.experience ?? [],
    education: value.education ?? [],
    projects: value.projects ?? [],
  }
}

export function accentColor(resume: Resume) {
  const template = TEMPLATES[resume.template]
  return ACCENTS[template.colored && resume.accent ? resume.accent : (template.accent as AccentKey)].color
}

export const lines = (text: string) =>
  text.split("\n").map((l) => l.replace(/^\s*[-•*·]\s*/, "").trim()).filter(Boolean)

/** Baris "Alat: Excel, SAP" menjadi kelompok berlabel; sisanya digabung tanpa label. */
export function skillGroups(text: string): SkillGroup[] {
  const plain: SkillGroup = { label: "", skills: [] }
  const groups: SkillGroup[] = []
  for (const line of lines(text)) {
    const match = /^([^:,;]{1,40}):\s+(.+)$/.exec(line)
    const target = match ? { label: match[1].trim(), skills: [] as string[] } : plain
    if (match) groups.push(target)
    target.skills.push(...(match ? match[2] : line).split(/[,;]/).map((p) => p.trim()).filter(Boolean))
  }
  return [plain, ...groups].filter((g) => g.skills.length)
}

export function period(entry: ResumeEntry, lang: Resume["lang"]) {
  const start = entry.start.trim()
  let end = entry.end.trim()
  if (start && !end) end = HEADINGS[lang].present
  return start === end ? start : [start, end].filter(Boolean).join(" – ")
}

/** Judul dan keterangan satu entri pengalaman, pendidikan, atau proyek. */
export function entryParts(entry: ResumeEntry) {
  const title = (entry.role || entry.degree || "").trim()
  const sub = [entry.org || entry.school || "", entry.place].map((v) => v.trim()).filter(Boolean)
  return title ? { title, sub } : { title: sub[0] ?? "", sub: sub.slice(1) }
}

export function filled(resume: Resume, kind: EntryKind) {
  return resume[kind].filter((e) => Object.values(e).some((v) => String(v ?? "").trim()))
}

export function contacts(resume: Resume) {
  return [resume.email, resume.phone, resume.location].map((v) => v.trim()).filter(Boolean).concat(lines(resume.links))
}

function block(resume: Resume, key: ResumeSection): SectionBlock | null {
  const title = (key === "custom" && resume.customTitle.trim()) || HEADINGS[resume.lang][key]
  if (key === "summary") {
    const text = resume.summary.trim()
    return text ? { key, title, kind: "text", text } : null
  }
  if (key === "skills") {
    const groups = skillGroups(resume.skills)
    return groups.length ? { key, title, kind: "skills", groups } : null
  }
  if (key === "experience" || key === "projects" || key === "education") {
    const entries = filled(resume, key)
    return entries.length ? { key, title, kind: "entries", entries } : null
  }
  const parts = lines(resume[key])
  return parts.length ? { key, title, kind: "lines", lines: parts } : null
}

/** Bagian yang terisi dan tidak disembunyikan, sesuai urutan pilihan pengguna. */
export function sections(resume: Resume): SectionBlock[] {
  return resume.order.filter((key) => !resume.hidden.includes(key)).map((key) => block(resume, key)).filter((b) => b !== null)
}

export function isEmpty(resume: Resume) {
  return ![resume.name, resume.headline, ...contacts(resume)].join("").trim() && !SECTIONS.some((key) => block(resume, key))
}

export function resumeText(resume: Resume) {
  const parts = [resume.name, resume.headline, contacts(resume).join(" | ")]
  for (const section of sections(resume)) {
    parts.push("", section.title.toUpperCase())
    if (section.kind === "text") parts.push(section.text)
    else if (section.kind === "skills")
      parts.push(...section.groups.map((g) => (g.label ? `${g.label}: ` : "") + g.skills.join(", ")))
    else if (section.kind === "lines") parts.push(...section.lines.map((l) => `- ${l}`))
    else
      for (const entry of section.entries) {
        const { title, sub } = entryParts(entry)
        parts.push([title, ...sub, period(entry, resume.lang)].filter(Boolean).join(" — "))
        parts.push(...lines(entry.details).map((l) => `- ${l}`))
      }
  }
  return parts.join("\n").trim()
}
