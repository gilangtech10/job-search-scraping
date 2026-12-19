import * as React from "react"
import { createPortal } from "react-dom"

import { TEMPLATES, accentColor, contacts, entryParts, lines, period, sections, type Template } from "@/lib/resume"
import type { Resume } from "@/lib/types"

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

function Points({ parts }: { parts: string[] }) {
  if (!parts.length) return null
  if (parts.length === 1) return <p>{parts[0]}</p>
  return (
    <ul style={{ paddingLeft: "12pt", listStyle: "disc" }}>
      {parts.map((p, i) => <li key={i} style={{ breakInside: "avoid" }}>{p}</li>)}
    </ul>
  )
}

function Heading({ text, template, accent }: { text: string; template: Template; accent: string }) {
  const bar = template.heading === "bar"
  return (
    <h3
      style={{
        marginTop: `${template.gap}pt`, marginBottom: "5pt", breakAfter: "avoid",
        fontSize: `${template.headingSize}pt`, fontWeight: 700, color: accent,
        textAlign: template.heading === "center" ? "center" : "left",
        ...(bar
          ? { borderLeft: `3pt solid ${accent}`, background: `color-mix(in srgb, ${accent} 8%, white)`, padding: "1.5pt 8pt 3pt" }
          : { borderBottom: `0.8pt solid ${template.heading === "line" ? RULE : accent}`, paddingBottom: "2pt" }),
      }}
    >
      {template.upper ? text.toUpperCase() : text}
    </h3>
  )
}

function ResumeBody({ resume }: { resume: Resume }) {
  const template = TEMPLATES[resume.template]
  const accent = accentColor(resume)
  const align = template.align === "center" ? "center" : "left"
  return (
    <div style={{ color: INK, fontSize: `${template.size}pt`, lineHeight: template.leading, fontFamily: FONTS[template.font], overflowWrap: "break-word" }}>
      <p style={{ fontSize: `${template.nameSize}pt`, fontWeight: 700, color: accent, lineHeight: 1.2, textAlign: align }}>
        {resume.name.trim() || (resume.lang === "id" ? "Nama Lengkap" : "Full Name")}
      </p>
      {resume.headline.trim() ? (
        <p style={{ fontSize: `${template.size + 1.5}pt`, color: SOFT, marginTop: "1pt", textAlign: align }}>{resume.headline}</p>
      ) : null}
      {contacts(resume).length ? (
        <p style={{ fontSize: `${template.size - 0.5}pt`, color: SOFT, marginTop: "4pt", textAlign: align }}>
          {contacts(resume).join("\u00a0\u00a0|\u00a0 ")}
        </p>
      ) : null}
      {sections(resume).map((section) => (
        <section key={section.key}>
          <Heading text={section.title} template={template} accent={accent} />
          {section.kind === "text" ? <p style={{ whiteSpace: "pre-line" }}>{section.text}</p> : null}
          {section.kind === "lines" ? <Points parts={section.lines} /> : null}
          {section.kind === "skills"
            ? section.groups.map((group, i) => (
                <p key={i}>{group.label ? <b>{group.label}: </b> : null}{group.skills.join(", ")}</p>
              ))
            : null}
          {section.kind === "entries"
            ? section.entries.map((entry, i) => {
                const { title, sub } = entryParts(entry)
                return (
                  <div key={i} style={{ marginTop: i ? `${template.size * 0.7}pt` : 0 }}>
                    <div style={{ display: "flex", justifyContent: "space-between", gap: "12pt", paddingBottom: "1pt", breakInside: "avoid", breakAfter: "avoid" }}>
                      <div style={{ minWidth: 0 }}>
                        <b>{title}</b>
                        {template.inline
                          ? sub.map((s) => ` · ${s}`).join("")
                          : sub.length ? <div style={{ color: SOFT }}>{sub.join("\u00a0 · \u00a0")}</div> : null}
                      </div>
                      <div style={{ color: SOFT, whiteSpace: "nowrap" }}>{period(entry, resume.lang)}</div>
                    </div>
                    <Points parts={lines(entry.details)} />
                  </div>
                )
              })
            : null}
        </section>
      ))}
    </div>
  )
}

export function ResumePreview({ resume, pages, onPages }: { resume: Resume; pages: number; onPages: (pages: number) => void }) {
  const outer = React.useRef<HTMLDivElement>(null)
  const content = React.useRef<HTMLDivElement>(null)
  const [scale, setScale] = React.useState(0.7)
  const { marginX, marginY } = TEMPLATES[resume.template]
  const pageHeight = A4.height - 2 * marginY * MM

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
      <div style={{ height: (pages * pageHeight + 2 * marginY * MM) * scale }} className="relative">
        <div
          data-cv-paper
          style={{
            width: A4.width, height: pages * pageHeight + 2 * marginY * MM, padding: `${marginY}mm ${marginX}mm`,
            transform: `scale(${scale})`, transformOrigin: "top left", background: "#ffffff",
          }}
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
