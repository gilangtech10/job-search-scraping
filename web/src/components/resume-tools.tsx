import {
  ArrowDownIcon, ArrowUpIcon, CircleAlertIcon, CircleCheckIcon, EyeIcon, EyeOffIcon, FilePlusIcon, FileUserIcon,
  LayoutListIcon,
} from "lucide-react"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Popover, PopoverContent, PopoverDescription, PopoverHeader, PopoverTitle, PopoverTrigger } from "@/components/ui/popover"
import { Progress } from "@/components/ui/progress"
import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"
import { ACCENTS, DEFAULT_LABEL, HEADINGS, TEMPLATES, blankResume, type AccentKey, type TemplateKey } from "@/lib/resume"
import { checkResume } from "@/lib/resume-check"
import { SAMPLES } from "@/lib/resume-samples"
import type { Resume, ResumeSection } from "@/lib/types"

export type SetResume = (patch: Partial<Resume>) => void

/** Layar awal saat belum ada CV: mulai kosong atau dari contoh bidang yang mirip. */
export function StartScreen({ onCreate }: { onCreate: (label: string, resume: Resume) => void }) {
  const choices = [{ key: "blank", label: "Lembar kosong", hint: "Isi sendiri dari awal", resume: blankResume() }, ...SAMPLES]
  return (
    <div className="flex flex-col gap-4 p-4 md:p-6">
      <div className="flex flex-col gap-1">
        <h2 className="text-2xl font-semibold tracking-tight">Buat CV</h2>
        <p className="text-sm text-muted-foreground">
          Mulai dari lembar kosong, atau pilih contoh yang paling dekat dengan bidang Anda lalu ganti isinya.
        </p>
      </div>
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {choices.map((item) => (
          <button
            key={item.key}
            type="button"
            onClick={() => onCreate(item.key === "blank" ? DEFAULT_LABEL : `Contoh ${item.label}`, item.resume)}
            className="flex items-center gap-3 rounded-xl border bg-card p-4 text-left transition-colors outline-none hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50"
          >
            <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-muted">
              {item.key === "blank" ? <FilePlusIcon className="size-4" /> : <FileUserIcon className="size-4" />}
            </span>
            <span className="flex min-w-0 flex-col">
              <span className="font-medium">{item.label}</span>
              <span className="text-sm text-muted-foreground">{item.hint}</span>
            </span>
          </button>
        ))}
      </div>
    </div>
  )
}

export function Checklist({ resume, pages }: { resume: Resume; pages: number }) {
  const checks = checkResume(resume, pages)
  const open = checks.filter((c) => !c.ok)
  const passed = checks.filter((c) => c.ok)
  return (
    <Card>
      <CardHeader>
        <CardTitle>Periksa CV</CardTitle>
        <CardDescription>
          {open.length
            ? "Saran agar CV lebih mudah dibaca perekrut dan sistem ATS."
            : "Semua saran sudah terpenuhi. Baca ulang sekali lagi sebelum dikirim."}
        </CardDescription>
        <CardAction>
          <Badge variant={open.length ? "secondary" : "default"} className="tabular-nums">{passed.length} dari {checks.length}</Badge>
        </CardAction>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <Progress value={(passed.length / checks.length) * 100} aria-label="Saran yang sudah terpenuhi" />
        {open.length ? (
          <ul className="flex flex-col gap-2 text-sm">
            {open.map((check) => (
              <li key={check.id} className="flex gap-2">
                <CircleAlertIcon className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
                <span>
                  <span className="font-medium">{check.title}.</span>{" "}
                  <span className="text-muted-foreground">{check.hint}</span>
                </span>
              </li>
            ))}
          </ul>
        ) : null}
        {open.length && passed.length ? (
          <ul className="flex flex-wrap gap-x-3 gap-y-1 text-xs text-muted-foreground" aria-label="Sudah terpenuhi">
            {passed.map((check) => (
              <li key={check.id} className="inline-flex items-center gap-1">
                <CircleCheckIcon className="size-3.5" />
                {check.title}
              </li>
            ))}
          </ul>
        ) : null}
      </CardContent>
    </Card>
  )
}

function SectionOrder({ resume, set }: { resume: Resume; set: SetResume }) {
  const move = (index: number, step: number) => {
    const order = [...resume.order]
    const [key] = order.splice(index, 1)
    order.splice(index + step, 0, key)
    set({ order })
  }
  const toggle = (key: ResumeSection) =>
    set({ hidden: resume.hidden.includes(key) ? resume.hidden.filter((k) => k !== key) : [...resume.hidden, key] })
  return (
    <Popover>
      <PopoverTrigger render={<Button variant="outline" size="sm" />}>
        <LayoutListIcon data-icon="inline-start" />
        Atur bagian
      </PopoverTrigger>
      <PopoverContent align="end" className="w-80">
        <PopoverHeader>
          <PopoverTitle>Urutan bagian</PopoverTitle>
          <PopoverDescription>Letakkan bagian terkuat di atas. Bagian kosong tidak dicetak.</PopoverDescription>
        </PopoverHeader>
        <ol className="flex flex-col">
          {resume.order.map((key, index) => {
            const hidden = resume.hidden.includes(key)
            const name = (key === "custom" && resume.customTitle.trim()) || HEADINGS.id[key]
            return (
              <li key={key} className="flex items-center gap-0.5">
                <span className={`min-w-0 flex-1 truncate ${hidden ? "text-muted-foreground line-through" : ""}`}>{name}</span>
                <Button variant="ghost" size="icon-sm" disabled={index === 0} onClick={() => move(index, -1)} aria-label={`Naikkan ${name}`}>
                  <ArrowUpIcon />
                </Button>
                <Button variant="ghost" size="icon-sm" disabled={index === resume.order.length - 1} onClick={() => move(index, 1)} aria-label={`Turunkan ${name}`}>
                  <ArrowDownIcon />
                </Button>
                <Button variant="ghost" size="icon-sm" onClick={() => toggle(key)} aria-label={`${hidden ? "Tampilkan" : "Sembunyikan"} ${name}`}>
                  {hidden ? <EyeOffIcon /> : <EyeIcon />}
                </Button>
              </li>
            )
          })}
        </ol>
      </PopoverContent>
    </Popover>
  )
}

const LANGUAGES = [{ label: "Judul: Indonesia", value: "id" }, { label: "Judul: English", value: "en" }]

/** Templat, warna, bahasa judul, dan urutan bagian. */
export function DesignToolbar({ resume, set }: { resume: Resume; set: SetResume }) {
  const template = TEMPLATES[resume.template]
  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <ToggleGroup
          aria-label="Templat" variant="outline" size="sm" value={[resume.template]}
          onValueChange={(v) => v[0] && set({ template: v[0] as TemplateKey })}
        >
          {(Object.keys(TEMPLATES) as TemplateKey[]).map((key) => (
            <ToggleGroupItem key={key} value={key}>{TEMPLATES[key].label}</ToggleGroupItem>
          ))}
        </ToggleGroup>
        <div className="flex flex-wrap items-center gap-2">
          <Select items={LANGUAGES} value={resume.lang} onValueChange={(v) => set({ lang: (v ?? "id") as Resume["lang"] })}>
            <SelectTrigger size="sm" className="w-40" aria-label="Bahasa judul bagian"><SelectValue /></SelectTrigger>
            <SelectContent>
              <SelectGroup>
                {LANGUAGES.map((l) => <SelectItem key={l.value} value={l.value}>{l.label}</SelectItem>)}
              </SelectGroup>
            </SelectContent>
          </Select>
          <SectionOrder resume={resume} set={set} />
        </div>
      </div>
      <div className="flex min-h-7 flex-wrap items-center justify-between gap-2">
        <p className="text-sm text-muted-foreground">{template.hint}</p>
        {template.colored ? (
          <ToggleGroup
            aria-label="Warna" size="sm" spacing={1} value={[resume.accent || template.accent]}
            onValueChange={(v) => v[0] && set({ accent: v[0] as AccentKey })}
          >
            {(Object.keys(ACCENTS) as AccentKey[]).map((key) => (
              <ToggleGroupItem
                key={key} value={key} aria-label={ACCENTS[key].label} title={ACCENTS[key].label}
                className="px-1.5 aria-pressed:ring-2 aria-pressed:ring-ring"
              >
                <span className="size-4 rounded-full ring-1 ring-foreground/15" style={{ background: ACCENTS[key].color }} />
              </ToggleGroupItem>
            ))}
          </ToggleGroup>
        ) : null}
      </div>
    </div>
  )
}
