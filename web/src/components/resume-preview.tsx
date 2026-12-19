import * as React from "react"
import { createPortal } from "react-dom"

import {
  HEADINGS, accentColor, contacts, design, entryParts, lines, period, sections, type SectionBlock, type Template,
} from "@/lib/resume"
import type { Resume, ResumeEntry } from "@/lib/types"

/** Pratinjau A4 yang meniru templat PDF di resume.py. Kertas selalu putih seperti hasil cetak. */

const MM = 96 / 25.4
const A4 = { width: 210 * MM, height: 297 * MM }
const INK = "#111827"
const SOFT = "#4b5563"
const RULE = "#d1d5db"
const FONTS: Record<string, string> = {
  sans: "'Segoe UI', 'Geist Variable', Arial, sans-serif",
  serif: "'Palatino Linotype', Palatino, 'Book Antiqua', 'Times New Roman', serif",
}
const tint = (accent: string) => `color-mix(in srgb, ${accent} 8%, white)`

function Points({ parts }: { parts: string[] }) {
  if (!parts.length) return null
  if (parts.length === 1) return <p>{parts[0]}</p>
  return (
    <ul style={{ paddingLeft: "12pt", listStyle: "disc" }}>
      {parts.map((p, i) => <li key={i} style={{ breakInside: "avoid" }}>{p}</li>)}
    </ul>
  )
}

function Heading({ text, template, accent, first }: { text: string; template: Template; accent: string; first?: boolean }) {
  const styles: Record<string, React.CSSProperties> = {
    bar: { borderLeft: `3pt solid ${accent}`, background: tint(accent), padding: "1.5pt 8pt 3pt" },
    plain: { marginBottom: "4pt" },
    line: { borderBottom: `0.8pt solid ${RULE}`, paddingBottom: "2pt" },
  }
  return (
    <h3
      style={{
        marginTop: first ? 0 : `${template.gap}pt`, marginBottom: "5pt", breakAfter: "avoid",
        fontSize: `${template.headingSize}pt`, fontWeight: 700, color: accent,
        textAlign: template.heading === "center" ? "center" : "left",
        ...(styles[template.heading] ?? { borderBottom: `0.8pt solid ${accent}`, paddingBottom: "2pt" }),
      }}
    >
      {template.upper ? text.toUpperCase() : text}
    </h3>
  )
}

function Photo({ src, height }: { src: string; height: number }) {
  return (
    <img
      src={src} alt="Foto"
      style={{ width: `${height * 0.75}mm`, height: `${height}mm`, maxWidth: "none", objectFit: "cover", flexShrink: 0 }}
    />
  )
}

function Header({ resume, template, accent }: { resume: Resume; template: Template; accent: string }) {
  const band = template.header === "band"
  const soft = band ? "#ffffff" : SOFT
  return (
    <div
      style={{
        display: "flex", alignItems: "center", justifyContent: "space-between", gap: "10pt", breakInside: "avoid",
        ...(band ? { background: accent, padding: "12pt" } : {}),
      }}
    >
      <div style={{ flex: 1, minWidth: 0, textAlign: template.align === "center" ? "center" : "left" }}>
        <p style={{ fontSize: `${template.nameSize}pt`, fontWeight: template.nameBold ? 700 : 400, color: band ? "#ffffff" : accent, lineHeight: 1.2 }}>
          {resume.name.trim() || (resume.lang === "id" ? "Nama Lengkap" : "Full Name")}
        </p>
        {resume.headline.trim() ? (
          <p style={{ fontSize: `${template.size + 1.5}pt`, color: soft, marginTop: "1pt" }}>{resume.headline}</p>
        ) : null}
        {contacts(resume).length && !template.sidebar ? (
          <p style={{ fontSize: `${template.size - 0.5}pt`, color: soft, marginTop: "4pt" }}>
            {contacts(resume).join("\u00a0\u00a0|\u00a0 ")}
          </p>
        ) : null}
      </div>
      {resume.photo && !template.sidebar ? <Photo src={resume.photo} height={template.photo} /> : null}
    </div>
  )
}

function Entry({ entry, first, template, lang }: { entry: ResumeEntry; first: boolean; template: ReturnType<typeof design>; lang: Resume["lang"] }) {
  const { title, sub } = entryParts(entry)
  const timeline = template.entry === "timeline"
  const when = (
    <div style={{ color: SOFT, whiteSpace: "nowrap", ...(timeline ? { flex: "0 0 22%" } : {}) }}>{period(entry, lang)}</div>
  )
  return (
    <div style={{ marginTop: first ? 0 : `${template.size * 0.7 * template.gapScale}pt` }}>
      <div style={{ display: "flex", justifyContent: "space-between", gap: timeline ? 0 : "12pt", paddingBottom: "1pt", breakInside: "avoid", breakAfter: "avoid" }}>
        {timeline ? when : null}
        <div style={{ minWidth: 0, flex: 1 }}>
          <b>{title}</b>
          {template.entry === "inline"
            ? sub.map((s) => ` · ${s}`).join("")
            : sub.length ? <div style={{ color: SOFT }}>{sub.join("\u00a0 · \u00a0")}</div> : null}
        </div>
        {timeline ? null : when}
      </div>
      <div style={{ marginLeft: timeline ? "22%" : 0 }}><Points parts={lines(entry.details)} /></div>
    </div>
  )
}

function Section({ section, resume, template, accent, first }: {
  section: SectionBlock; resume: Resume; template: ReturnType<typeof design>; accent: string; first?: boolean
}) {
  return (
    <section>
      <Heading text={section.title} template={template} accent={accent} first={first} />
      {section.kind === "text" ? <p style={{ whiteSpace: "pre-line" }}>{section.text}</p> : null}
      {section.kind === "lines" ? <Points parts={section.lines} /> : null}
      {section.kind === "skills"
        ? section.groups.map((group, i) => (
            <p key={i}>{group.label ? <b>{group.label}: </b> : null}{group.skills.join(", ")}</p>
          ))
        : null}
      {section.kind === "entries"
        ? section.entries.map((entry, i) => <Entry key={i} entry={entry} first={!i} template={template} lang={resume.lang} />)
        : null}
    </section>
  )
}

function ResumeBody({ resume }: { resume: Resume }) {
  const template = design(resume)
  const accent = accentColor(resume)
  const blocks = sections(resume)
  const render = (section: SectionBlock, first?: boolean) =>
    <Section key={section.key} section={section} resume={resume} template={template} accent={accent} first={first} />
  const base: React.CSSProperties = {
    color: INK, fontSize: `${template.size}pt`, lineHeight: template.leading, fontFamily: FONTS[template.font], overflowWrap: "anywhere",
  }
  if (!template.sidebar) {
    return (
      <div style={base}>
        <Header resume={resume} template={template} accent={accent} />
        {blocks.map((section) => render(section))}
      </div>
    )
  }
  const inSidebar = (section: SectionBlock) => template.sidebar!.includes(section.key)
  const hasContact = contacts(resume).length > 0
  return (
    <div style={{ ...base, display: "flex", gap: `${template.sidebarGap}mm` }}>
      <div style={{ flex: `0 0 ${template.sidebarWidth}mm`, minWidth: 0, background: tint(accent) }}>
        {resume.photo ? <Photo src={resume.photo} height={template.photo} /> : null}
        {hasContact ? (
          <section>
            <Heading text={HEADINGS[resume.lang].contact} template={template} accent={accent} first={!resume.photo} />
            {contacts(resume).map((value, i) => <p key={i}>{value}</p>)}
          </section>
        ) : null}
        {blocks.filter(inSidebar).map((section, i) => render(section, !i && !hasContact && !resume.photo))}
      </div>
      <div style={{ flex: 1, minWidth: 0 }}>
        <Header resume={resume} template={template} accent={accent} />
        {blocks.filter((section) => !inSidebar(section)).map((section) => render(section))}
      </div>
    </div>
  )
}

/** Gaya lembar A4; latar kolom samping memanjang sampai tepi kertas seperti di PDF. */
function paperStyle(resume: Resume): React.CSSProperties {
  const { marginX, marginY, sidebar, sidebarWidth = 0 } = design(resume)
  const edge = `${marginX + sidebarWidth + 4}mm`
  return {
    width: A4.width, padding: `${marginY}mm ${marginX}mm`, transformOrigin: "top left",
    background: sidebar ? `linear-gradient(to right, ${tint(accentColor(resume))} ${edge}, #ffffff ${edge})` : "#ffffff",
  }
}

/** Halaman pertama dalam ukuran kecil untuk galeri templat. */
export function ResumeThumbnail({ resume, width }: { resume: Resume; width: number }) {
  const scale = width / A4.width
  return (
    <div aria-hidden inert className="relative overflow-hidden rounded-sm bg-white ring-1 ring-black/10" style={{ width, height: A4.height * scale }}>
      <div className="absolute top-0 left-0 text-left" style={{ ...paperStyle(resume), minHeight: A4.height, transform: `scale(${scale})` }}>
        <ResumeBody resume={resume} />
      </div>
    </div>
  )
}

export function ResumePreview({ resume, pages, onPages }: { resume: Resume; pages: number; onPages: (pages: number) => void }) {
  const outer = React.useRef<HTMLDivElement>(null)
  const content = React.useRef<HTMLDivElement>(null)
  const [scale, setScale] = React.useState(0.7)
  const { marginX, marginY } = design(resume)
  const pageHeight = A4.height - 2 * marginY * MM
  const paperHeight = pages * pageHeight + 2 * marginY * MM

  React.useLayoutEffect(() => {
    if (!outer.current || !content.current) return
    const observer = new ResizeObserver(() => {
      if (outer.current) setScale(Math.min(1, outer.current.clientWidth / A4.width))
      if (content.current) onPages(Math.max(1, Math.ceil((content.current.offsetHeight - 2) / pageHeight)))
    })
    observer.observe(outer.current)
    observer.observe(content.current)
    return () => observer.disconnect()
  }, [onPages, pageHeight])

  return (
    <div ref={outer} className="w-full">
      <div style={{ height: paperHeight * scale }} className="relative">
        <div
          data-cv-paper
          style={{ ...paperStyle(resume), height: paperHeight, transform: `scale(${scale})` }}
          className="absolute top-0 left-0 rounded-sm shadow-lg ring-1 ring-black/5"
        >
          <div ref={content}><ResumeBody resume={resume} /></div>
          {Array.from({ length: pages - 1 }).map((_, i) => (
            <div
              key={i}
              aria-hidden
              style={{ position: "absolute", left: 0, right: 0, top: marginY * MM + (i + 1) * pageHeight, borderTop: "1px dashed #93c5fd" }}
            >
              <span style={{ position: "absolute", right: 8, top: 2, fontSize: 11, color: "#2563eb" }}>± Halaman {i + 2}</span>
            </div>
          ))}
        </div>
      </div>
      {createPortal(
        <div data-cv-print>
          <style>{`@page { size: A4; margin: ${marginY}mm ${marginX}mm; }`}</style>
          <ResumeBody resume={resume} />
        </div>,
        document.body
      )}
    </div>
  )
}
