"""Penyusun CV: model data, tampilan HTML, teks polos, PDF, dan DOCX tanpa layanan eksternal."""
import re
from html import escape
from xml.sax.saxutils import escape as xml_escape
from zipfile import ZIP_DEFLATED, ZipFile

ENTRY_LISTS = {
    "experience": ("role", "org", "place", "start", "end", "details"),
    "education": ("degree", "school", "place", "start", "end", "details"),
    "projects": ("role", "org", "place", "start", "end", "details"),
}
TEXT_FIELDS = ("name", "headline", "email", "phone", "location", "links", "summary",
               "skills", "certifications", "languages")
TEMPLATES = {"ats": "ATS klasik", "modern": "Modern"}
ACCENT = "#1d4ed8"

HEADINGS = {
    "id": {"summary": "Ringkasan", "experience": "Pengalaman Kerja", "education": "Pendidikan",
           "projects": "Proyek & Organisasi", "skills": "Keahlian", "certifications": "Sertifikasi",
           "languages": "Bahasa", "present": "Sekarang"},
    "en": {"summary": "Summary", "experience": "Work Experience", "education": "Education",
           "projects": "Projects & Organizations", "skills": "Skills", "certifications": "Certifications",
           "languages": "Languages", "present": "Present"},
}


def blank():
    data = {key: "" for key in TEXT_FIELDS}
    data.update(lang="id", template="ats", experience=[], education=[], projects=[])
    return data


def blank_entry(kind):
    return {key: "" for key in ENTRY_LISTS[kind]}


def normalize(data):
    """Bentuk aman dari data tersimpan: kunci yang hilang diisi, tipe yang salah dibuang."""
    clean = blank()
    if not isinstance(data, dict):
        return clean
    for key in TEXT_FIELDS:
        clean[key] = str(data.get(key) or "")
    clean["lang"] = data.get("lang") if data.get("lang") in HEADINGS else "id"
    clean["template"] = data.get("template") if data.get("template") in TEMPLATES else "ats"
    for kind, keys in ENTRY_LISTS.items():
        items = data.get(kind) if isinstance(data.get(kind), list) else []
        clean[kind] = [{k: str(item.get(k) or "") for k in keys} for item in items if isinstance(item, dict)]
    return clean


def is_empty(data):
    return not any(str(data.get(k) or "").strip() for k in TEXT_FIELDS) and not any(
        any(v.strip() for v in entry.values()) for kind in ENTRY_LISTS for entry in data.get(kind, []))


def lines(text):
    """Pisahkan teks per baris dan buang tanda poin di awal."""
    return [re.sub(r"^\s*[-•*·]\s*", "", line).strip() for line in str(text).splitlines() if line.strip()]


def items(text):
    """Daftar dipisah koma, titik koma, atau baris baru."""
    return [part.strip() for part in re.split(r"[,;\n]", str(text)) if part.strip()]


def period(entry, lang):
    start, end = entry.get("start", "").strip(), entry.get("end", "").strip()
    if start and not end:
        end = HEADINGS[lang]["present"]
    return " – ".join(part for part in (start, end) if part)


def contact_parts(data):
    return [data[k].strip() for k in ("email", "phone", "location") if data[k].strip()] + lines(data["links"])


def filled(data, kind):
    return [e for e in data[kind] if any(v.strip() for v in e.values())]


def to_html(data, template=None):
    """HTML yang dipahami QTextDocument, dipakai untuk pratinjau dan PDF."""
    data = normalize(data)
    template = template or data["template"]
    words = HEADINGS[data["lang"]]
    modern = template == "modern"
    ink, soft, rule = "#111827", "#4b5563", "#d1d5db"
    accent = ACCENT if modern else ink
    out = [f'<div style="font-family:\'Segoe UI\', Arial; color:{ink}; font-size:10pt;">']
    name = escape(data["name"].strip() or ("Nama Lengkap" if data["lang"] == "id" else "Full Name"))
    out.append(f'<p style="font-size:21pt; font-weight:700; color:{accent}; margin:0;">{name}</p>')
    if data["headline"].strip():
        out.append(f'<p style="font-size:11.5pt; color:{soft}; margin:2px 0 0 0;">{escape(data["headline"])}</p>')
    contacts = contact_parts(data)
    if contacts:
        out.append(f'<p style="font-size:9.5pt; color:{soft}; margin:6px 0 0 0;">'
                   + "  |  ".join(escape(c) for c in contacts) + "</p>")

    def heading(key):
        title = words[key].upper() if not modern else words[key]
        out.append(f'<table width="100%" cellspacing="0" cellpadding="0" style="margin-top:14px;">'
                   f'<tr><td style="border-bottom:1px solid {accent if modern else rule}; padding-bottom:3px;">'
                   f'<span style="font-size:{"11.5" if modern else "10.5"}pt; font-weight:700; color:{accent}; '
                   f'letter-spacing:0.6px;">{escape(title)}</span></td></tr></table>')

    def bullets(text):
        parts = lines(text)
        if len(parts) == 1:
            out.append(f'<p style="margin:3px 0 0 0;">{escape(parts[0])}</p>')
        elif parts:
            out.append('<ul style="margin:2px 0 0 0; -qt-list-indent:1;">'
                       + "".join(f'<li style="margin:1px 0;">{escape(p)}</li>' for p in parts) + "</ul>")

    if data["summary"].strip():
        heading("summary")
        out.append(f'<p style="margin:5px 0 0 0;">{escape(data["summary"].strip()).replace(chr(10), "<br>")}</p>')
    for kind in ("experience", "projects", "education"):
        entries = filled(data, kind)
        if not entries:
            continue
        heading(kind)
        for entry in entries:
            title = entry.get("role") or entry.get("degree") or ""
            org = entry.get("org") or entry.get("school") or ""
            sub = "  ·  ".join(escape(x.strip()) for x in (org, entry.get("place", "")) if x.strip())
            out.append('<table width="100%" cellspacing="0" cellpadding="0" style="margin-top:8px;"><tr>'
                       f'<td><span style="font-weight:700;">{escape(title.strip())}</span>'
                       + (f'<br><span style="color:{soft};">{sub}</span>' if sub else "") + "</td>"
                       f'<td align="right" valign="top" style="color:{soft}; white-space:nowrap;">'
                       f'{escape(period(entry, data["lang"]))}</td></tr></table>')
            bullets(entry.get("details", ""))
    if items(data["skills"]):
        heading("skills")
        out.append(f'<p style="margin:5px 0 0 0;">{" · ".join(escape(s) for s in items(data["skills"]))}</p>')
    for key in ("certifications", "languages"):
        if lines(data[key]):
            heading(key)
            bullets(data[key])
    out.append("</div>")
    return "".join(out)


def to_text(data):
    """Teks polos untuk pencocokan CV dan salinan cepat."""
    data = normalize(data)
    words = HEADINGS[data["lang"]]
    parts = [data["name"], data["headline"], " | ".join(contact_parts(data))]
    if data["summary"].strip():
        parts += ["", words["summary"].upper(), data["summary"].strip()]
    for kind in ("experience", "projects", "education"):
        entries = filled(data, kind)
        if entries:
            parts += ["", words[kind].upper()]
        for entry in entries:
            title = entry.get("role") or entry.get("degree") or ""
            org = entry.get("org") or entry.get("school") or ""
            parts.append(" — ".join(x for x in (title, org, entry.get("place", ""), period(entry, data["lang"])) if x.strip()))
            parts += [f"- {line}" for line in lines(entry.get("details", ""))]
    if items(data["skills"]):
        parts += ["", words["skills"].upper(), ", ".join(items(data["skills"]))]
    for key in ("certifications", "languages"):
        if lines(data[key]):
            parts += ["", words[key].upper()] + [f"- {line}" for line in lines(data[key])]
    return "\n".join(p for p in parts if p is not None).strip()


PAGE_MM, MARGIN_MM = (210, 297), (16, 14)
LAYOUT_DPI = 96
_FONT = {}


def _font():
    """Daftarkan font Unicode: Segoe UI di Windows, DejaVu di Linux, atau Vera bawaan ReportLab."""
    if _FONT:
        return _FONT["regular"], _FONT["bold"]
    import os
    from pathlib import Path
    import reportlab
    from reportlab.lib.fonts import addMapping
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    windows = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    bundled = Path(reportlab.__file__).parent / "fonts"
    for regular, bold in ((windows / "segoeui.ttf", windows / "segoeuib.ttf"),
                          (Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
                           Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")),
                          (bundled / "Vera.ttf", bundled / "VeraBd.ttf")):
        if regular.is_file() and bold.is_file():
            try:
                pdfmetrics.registerFont(TTFont("CVSans", str(regular)))
                pdfmetrics.registerFont(TTFont("CVSans-Bold", str(bold)))
            except Exception:
                continue
            addMapping("CVSans", 0, 0, "CVSans")
            addMapping("CVSans", 1, 0, "CVSans-Bold")
            _FONT.update(regular="CVSans", bold="CVSans-Bold")
            return _FONT["regular"], _FONT["bold"]
    _FONT.update(regular="Helvetica", bold="Helvetica-Bold")
    return _FONT["regular"], _FONT["bold"]


def save_pdf(data, path):
    """PDF A4 berteks (bisa dibaca ATS) dengan tata letak yang sama seperti pratinjau web."""
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_RIGHT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import (HRFlowable, KeepTogether, ListFlowable, ListItem, Paragraph,
                                    SimpleDocTemplate, Spacer, Table, TableStyle)
    data = normalize(data)
    words = HEADINGS[data["lang"]]
    modern = data["template"] == "modern"
    regular, bold = _font()
    ink, soft, rule = colors.HexColor("#111827"), colors.HexColor("#4b5563"), colors.HexColor("#d1d5db")
    accent = colors.HexColor(ACCENT) if modern else ink

    def style(name, size, font=regular, color=ink, leading=None, **extra):
        return ParagraphStyle(name, fontName=font, fontSize=size, textColor=color,
                              leading=leading or size * 1.38, **extra)
    body = style("body", 10)
    styles = {
        "name": style("name", 21, bold, accent, 25),
        "headline": style("headline", 11.5, color=soft, spaceBefore=1),
        "contact": style("contact", 9.5, color=soft, spaceBefore=5),
        "heading": style("heading", 11.5 if modern else 10.5, bold, accent, spaceBefore=13),
        "title": style("title", 10, bold),
        "sub": style("sub", 10, color=soft),
        "when": style("when", 10, color=soft, alignment=TA_RIGHT),
    }

    def text(value):
        return xml_escape(str(value)).replace("\n", "<br/>")

    story = [Paragraph(text(data["name"].strip() or "CV"), styles["name"])]
    if data["headline"].strip():
        story.append(Paragraph(text(data["headline"]), styles["headline"]))
    if contact_parts(data):
        story.append(Paragraph("  |  ".join(text(c) for c in contact_parts(data)), styles["contact"]))

    def heading(key):
        title = words[key] if modern else words[key].upper()
        story.append(Paragraph(text(title), styles["heading"]))
        story.append(HRFlowable(width="100%", thickness=0.8, color=accent if modern else rule,
                                spaceBefore=2, spaceAfter=5))

    def bullets(value):
        parts = lines(value)
        if len(parts) == 1:
            return [Paragraph(text(parts[0]), body)]
        if not parts:
            return []
        return [ListFlowable([ListItem(Paragraph(text(p), body), leftIndent=12) for p in parts],
                             bulletType="bullet", start="•", bulletFontName=regular, bulletFontSize=9,
                             leftIndent=12, bulletOffsetY=-0.5)]

    if data["summary"].strip():
        heading("summary")
        story.append(Paragraph(text(data["summary"].strip()), body))
    width = A4[0] - 2 * MARGIN_MM[0] * mm
    for kind in ("experience", "projects", "education"):
        entries = filled(data, kind)
        if not entries:
            continue
        heading(kind)
        for entry in entries:
            title = entry.get("role") or entry.get("degree") or ""
            org = entry.get("org") or entry.get("school") or ""
            sub = "  ·  ".join(x.strip() for x in (org, entry.get("place", "")) if x.strip())
            left = [Paragraph(text(title.strip()), styles["title"])]
            if sub:
                left.append(Paragraph(text(sub), styles["sub"]))
            row = Table([[left, Paragraph(text(period(entry, data["lang"])), styles["when"])]],
                        colWidths=[width * 0.72, width * 0.28])
            row.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                     ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 0),
                                     ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]))
            story.append(KeepTogether([Spacer(1, 6), row] + bullets(entry.get("details", ""))))
    if items(data["skills"]):
        heading("skills")
        story.append(Paragraph(" · ".join(text(s) for s in items(data["skills"])), body))
    for key in ("certifications", "languages"):
        if lines(data[key]):
            heading(key)
            story.extend(bullets(data[key]))
    document = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=MARGIN_MM[0] * mm,
                                 rightMargin=MARGIN_MM[0] * mm, topMargin=MARGIN_MM[1] * mm,
                                 bottomMargin=MARGIN_MM[1] * mm, title=data["name"] or "CV",
                                 author=data["name"], creator="LokerDesk")
    document.build(story)
    return str(path)


def _run(text, bold=False, size=None, color=None):
    props = ""
    if bold:
        props += "<w:b/>"
    if color:
        props += f'<w:color w:val="{color.lstrip("#")}"/>'
    if size:
        props += f'<w:sz w:val="{int(size * 2)}"/>'
    rpr = f"<w:rPr>{props}</w:rPr>" if props else ""
    return f'<w:r>{rpr}<w:t xml:space="preserve">{xml_escape(text)}</w:t></w:r>'


def _para(runs, before=0, after=60, indent=0, border=None, right_tab=False):
    ppr = f'<w:spacing w:before="{before}" w:after="{after}"/>'
    if indent:
        ppr += f'<w:ind w:left="{indent}" w:hanging="200"/>'
    if border:
        ppr += f'<w:pBdr><w:bottom w:val="single" w:sz="6" w:space="2" w:color="{border}"/></w:pBdr>'
    if right_tab:
        ppr += '<w:tabs><w:tab w:val="right" w:pos="9638"/></w:tabs>'
    return f"<w:p><w:pPr>{ppr}</w:pPr>{''.join(runs)}</w:p>"


def save_docx(data, path):
    """DOCX sederhana yang mudah disunting di Word, tanpa pustaka tambahan."""
    data = normalize(data)
    words = HEADINGS[data["lang"]]
    modern = data["template"] == "modern"
    accent = ACCENT if modern else "#111827"
    body = [_para([_run(data["name"] or "CV", True, 20, accent)], after=0)]
    if data["headline"].strip():
        body.append(_para([_run(data["headline"], size=11.5, color="#4b5563")], after=40))
    if contact_parts(data):
        body.append(_para([_run("  |  ".join(contact_parts(data)), size=9.5, color="#4b5563")]))

    def heading(key):
        body.append(_para([_run(words[key] if modern else words[key].upper(), True, 11, accent)],
                          before=240, after=80, border=accent.lstrip("#") if modern else "D1D5DB"))

    def bullets(text):
        parts = lines(text)
        if len(parts) == 1:
            body.append(_para([_run(parts[0], size=10)]))
        for part in parts if len(parts) > 1 else []:
            body.append(_para([_run("•  " + part, size=10)], after=20, indent=360))

    if data["summary"].strip():
        heading("summary")
        for part in data["summary"].strip().splitlines():
            body.append(_para([_run(part, size=10)]))
    for kind in ("experience", "projects", "education"):
        entries = filled(data, kind)
        if entries:
            heading(kind)
        for entry in entries:
            title = entry.get("role") or entry.get("degree") or ""
            org = entry.get("org") or entry.get("school") or ""
            when = period(entry, data["lang"])
            runs = [_run(title, True, 10.5)]
            if when:
                runs.append(f'<w:r><w:tab/></w:r>{_run(when, size=10, color="#4b5563")}')
            body.append(_para(runs, before=120, after=0, right_tab=True))
            sub = "  ·  ".join(x for x in (org, entry.get("place", "")) if x.strip())
            if sub:
                body.append(_para([_run(sub, size=10, color="#4b5563")], after=40))
            bullets(entry.get("details", ""))
    if items(data["skills"]):
        heading("skills")
        body.append(_para([_run(" · ".join(items(data["skills"])), size=10)]))
    for key in ("certifications", "languages"):
        if lines(data[key]):
            heading(key)
            bullets(data[key])
    document = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
                + "".join(body) +
                '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
                '<w:pgMar w:top="794" w:right="907" w:bottom="794" w:left="907" w:header="0" w:footer="0" w:gutter="0"/>'
                '</w:sectPr></w:body></w:document>')
    styles = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
              '<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/>'
              '<w:color w:val="111827"/><w:sz w:val="20"/></w:rPr></w:rPrDefault></w:docDefaults></w:styles>')
    with ZipFile(path, "w", ZIP_DEFLATED) as docx:
        docx.writestr("[Content_Types].xml",
                      '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                      '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                      '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                      '<Default Extension="xml" ContentType="application/xml"/>'
                      '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                      '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
                      '</Types>')
        docx.writestr("_rels/.rels",
                      '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                      '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                      '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
                      '</Relationships>')
        docx.writestr("word/_rels/document.xml.rels",
                      '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                      '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                      '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
                      '</Relationships>')
        docx.writestr("word/document.xml", document)
        docx.writestr("word/styles.xml", styles)
    return str(path)


def missing_skills(data, demanded, limit=10):
    """Keahlian yang sering diminta lowongan tetapi belum ada di CV."""
    text = " " + " ".join(to_text(data).casefold().split()) + " "
    result = []
    for term in demanded:
        key = " ".join(term.casefold().split())
        if key and not re.search(r"(?<![\w+#])" + re.escape(key) + r"(?![\w+#])", text):
            result.append(term)
        if len(result) >= limit:
            break
    return result
