"""Penyusun CV: model data, teks polos, PDF, dan DOCX tanpa layanan eksternal.

Nama bagian, warna, dan ukuran templat dibaca dari web/src/lib/resume-spec.json, berkas yang
sama dengan pratinjau web, supaya hasil ekspor dan pratinjau tidak berbeda.
"""
import json
import re
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape
from zipfile import ZIP_DEFLATED, ZipFile

SPEC = json.loads((Path(__file__).parent / "web/src/lib/resume-spec.json").read_text(encoding="utf-8"))
SECTIONS, HEADINGS = SPEC["sections"], SPEC["headings"]
TEMPLATES, ACCENTS = SPEC["templates"], SPEC["accents"]

ENTRY_LISTS = {
    "experience": ("role", "org", "place", "start", "end", "details"),
    "education": ("degree", "school", "place", "start", "end", "details"),
    "projects": ("role", "org", "place", "start", "end", "details"),
}
LINE_LISTS = ("certifications", "awards", "languages", "custom")
TEXT_FIELDS = ("name", "headline", "email", "phone", "location", "links", "summary",
               "skills", "certifications", "awards", "languages", "customTitle", "custom")
INK, SOFT, RULE = "#111827", "#4b5563", "#d1d5db"
DEFAULT_LABEL = "CV saya"


def blank():
    data = {key: "" for key in TEXT_FIELDS}
    data.update(lang="id", template="ats", accent="", order=list(SECTIONS), hidden=[],
                experience=[], education=[], projects=[])
    return data


def _clean(value):
    """Buang karakter kontrol (sering terbawa saat menempel teks) yang merusak XML pada DOCX."""
    text = str(value or "").encode("utf-8", "ignore").decode("utf-8")
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]", "", text)


def clean_label(value):
    return " ".join(_clean(value).split())[:60] or DEFAULT_LABEL


def normalize(data):
    """Bentuk aman dari data tersimpan: kunci yang hilang diisi, tipe yang salah dibuang."""
    clean = blank()
    if not isinstance(data, dict):
        return clean
    for key in TEXT_FIELDS:
        clean[key] = _clean(data.get(key))
    for key, allowed in (("lang", HEADINGS), ("template", TEMPLATES), ("accent", ACCENTS)):
        if isinstance(data.get(key), str) and data[key] in allowed:
            clean[key] = data[key]
    order = data.get("order") if isinstance(data.get("order"), list) else []
    hidden = data.get("hidden") if isinstance(data.get("hidden"), list) else []
    known = [key for key in order if key in SECTIONS]
    clean["order"] = list(dict.fromkeys(known + SECTIONS))
    clean["hidden"] = [key for key in SECTIONS if key in hidden]
    for kind, keys in ENTRY_LISTS.items():
        entries = data.get(kind) if isinstance(data.get(kind), list) else []
        clean[kind] = [{k: _clean(item.get(k)) for k in keys} for item in entries if isinstance(item, dict)]
    return clean


def is_empty(data):
    return not any(str(data.get(k) or "").strip() for k in TEXT_FIELDS) and not any(
        any(v.strip() for v in entry.values()) for kind in ENTRY_LISTS for entry in data.get(kind, []))


def lines(text):
    """Pisahkan teks per baris dan buang tanda poin di awal."""
    parts = (re.sub(r"^\s*[-•*·]\s*", "", line).strip() for line in str(text).splitlines())
    return [part for part in parts if part]


def skill_groups(text):
    """[(label, [keahlian])]. Baris "Alat: Excel, SAP" menjadi kelompok; sisanya digabung tanpa label."""
    groups, plain = [], []
    for line in lines(text):
        match = re.match(r"([^:,;]{1,40}):\s+(.+)$", line)
        target = plain
        if match:
            target = []
            groups.append((match[1].strip(), target))
        target += [part.strip() for part in re.split(r"[,;]", match[2] if match else line) if part.strip()]
    return ([("", plain)] if plain else []) + [group for group in groups if group[1]]


def period(entry, lang):
    start, end = entry.get("start", "").strip(), entry.get("end", "").strip()
    if start and not end:
        end = HEADINGS[lang]["present"]
    return start if start == end else " – ".join(part for part in (start, end) if part)


def contact_parts(data):
    return [data[k].strip() for k in ("email", "phone", "location") if data[k].strip()] + lines(data["links"])


def link_target(value):
    """Alamat mailto/https untuk kontak yang memang berupa email atau tautan, selain itu kosong."""
    if re.fullmatch(r"[^@\s:/]+@[^@\s]+\.[^@\s]+", value):
        return "mailto:" + value
    if re.fullmatch(r"(https?://)?([\w-]+\.)+[a-z]{2,}(:\d+)?([/?#]\S*)?", value, re.I):
        return value if re.match(r"https?://", value, re.I) else "https://" + value
    return ""


def entry_parts(entry):
    """(judul, keterangan) satu entri pengalaman, pendidikan, atau proyek."""
    title = (entry.get("role") or entry.get("degree") or "").strip()
    sub = [x.strip() for x in (entry.get("org") or entry.get("school") or "", entry.get("place", "")) if x.strip()]
    return (title, sub) if title else (sub[0] if sub else "", sub[1:])


def sections(data):
    """Bagian yang terisi dan tidak disembunyikan, sesuai urutan pilihan pengguna: [(kunci, judul, isi)]."""
    words, result = HEADINGS[data["lang"]], []
    for key in data["order"]:
        if key in data["hidden"]:
            continue
        if key in ENTRY_LISTS:
            content = [e for e in data[key] if any(v.strip() for v in e.values())]
        elif key == "skills":
            content = skill_groups(data[key])
        else:
            content = data[key].strip() if key == "summary" else lines(data[key])
        if content:
            title = data["customTitle"].strip() if key == "custom" else ""
            result.append((key, title or words[key], content))
    return result


def to_text(data):
    """Teks polos untuk pencocokan CV dan salinan cepat."""
    data = normalize(data)
    parts = [data["name"], data["headline"], " | ".join(contact_parts(data))]
    for key, title, content in sections(data):
        parts += ["", title.upper()]
        if key == "summary":
            parts.append(content)
        elif key == "skills":
            parts += [(f"{label}: " if label else "") + ", ".join(skills) for label, skills in content]
        elif key in ENTRY_LISTS:
            for entry in content:
                head, sub = entry_parts(entry)
                parts.append(" — ".join(x for x in (head, *sub, period(entry, data["lang"])) if x))
                parts += [f"- {line}" for line in lines(entry["details"])]
        else:
            parts += [f"- {line}" for line in content]
    return "\n".join(parts).strip()


# ------------------------------------------------------------------ PDF

_FONTS = {}


def _font(kind):
    """Daftarkan font Unicode: milik Windows, DejaVu di Linux, atau Vera bawaan ReportLab."""
    if kind in _FONTS:
        return _FONTS[kind]
    import os
    import reportlab
    from reportlab.lib.fonts import addMapping
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    windows = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    linux = Path("/usr/share/fonts/truetype/dejavu")
    bundled = Path(reportlab.__file__).parent / "fonts"
    candidates = {
        "sans": ((windows / "segoeui.ttf", windows / "segoeuib.ttf"),
                 (linux / "DejaVuSans.ttf", linux / "DejaVuSans-Bold.ttf"),
                 (bundled / "Vera.ttf", bundled / "VeraBd.ttf")),
        "serif": ((windows / "pala.ttf", windows / "palab.ttf"),
                  (windows / "times.ttf", windows / "timesbd.ttf"),
                  (linux / "DejaVuSerif.ttf", linux / "DejaVuSerif-Bold.ttf")),
    }[kind]
    name = "CV" + kind.capitalize()
    for regular, bold in candidates:
        if regular.is_file() and bold.is_file():
            try:
                pdfmetrics.registerFont(TTFont(name, str(regular)))
                pdfmetrics.registerFont(TTFont(name + "-Bold", str(bold)))
            except Exception:
                continue
            addMapping(name, 0, 0, name)
            addMapping(name, 1, 0, name + "-Bold")
            _FONTS[kind] = (name, name + "-Bold")
            return _FONTS[kind]
    _FONTS[kind] = ("Times-Roman", "Times-Bold") if kind == "serif" else ("Helvetica", "Helvetica-Bold")
    return _FONTS[kind]


def _tint(color, amount=0.92):
    """Versi sangat muda dari warna aksen untuk latar judul bagian."""
    channels = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    return "#" + "".join(f"{round(c + (255 - c) * amount):02x}" for c in channels)


def _design(data):
    """Ukuran templat dan warna aksen: pilihan pengguna, atau bawaan templat bila belum dipilih."""
    spec = TEMPLATES[data["template"]]
    return spec, ACCENTS[data["accent"] or spec["accent"]]["color"] if spec["colored"] else INK


def save_pdf(data, path):
    """PDF A4 berteks (bisa dibaca ATS) dengan tata letak yang sama seperti pratinjau web."""
    from reportlab.lib.colors import HexColor
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import (BaseDocTemplate, Frame, HRFlowable, KeepTogether, PageTemplate, Paragraph,
                                    Table, TableStyle)
    data = normalize(data)
    spec, accent = _design(data)
    regular, bold = _font(spec["font"])
    size, align = spec["size"], TA_CENTER if spec["align"] == "center" else TA_LEFT
    width = A4[0] - 2 * spec["marginX"] * mm

    def style(name, size, font=regular, color=INK, leading=spec["leading"], **extra):
        return ParagraphStyle(name, fontName=font, fontSize=size, textColor=HexColor(color),
                              leading=size * leading, allowWidows=0, allowOrphans=0, **extra)
    body = style("body", size)
    bullet = style("bullet", size, leftIndent=12, bulletIndent=2, bulletFontName=regular, bulletFontSize=size)
    title_style = style("title", size, bold)
    sub_style = style("sub", size, color=SOFT)
    when_style = style("when", size, color=SOFT, alignment=TA_RIGHT)
    heading_style = style("heading", spec["headingSize"], bold, accent, keepWithNext=1,
                          alignment=TA_CENTER if spec["heading"] == "center" else TA_LEFT)

    def text(value):
        return xml_escape(str(value)).replace("\n", "<br/>")

    def contact(value):
        target = link_target(value)
        return f'<a href="{xml_escape(target, {chr(34): "&quot;"})}">{text(value)}</a>' if target else text(value)

    story = [Paragraph(text(data["name"].strip() or "CV"),
                       style("name", spec["nameSize"], bold, accent, 1.2, alignment=align))]
    if data["headline"].strip():
        story.append(Paragraph(text(data["headline"].strip()),
                               style("headline", size + 1.5, color=SOFT, spaceBefore=1, alignment=align)))
    if contact_parts(data):
        story.append(Paragraph("&nbsp;&nbsp;|&nbsp; ".join(contact(c) for c in contact_parts(data)),
                               style("contact", size - 0.5, color=SOFT, spaceBefore=4, alignment=align)))

    def heading(title):
        label = Paragraph(text(title.upper() if spec["upper"] else title), heading_style)
        if spec["heading"] == "bar":
            block = Table([[label]], colWidths=[width], spaceBefore=spec["gap"], spaceAfter=5)
            block.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), HexColor(_tint(accent))),
                ("LINEBEFORE", (0, 0), (0, -1), 3, HexColor(accent), "butt"),
                ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 1.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
            block.keepWithNext = True
            return [block]
        label.style.spaceBefore = spec["gap"]
        line = HRFlowable(width="100%", thickness=0.8, spaceBefore=2, spaceAfter=5,
                          color=HexColor(RULE if spec["heading"] == "line" else accent))
        line.keepWithNext = True
        return [label, line]

    def points(parts):
        if len(parts) == 1:
            return [Paragraph(text(parts[0]), body)]
        return [Paragraph(text(part), bullet, bulletText="•") for part in parts]

    def entry_block(entry, first):
        head, sub = entry_parts(entry)
        if spec["inline"]:
            left = [Paragraph(f"<b>{text(head)}</b>" + "".join(f" · {text(s)}" for s in sub), body)]
        else:
            left = [Paragraph(text(head), title_style)]
            if sub:
                left.append(Paragraph("&nbsp; · &nbsp;".join(text(s) for s in sub), sub_style))
        row = Table([[left, Paragraph(text(period(entry, data["lang"])), when_style)]],
                    colWidths=[width * 0.72, width * 0.28], spaceBefore=0 if first else size * 0.7)
        row.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                 ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 0),
                                 ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]))
        details = points(lines(entry["details"]))
        # Entri pendek tetap utuh; entri panjang boleh berlanjut ke halaman berikutnya setelah dua poin.
        kept = len(details) if len(details) <= 3 else 2
        return [KeepTogether([row] + details[:kept])] + details[kept:]

    for key, title, content in sections(data):
        story += heading(title)
        if key == "summary":
            story.append(Paragraph(text(content), body))
        elif key == "skills":
            story += [Paragraph((f"<b>{text(label)}:</b> " if label else "") + text(", ".join(skills)), body)
                      for label, skills in content]
        elif key in ENTRY_LISTS:
            for index, entry in enumerate(content):
                story += entry_block(entry, index == 0)
        else:
            story += points(content)

    margin_x, margin_y = spec["marginX"] * mm, spec["marginY"] * mm
    document = BaseDocTemplate(str(path), pagesize=A4, title=f"CV {data['name']}".strip(),
                               author=data["name"], creator="LokerDesk", lang=data["lang"])
    frame = Frame(margin_x, margin_y, width, A4[1] - 2 * margin_y,
                  leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    document.addPageTemplates(PageTemplate(frames=[frame]))
    document.build(story)
    return str(path)


# ------------------------------------------------------------------ DOCX

XML = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
WORD = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
OFFICE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PACKAGE = "http://schemas.openxmlformats.org/package/2006"
MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml"


def _run(text, bold=False, color=None):
    props = ("<w:b/>" if bold else "") + (f'<w:color w:val="{color.lstrip("#")}"/>' if color else "")
    parts = '<w:br/>'.join(f'<w:t xml:space="preserve">{xml_escape(part)}</w:t>' for part in text.split("\n"))
    return f"<w:r>{f'<w:rPr>{props}</w:rPr>' if props else ''}{parts}</w:r>"


def _docx_styles(spec, accent, text_width):
    """Gaya Word bernama, supaya pengguna bisa mengubah tampilan seluruh CV dari panel Styles."""
    font = "Palatino Linotype" if spec["font"] == "serif" else "Calibri"
    size, gap, center = spec["size"] + 0.5, spec["gap"] * 20, '<w:jc w:val="center"/>'
    align = center if spec["align"] == "center" else ""
    color = accent.lstrip("#")

    def style(key, name, ppr="", size=size, bold=False, color="", extra=""):
        rpr = (("<w:b/>" if bold else "") + (f'<w:color w:val="{color.lstrip("#")}"/>' if color else "")
               + f'<w:sz w:val="{round(size * 2)}"/>')
        return (f'<w:style w:type="paragraph" w:styleId="{key}"{extra}><w:name w:val="{name}"/>'
                f'{"" if key == "Normal" else "<w:basedOn w:val=" + chr(34) + "Normal" + chr(34) + "/>"}<w:qFormat/>'
                f'<w:pPr>{ppr}</w:pPr><w:rPr>{rpr}</w:rPr></w:style>')

    border = {"bar": f'<w:pBdr><w:left w:val="single" w:sz="24" w:space="6" w:color="{color}"/></w:pBdr>'
                     f'<w:shd w:val="clear" w:color="auto" w:fill="{_tint(accent).lstrip("#")}"/>',
              "line": f'<w:pBdr><w:bottom w:val="single" w:sz="6" w:space="2" w:color="{RULE.lstrip("#")}"/></w:pBdr>',
              }.get(spec["heading"], f'<w:pBdr><w:bottom w:val="single" w:sz="6" w:space="2" w:color="{color}"/></w:pBdr>')
    indent = '<w:ind w:left="140"/>' if spec["heading"] == "bar" else ""
    return (f'{XML}<w:styles xmlns:w="{WORD}"><w:docDefaults><w:rPrDefault><w:rPr>'
            f'<w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:eastAsia="{font}" w:cs="{font}"/>'
            f'<w:color w:val="{INK.lstrip("#")}"/></w:rPr></w:rPrDefault></w:docDefaults>'
            + style("Normal", "Normal", '<w:spacing w:after="20" w:line="252" w:lineRule="auto"/>', extra=' w:default="1"')
            + style("Title", "Title", f'<w:spacing w:after="0"/>{align}', spec["nameSize"], True, accent)
            + style("Subtitle", "Subtitle", f'<w:spacing w:after="40"/>{align}', size + 1, color=SOFT)
            + style("Contact", "Contact", f'<w:spacing w:after="40"/>{align}', size - 0.5, color=SOFT)
            + style("Heading1", "heading 1",
                    f'<w:keepNext/>{border}<w:spacing w:before="{gap}" w:after="80"/>{indent}'
                    f'{center if spec["heading"] == "center" else ""}<w:outlineLvl w:val="0"/>',
                    spec["headingSize"] + 0.5, True, accent)
            + style("EntryTitle", "Entry Title",
                    f'<w:keepNext/><w:tabs><w:tab w:val="right" w:pos="{text_width}"/></w:tabs>'
                    f'<w:spacing w:before="{round(size * 9)}" w:after="0"/>')
            + style("EntryDetail", "Entry Detail", '<w:keepNext/><w:spacing w:after="20"/>', color=SOFT)
            + style("ListBullet", "List Bullet",
                    '<w:numPr><w:numId w:val="1"/></w:numPr><w:spacing w:after="20"/><w:ind w:left="284" w:hanging="200"/>')
            + "</w:styles>")


def save_docx(data, path):
    """DOCX yang mudah disunting di Word: gaya bernama, poin asli, tautan aktif, tanpa pustaka tambahan."""
    data = normalize(data)
    spec, accent = _design(data)
    margin_x, margin_y = (round(spec[key] * 56.693) for key in ("marginX", "marginY"))
    body, links = [], []

    def add(style, *runs):
        body.append(f'<w:p><w:pPr><w:pStyle w:val="{style}"/></w:pPr>{"".join(runs)}</w:p>')

    def contact(value):
        target = link_target(value)
        if not target:
            return _run(value)
        links.append(target)
        return f'<w:hyperlink r:id="link{len(links)}">{_run(value)}</w:hyperlink>'

    def points(parts):
        for part in parts:
            add("Normal" if len(parts) == 1 else "ListBullet", _run(part))

    add("Title", _run(data["name"].strip() or "CV"))
    if data["headline"].strip():
        add("Subtitle", _run(data["headline"].strip()))
    if contact_parts(data):
        runs = [contact(value) for value in contact_parts(data)]
        add("Contact", _run("  |  ").join(runs))
    for key, title, content in sections(data):
        add("Heading1", _run(title.upper() if spec["upper"] else title))
        if key == "summary":
            add("Normal", _run(content))
        elif key == "skills":
            for label, skills in content:
                add("Normal", _run(f"{label}: ", True) if label else "", _run(", ".join(skills)))
        elif key in ENTRY_LISTS:
            for entry in content:
                head, sub = entry_parts(entry)
                when = period(entry, data["lang"])
                runs = [_run(head, True)]
                if spec["inline"] and sub:
                    runs.append(_run("".join(f" · {s}" for s in sub)))
                if when:
                    runs += ["<w:r><w:tab/></w:r>", _run(when, color=SOFT)]
                add("EntryTitle", *runs)
                if sub and not spec["inline"]:
                    add("EntryDetail", _run("  ·  ".join(sub)))
                points(lines(entry["details"]))
        else:
            points(content)

    quote = {'"': "&quot;"}
    relation = f'<Relationship Id="{{}}" Type="{OFFICE}/{{}}" Target="{{}}"{{}}/>'
    files = {
        "[Content_Types].xml":
            f'<Types xmlns="{PACKAGE}/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            f'<Override PartName="/word/document.xml" ContentType="{MIME}.document.main+xml"/>'
            f'<Override PartName="/word/styles.xml" ContentType="{MIME}.styles+xml"/>'
            f'<Override PartName="/word/numbering.xml" ContentType="{MIME}.numbering+xml"/>'
            '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
            '</Types>',
        "_rels/.rels":
            f'<Relationships xmlns="{PACKAGE}/relationships">'
            + relation.format("rId1", "officeDocument", "word/document.xml", "")
            + f'<Relationship Id="rId2" Type="{PACKAGE}/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
            '</Relationships>',
        "docProps/core.xml":
            f'<cp:coreProperties xmlns:cp="{PACKAGE}/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/">'
            f'<dc:title>{xml_escape(("CV " + data["name"]).strip())}</dc:title>'
            f'<dc:creator>{xml_escape(data["name"])}</dc:creator></cp:coreProperties>',
        "word/_rels/document.xml.rels":
            f'<Relationships xmlns="{PACKAGE}/relationships">'
            + relation.format("rId1", "styles", "styles.xml", "") + relation.format("rId2", "numbering", "numbering.xml", "")
            + "".join(relation.format(f"link{i}", "hyperlink", xml_escape(target, quote), ' TargetMode="External"')
                      for i, target in enumerate(links, 1))
            + '</Relationships>',
        "word/numbering.xml":
            f'<w:numbering xmlns:w="{WORD}"><w:abstractNum w:abstractNumId="0"><w:multiLevelType w:val="hybridMultilevel"/>'
            '<w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="bullet"/><w:lvlText w:val="•"/><w:lvlJc w:val="left"/>'
            '<w:pPr><w:ind w:left="284" w:hanging="200"/></w:pPr></w:lvl></w:abstractNum>'
            '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num></w:numbering>',
        "word/document.xml":
            f'<w:document xmlns:w="{WORD}" xmlns:r="{OFFICE}"><w:body>{"".join(body)}'
            '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
            f'<w:pgMar w:top="{margin_y}" w:right="{margin_x}" w:bottom="{margin_y}" w:left="{margin_x}" '
            'w:header="0" w:footer="0" w:gutter="0"/></w:sectPr></w:body></w:document>',
    }
    with ZipFile(path, "w", ZIP_DEFLATED) as docx:
        for name, content in files.items():
            docx.writestr(name, XML + content)
        docx.writestr("word/styles.xml", _docx_styles(spec, accent, 11906 - 2 * margin_x))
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
