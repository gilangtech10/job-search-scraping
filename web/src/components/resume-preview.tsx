import * as React from "react"

import { HEADINGS, contacts, filled, items, lines, period, type EntryKind } from "@/lib/resume"
import type { Resume } from "@/lib/types"

/** Pratinjau A4 yang meniru templat PDF di resume.py. Kertas selalu putih seperti hasil cetak. */

const A4 = { width: 794, height: 1123 }
const INK = "#111827"
const SOFT = "#4b5563"
const RULE = "#d1d5db"
const ACCENT = "#1d4ed8"

function Bullets({ text }: { text: string }) {
  const parts = lines(text)
  if (parts.length === 1) return <p style={{ marginTop: 3 }}>{parts[0]}</p>
  if (!parts.length) return null
  return (
    <ul style={{ marginTop: 3, paddingLeft: 18, listStyle: "disc" }}>
      {parts.map((p, i) => <li key={i} style={{ marginTop: 1 }}>{p}</li>)}
    </ul>
  )
}

function Heading({ text, modern, accent }: { text: string; modern: boolean; accent: string }) {
  return (
    <div style={{ marginTop: 18, paddingBottom: 3, borderBottom: `1px solid ${modern ? accent : RULE}` }}>
      <span style={{ fontSize: modern ? 15 : 14, fontWeight: 700, color: accent, letterSpacing: 0.6 }}>
        {modern ? text : text.toUpperCase()}
      </span>
    </div>
  )
}

export function ResumePreview({ resume }: { resume: Resume }) {
  const outer = React.useRef<HTMLDivElement>(null)
  const paper = React.useRef<HTMLDivElement>(null)
  const [scale, setScale] = React.useState(0.7)
  const [height, setHeight] = React.useState(A4.height)

  React.useLayoutEffect(() => {
    const element = outer.current
    if (!element) return
    const observer = new ResizeObserver(() => setScale(Math.min(1, element.clientWidth / A4.width)))
    observer.observe(element)
    return () => observer.disconnect()
  }, [])
  React.useLayoutEffect(() => {
    if (paper.current) setHeight(Math.max(A4.height, paper.current.scrollHeight))
  }, [resume])

  const modern = resume.template === "modern"
  const accent = modern ? ACCENT : INK
  const words = HEADINGS[resume.lang]
  const pages = Math.ceil(height / A4.height)

  return (
    <div ref={outer} className="w-full">
      <div style={{ height: height * scale }} className="relative">
        <div
          ref={paper}
          data-cv-paper
          style={{
            width: A4.width, minHeight: A4.height, transform: `scale(${scale})`, transformOrigin: "top left",
            background: "#ffffff", color: INK, padding: "53px 60px", fontSize: 13, lineHeight: 1.38,
            fontFamily: "'Segoe UI', 'Geist Variable', Arial, sans-serif",
          }}
          className="absolute top-0 left-0 rounded-sm shadow-lg ring-1 ring-black/5"
        >
          <p style={{ fontSize: 28, fontWeight: 700, color: accent, lineHeight: 1.15 }}>
            {resume.name.trim() || (resume.lang === "id" ? "Nama Lengkap" : "Full Name")}
          </p>
          {resume.headline.trim() ? <p style={{ fontSize: 15, color: SOFT, marginTop: 2 }}>{resume.headline}</p> : null}
          {contacts(resume).length ? (
            <p style={{ fontSize: 12.5, color: SOFT, marginTop: 6 }}>{contacts(resume).join("  |  ")}</p>
          ) : null}
          {resume.summary.trim() ? (
            <>
              <Heading text={words["summary"]} modern={modern} accent={accent} />
              <p style={{ marginTop: 5, whiteSpace: "pre-line" }}>{resume.summary.trim()}</p>
            </>
          ) : null}
          {(["experience", "projects", "education"] as EntryKind[]).map((kind) => {
            const entries = filled(resume, kind)
            if (!entries.length) return null
            return (
              <React.Fragment key={kind}>
                <Heading text={words[kind]} modern={modern} accent={accent} />
                {entries.map((entry, i) => {
                  const sub = [entry.org ?? entry.school, entry.place].filter((v) => v?.trim()).join("  ·  ")
                  return (
                    <div key={i} style={{ marginTop: 8 }}>
                      <div style={{ display: "flex", justifyContent: "space-between", gap: 16 }}>
                        <div>
                          <div style={{ fontWeight: 700 }}>{entry.role ?? entry.degree}</div>
                          {sub ? <div style={{ color: SOFT }}>{sub}</div> : null}
                        </div>
                        <div style={{ color: SOFT, whiteSpace: "nowrap" }}>{period(entry, resume.lang)}</div>
                      </div>
                      <Bullets text={entry.details} />
                    </div>
                  )
                })}
              </React.Fragment>
            )
          })}
          {items(resume.skills).length ? (
            <>
              <Heading text={words["skills"]} modern={modern} accent={accent} />
              <p style={{ marginTop: 5 }}>{items(resume.skills).join(" · ")}</p>
            </>
          ) : null}
          {(["certifications", "languages"] as const).map((key) =>
            lines(resume[key]).length ? (
              <React.Fragment key={key}>
                <Heading text={words[key]} modern={modern} accent={accent} />
                <Bullets text={resume[key]} />
              </React.Fragment>
            ) : null
          )}
          {Array.from({ length: pages - 1 }).map((_, i) => (
            <div
              key={i}
              aria-hidden
              data-page-break
              style={{ position: "absolute", left: 0, right: 0, top: (i + 1) * A4.height, borderTop: "1px dashed #93c5fd" }}
            >
              <span style={{ position: "absolute", right: 8, top: 2, fontSize: 11, color: "#3b82f6" }}>Halaman {i + 2}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}

export function pageCount(element: HTMLElement | null) {
  return element ? Math.ceil(element.scrollHeight / A4.height) : 1
}
