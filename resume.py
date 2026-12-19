"""Penyusun CV: model data, teks polos, PDF, dan DOCX tanpa layanan eksternal.

Nama bagian, warna, dan ukuran templat dibaca dari web/src/lib/resume-spec.json, berkas yang
sama dengan pratinjau web, supaya hasil ekspor dan pratinjau tidak berbeda.
"""
import base64
import io
import json
import math
import re
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape
from zipfile import ZIP_DEFLATED, ZipFile

SPEC = json.loads((Path(__file__).parent / "web/src/lib/resume-spec.json").read_text(encoding="utf-8"))
SECTIONS, HEADINGS = SPEC["sections"], SPEC["headings"]
TEMPLATES, ACCENTS, LAYOUT = SPEC["templates"], SPEC["accents"], SPEC["layout"]

ENTRY_LISTS = {
    "experience": ("role", "org", "place", "start", "end", "details"),
    "education": ("degree", "school", "place", "start", "end", "details"),
    "projects": ("role", "org", "place", "start", "end", "details"),
}
TEXT_FIELDS = ("name", "headline", "email", "phone", "location", "links", "summary",
               "skills", "certifications", "publications", "awards", "languages", "customTitle", "custom")
INK, SOFT, RULE, WHITE = "#111827", "#4b5563", "#d1d5db", "#ffffff"
MAX_PHOTO = 1_500_000  # karakter data URL; foto dari web sekitar 60 KB
DEFAULT_LABEL = "CV saya"


def blank():
    data = {key: "" for key in TEXT_FIELDS}
    data.update(lang="id", template="ats", accent="", photo="", order=list(SECTIONS), hidden=[],
                experience=[], education=[], projects=[], **dict.fromkeys(LAYOUT, ""))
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
    for key, allowed in (("lang", HEADINGS), ("template", TEMPLATES), ("accent", ACCENTS), *LAYOUT.items()):
        if isinstance(data.get(key), str) and data[key] in allowed:
            clean[key] = data[key]
    photo = data.get("photo")
    if isinstance(photo, str) and len(photo) <= MAX_PHOTO and re.fullmatch(r"data:image/jpeg;base64,[A-Za-z0-9+/]+=*", photo):
        clean["photo"] = photo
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


def split_urls(value):
    """Pecah teks menjadi [(potongan, alamat)]; alamat kosong untuk teks biasa. Dipakai untuk DOI di publikasi."""
    parts = re.split(r"(https?://[^\s<>]*[^\s<>.,;:)\]])", value)
    return [(part, part if index % 2 else "") for index, part in enumerate(parts) if part]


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


def _photo(data):
    """Foto JPEG 3:4 yang sudah ditulis ulang (tanpa metadata), atau None bila kosong atau rusak."""
    if not data["photo"]:
        return None
    from PIL import Image, ImageOps
    try:
        with Image.open(io.BytesIO(base64.b64decode(data["photo"].partition(",")[2])), formats=["JPEG"]) as source:
            image = ImageOps.fit(ImageOps.exif_transpose(source).convert("RGB"), (480, 640))
    except (ValueError, OSError, Image.DecompressionBombError):
        return None
    output = io.BytesIO()
    image.save(output, "JPEG", quality=90)
    return output.getvalue()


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
    """Ukuran templat dan warna aksen: pilihan pengguna, atau bawaan templat bila belum dipilih.

    Hitungan tata letak harus sama dengan design() di web/src/lib/resume.ts.
    """
    spec = dict(TEMPLATES[data["template"]])
    text, margin = LAYOUT["textSize"].get(data["textSize"], 1), LAYOUT["margin"].get(data["margin"], 1)
    spacing = LAYOUT["spacing"].get(data["spacing"], {"leading": 1, "gap": 1})
    for factor, keys in ((text, ("size", "headingSize", "nameSize")), (margin, ("marginX", "marginY"))):
        for key in keys:
            spec[key] = math.floor(spec[key] * factor * 2 + 0.5) / 2
    spec.update(font=data["font"] or spec["font"], leading=spec["leading"] * spacing["leading"],
                gap=spec["gap"] * spacing["gap"], leadingScale=spacing["leading"], gapScale=spacing["gap"])
    return spec, ACCENTS[data["accent"] or spec["accent"]]["color"] if spec["colored"] else INK


def save_pdf(data, path):
    """PDF A4 berteks dengan tata letak yang sama seperti pratinjau web."""
    data = normalize(data)
    # Kolom samping bisa lebih panjang dari isi utama; tambah halaman sampai semuanya termuat.
    for extra_pages in range(20):
        if _build_pdf(data, path, extra_pages):
            return str(path)
    raise ValueError("Isi kolom samping terlalu panjang.")


def _build_pdf(data, path, extra_pages):
    """Tulis PDF. False bila masih ada isi kolom samping yang belum termuat."""
    from reportlab.lib.colors import HexColor
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import (BaseDocTemplate, Frame, HRFlowable, Image, KeepTogether, PageBreak, PageTemplate,
                                    Paragraph, Table, TableStyle)
    spec, accent = _design(data)
    regular, bold = _font(spec["font"])
    size, align = spec["size"], TA_CENTER if spec["align"] == "center" else TA_LEFT
    margin_x, margin_y = spec["marginX"] * mm, spec["marginY"] * mm
    side_keys, side_width = spec.get("sidebar", []), spec.get("sidebarWidth", 0) * mm
    main_x = margin_x + side_width + spec.get("sidebarGap", 0) * mm
    width, height = A4[0] - main_x - margin_x, A4[1] - 2 * margin_y
    band = spec["header"] == "band"
    timeline = width * 0.22 if spec["entry"] == "timeline" else 0
    photo_bytes = _photo(data)

    def style(name, size, font=regular, color=INK, leading=spec["leading"], **extra):
        return ParagraphStyle(name, fontName=font, fontSize=size, textColor=HexColor(color),
                              leading=size * leading, allowWidows=0, allowOrphans=0, **extra)

    # Titik pada huruf serif lebih lebar; inden kurang dari ini menggeser baris pertama saja.
    hang = 12 if spec["font"] == "sans" else 13.5

    def pair(indent):
        """Gaya paragraf biasa dan poin dengan inden yang sama."""
        return (style(f"body{indent}", size, leftIndent=indent),
                style(f"bullet{indent}", size, leftIndent=indent + hang, bulletIndent=indent + hang - 10 if hang == 12 else indent,
                      bulletFontName=regular, bulletFontSize=size))
    plain_styles, entry_styles = pair(0), pair(timeline)
    body = plain_styles[0]
    title_style = style("title", size, bold)
    sub_style = style("sub", size, color=SOFT)
    when_style = style("when", size, color=SOFT, alignment=TA_LEFT if timeline else TA_RIGHT)
    heading_style = style("heading", spec["headingSize"], bold, accent, keepWithNext=1,
                          alignment=TA_CENTER if spec["heading"] == "center" else TA_LEFT)

    def text(value):
        return xml_escape(str(value)).replace("\n", "<br/>")

    def anchor(value, target):
        return f'<a href="{xml_escape(target, {chr(34): "&quot;"})}">{text(value)}</a>' if target else text(value)

    def contact(value):
        return anchor(value, link_target(value))

    def linked(value):
        return "".join(anchor(part, target) for part, target in split_urls(value))

    def photo():
        image = Image(io.BytesIO(photo_bytes), spec["photo"] * 0.75 * mm, spec["photo"] * mm)
        image.hAlign = "LEFT"
        return image

    def columns(cells, widths, *commands, **extra):
        table = Table([cells], colWidths=widths, hAlign="LEFT", **extra)
        table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                   ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 0),
                                   ("BOTTOMPADDING", (0, 0), (-1, -1), 1), *commands]))
        return table

    def header():
        soft = WHITE if band else SOFT
        parts = [Paragraph(text(data["name"].strip() or "CV"),
                           style("name", spec["nameSize"], bold if spec["nameBold"] else regular,
                                 WHITE if band else accent, 1.2, alignment=align))]
        if data["headline"].strip():
            parts.append(Paragraph(text(data["headline"].strip()),
                                   style("headline", size + 1.5, color=soft, spaceBefore=1, alignment=align)))
        if contact_parts(data) and not side_keys:
            parts.append(Paragraph("&nbsp;&nbsp;|&nbsp; ".join(contact(c) for c in contact_parts(data)),
                                   style("contact", size - 0.5, color=soft, spaceBefore=4, alignment=align)))
        has_photo = photo_bytes and not side_keys
        if not band and not has_photo:
            return parts
        pad = 12 if band else 0
        photo_width = spec["photo"] * 0.75 * mm if has_photo else 0
        commands = [("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("RIGHTPADDING", (0, 0), (0, 0), 10)]
        if band:
            commands += [("BACKGROUND", (0, 0), (-1, -1), HexColor(accent)), ("LEFTPADDING", (0, 0), (0, 0), pad),
                         ("TOPPADDING", (0, 0), (-1, -1), pad - 2), ("BOTTOMPADDING", (0, 0), (-1, -1), pad)]
        if not has_photo:
            return [columns([parts], [width], *commands)]
        return [columns([parts, photo()], [width - photo_width - pad, photo_width + pad], *commands)]

    def heading(title, width):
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
        if spec["heading"] == "plain":
            label.style.spaceAfter = 4
            return [label]
        line = HRFlowable(width="100%", thickness=0.8, spaceBefore=2, spaceAfter=5,
                          color=HexColor(RULE if spec["heading"] == "line" else accent))
        line.keepWithNext = True
        return [label, line]

    def points(parts, styles=plain_styles):
        if len(parts) == 1:
            return [Paragraph(linked(parts[0]), styles[0])]
        return [Paragraph(linked(part), styles[1], bulletText="•") for part in parts]

    def entry_block(entry, first):
        head, sub = entry_parts(entry)
        if spec["entry"] == "inline":
            label = [Paragraph(f"<b>{text(head)}</b>" + "".join(f" · {text(s)}" for s in sub), body)]
        else:
            label = [Paragraph(text(head), title_style)]
            if sub:
                label.append(Paragraph("&nbsp; · &nbsp;".join(text(s) for s in sub), sub_style))
        when = Paragraph(text(period(entry, data["lang"])), when_style)
        space = 0 if first else size * 0.7 * spec["gapScale"]
        row = (columns([when, label], [timeline, width - timeline], ("RIGHTPADDING", (0, 0), (0, 0), 6), spaceBefore=space)
               if timeline else columns([label, when], [width * 0.72, width * 0.28], spaceBefore=space))
        details = points(lines(entry["details"]), entry_styles)
        # Entri pendek tetap utuh; entri panjang boleh berlanjut ke halaman berikutnya setelah dua poin.
        kept = len(details) if len(details) <= 3 else 2
        return [KeepTogether([row] + details[:kept])] + details[kept:]

    def section(key, title, content, width):
        story = heading(title, width)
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
        return story

    story, side = header(), []
    if side_keys:
        if photo_bytes:
            side.append(photo())
        if contact_parts(data):
            side += heading(HEADINGS[data["lang"]]["contact"], side_width)
            side += [Paragraph(contact(value), body) for value in contact_parts(data)]
    for key, title, content in sections(data):
        if key in side_keys:
            side += section(key, title, content, side_width)
        else:
            story += section(key, title, content, width)
    for _ in range(extra_pages):
        story += [PageBreak(), Paragraph("&nbsp;", body)]

    def draw_side(canvas, _document):
        if not side_keys:
            return
        canvas.setFillColor(HexColor(_tint(accent)))
        canvas.rect(0, 0, margin_x + side_width + 4 * mm, A4[1], stroke=0, fill=1)
        frame = Frame(margin_x, margin_y, side_width, height, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
        while side:
            if frame.add(side[0], canvas):
                side.pop(0)
                continue
            pieces = frame.split(side[0], canvas)
            if len(pieces) < 2:
                break
            side[:1] = pieces

    document = BaseDocTemplate(str(path), pagesize=A4, title=f"CV {data['name']}".strip(),
                               author=data["name"], creator="LokerDesk", lang=data["lang"])
    frame = Frame(main_x, margin_y, width, height, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    # Kolom samping digambar terakhir agar teks utama (nama, pengalaman) terbaca lebih dulu.
    document.addPageTemplates(PageTemplate(frames=[frame], onPageEnd=draw_side))
    document.build(story)
    return not side


# ------------------------------------------------------------------ DOCX

XML = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
WORD = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
OFFICE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PACKAGE = "http://schemas.openxmlformats.org/package/2006"
MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml"
DRAWING = "http://schemas.openxmlformats.org/drawingml/2006"
TWIPS = 56.693  # per milimeter


def _run(text, bold=False, color=None):
    props = ("<w:b/>" if bold else "") + (f'<w:color w:val="{color.lstrip("#")}"/>' if color else "")
    parts = '<w:br/>'.join(f'<w:t xml:space="preserve">{xml_escape(part)}</w:t>' for part in text.split("\n"))
    return f"<w:r>{f'<w:rPr>{props}</w:rPr>' if props else ''}{parts}</w:r>"


def _picture(height_mm, align):
    """Paragraf berisi foto 3:4."""
    size = f'cx="{round(height_mm * 0.75 * 36000)}" cy="{height_mm * 36000}"'
    return (f'<w:p><w:pPr><w:spacing w:after="0" w:line="240" w:lineRule="auto"/><w:jc w:val="{align}"/></w:pPr><w:r><w:drawing>'
            f'<wp:inline xmlns:wp="{DRAWING}/wordprocessingDrawing" distT="0" distB="0" distL="0" distR="0">'
            f'<wp:extent {size}/><wp:docPr id="1" name="Foto" descr="Foto"/>'
            f'<a:graphic xmlns:a="{DRAWING}/main"><a:graphicData uri="{DRAWING}/picture">'
            f'<pic:pic xmlns:pic="{DRAWING}/picture"><pic:nvPicPr><pic:cNvPr id="1" name="foto.jpg"/><pic:cNvPicPr/></pic:nvPicPr>'
            '<pic:blipFill><a:blip r:embed="photo"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
            f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext {size}/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
            '</pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>')


def _columns(cells, valign="top"):
    """Tabel satu baris tanpa garis. Tiap sel: (lebar, isi, warna latar atau "", jarak kiri, jarak kanan, jarak atas/bawah)."""
    grid = "".join(f'<w:gridCol w:w="{cell[0]}"/>' for cell in cells)
    row = ""
    for width, content, fill, left, right, vertical in cells:
        shade = f'<w:shd w:val="clear" w:color="auto" w:fill="{fill.lstrip("#")}"/>' if fill else ""
        row += (f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/>{shade}<w:tcMar>'
                f'<w:top w:w="{vertical}" w:type="dxa"/><w:left w:w="{left}" w:type="dxa"/>'
                f'<w:bottom w:w="{vertical}" w:type="dxa"/><w:right w:w="{right}" w:type="dxa"/></w:tcMar>'
                f'<w:vAlign w:val="{valign}"/></w:tcPr>{content}</w:tc>')
    return (f'<w:tbl><w:tblPr><w:tblW w:w="{sum(cell[0] for cell in cells)}" w:type="dxa"/><w:tblInd w:w="0" w:type="dxa"/>'
            '<w:tblLayout w:type="fixed"/><w:tblCellMar><w:left w:w="0" w:type="dxa"/><w:right w:w="0" w:type="dxa"/></w:tblCellMar>'
            f'</w:tblPr><w:tblGrid>{grid}</w:tblGrid><w:tr>{row}</w:tr></w:tbl>')


def _docx_styles(spec, accent, text_width):
    """Gaya Word bernama, supaya pengguna bisa mengubah tampilan seluruh CV dari panel Styles."""
    font = "Palatino Linotype" if spec["font"] == "serif" else "Calibri"
    extra_size = 0 if spec["font"] == "serif" else 0.5  # Calibri lebih kecil dari huruf sans di PDF
    size, gap, center = spec["size"] + extra_size, round(spec["gap"] * 20), '<w:jc w:val="center"/>'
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
              "plain": "",
              }.get(spec["heading"], f'<w:pBdr><w:bottom w:val="single" w:sz="6" w:space="2" w:color="{color}"/></w:pBdr>')
    indent = '<w:ind w:left="140"/>' if spec["heading"] == "bar" else ""
    timeline = round(text_width * 0.22) if spec["entry"] == "timeline" else 0
    entry_tab = (f'<w:tab w:val="left" w:pos="{timeline}"/>' if timeline else f'<w:tab w:val="right" w:pos="{text_width}"/>')
    entry_indent = f'<w:ind w:left="{timeline}" w:hanging="{timeline}"/>' if timeline else ""

    def bullet(key, name, left, number):
        return style(key, name, f'<w:numPr><w:numId w:val="{number}"/></w:numPr><w:spacing w:after="20"/>'
                                f'<w:ind w:left="{left + 284}" w:hanging="200"/>')
    return (f'{XML}<w:styles xmlns:w="{WORD}"><w:docDefaults><w:rPrDefault><w:rPr>'
            f'<w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:eastAsia="{font}" w:cs="{font}"/>'
            f'<w:color w:val="{INK.lstrip("#")}"/></w:rPr></w:rPrDefault></w:docDefaults>'
            + style("Normal", "Normal", f'<w:spacing w:after="20" w:line="{round(252 * spec["leadingScale"])}" w:lineRule="auto"/>', extra=' w:default="1"')
            + style("Title", "Title", f'<w:spacing w:after="0"/>{align}', spec["nameSize"], spec["nameBold"], accent)
            + style("Subtitle", "Subtitle", f'<w:spacing w:after="40"/>{align}', size + 1, color=SOFT)
            + style("Contact", "Contact", f'<w:spacing w:after="40"/>{align}', size - 0.5, color=SOFT)
            + style("Heading1", "heading 1",
                    f'<w:keepNext/>{border}<w:spacing w:before="{gap}" w:after="80"/>{indent}'
                    f'{center if spec["heading"] == "center" else ""}<w:outlineLvl w:val="0"/>',
                    spec["headingSize"] + extra_size, True, accent)
            + style("EntryTitle", "Entry Title",
                    f'<w:keepNext/><w:tabs>{entry_tab}</w:tabs><w:spacing w:before="{round(size * 9 * spec["gapScale"])}" w:after="0"/>{entry_indent}')
            + style("EntryDetail", "Entry Detail", f'<w:keepNext/><w:spacing w:after="20"/><w:ind w:left="{timeline}"/>', color=SOFT)
            + style("EntryText", "Entry Text", f'<w:ind w:left="{timeline}"/>')
            + bullet("EntryBullet", "Entry Bullet", timeline, 1) + bullet("ListBullet", "List Bullet", 0, 2)
            + "</w:styles>")


def save_docx(data, path):
    """DOCX yang mudah disunting di Word: gaya bernama, poin asli, tautan aktif, tanpa pustaka tambahan."""
    data = normalize(data)
    spec, accent = _design(data)
    margin_x, margin_y = (round(spec[key] * TWIPS) for key in ("marginX", "marginY"))
    page_width = 11906 - 2 * margin_x
    side_keys, side_width = spec.get("sidebar", []), round(spec.get("sidebarWidth", 0) * TWIPS)
    side_gap = round(spec.get("sidebarGap", 0) * TWIPS)
    text_width = page_width - side_width - side_gap
    band, photo = spec["header"] == "band", _photo(data)
    links = []

    def para(style, *runs):
        return f'<w:p><w:pPr><w:pStyle w:val="{style}"/></w:pPr>{"".join(runs)}</w:p>'

    def anchor(value, target, color=None):
        if not target:
            return _run(value, color=color)
        links.append(target)
        return f'<w:hyperlink r:id="link{len(links)}">{_run(value, color=color)}</w:hyperlink>'

    def contact(value, color=None):
        return anchor(value, link_target(value), color)

    def points(parts, single="Normal", many="ListBullet"):
        return [para(single if len(parts) == 1 else many, *(anchor(*piece) for piece in split_urls(part))) for part in parts]

    def header():
        color = WHITE if band else None
        parts = [para("Title", _run(data["name"].strip() or "CV", color=color))]
        if data["headline"].strip():
            parts.append(para("Subtitle", _run(data["headline"].strip(), color=color)))
        if contact_parts(data) and not side_keys:
            runs = [contact(value, color) for value in contact_parts(data)]
            parts.append(para("Contact", _run("  |  ", color=color).join(runs)))
        has_photo, pad, fill = photo and not side_keys, 200 if band else 0, accent if band else ""
        if not band and not has_photo:
            return parts
        photo_width = round(spec["photo"] * 0.75 * TWIPS) + pad if has_photo else 0
        cells = [(page_width - photo_width, "".join(parts), fill, pad, 160, pad)]
        if has_photo:
            cells.append((photo_width, _picture(spec["photo"], "left"), fill, 0, pad, pad))
        return [_columns(cells, "center")]

    def entry_block(entry):
        head, sub = entry_parts(entry)
        when, tab = period(entry, data["lang"]), "<w:r><w:tab/></w:r>"
        label = _run(head, True) + (_run("".join(f" · {s}" for s in sub)) if spec["entry"] == "inline" else "")
        date = _run(when, color=SOFT) if when else ""
        parts = [para("EntryTitle", date + tab + label if spec["entry"] == "timeline" else label + (tab + date if when else ""))]
        if sub and spec["entry"] != "inline":
            parts.append(para("EntryDetail", _run("  ·  ".join(sub))))
        return parts + points(lines(entry["details"]), "EntryText", "EntryBullet")

    def heading(title):
        return para("Heading1", _run(title.upper() if spec["upper"] else title))

    def section(key, title, content):
        parts = [heading(title)]
        if key == "summary":
            parts.append(para("Normal", _run(content)))
        elif key == "skills":
            parts += [para("Normal", _run(f"{label}: ", True) if label else "", _run(", ".join(skills)))
                      for label, skills in content]
        elif key in ENTRY_LISTS:
            for entry in content:
                parts += entry_block(entry)
        else:
            parts += points(content)
        return parts

    body, side = header(), []
    if side_keys:
        if photo:
            side.append(_picture(spec["photo"], "left"))
        if contact_parts(data):
            side.append(heading(HEADINGS[data["lang"]]["contact"]))
            side += [para("Normal", contact(value)) for value in contact_parts(data)]
    for key, title, content in sections(data):
        (side if key in side_keys else body).extend(section(key, title, content))
    if side_keys:
        body = [_columns([(side_width, "".join(side) or para("Normal"), _tint(accent), 160, 160, 120),
                          (page_width - side_width, "".join(body), "", side_gap, 0, 0)]),
                # Word mewajibkan paragraf setelah tabel; dibuat setipis mungkin agar tidak menambah halaman.
                '<w:p><w:pPr><w:spacing w:before="0" w:after="0" w:line="20" w:lineRule="exact"/></w:pPr></w:p>']

    quote = {'"': "&quot;"}
    relation = f'<Relationship Id="{{}}" Type="{OFFICE}/{{}}" Target="{{}}"{{}}/>'
    files = {
        "[Content_Types].xml":
            f'<Types xmlns="{PACKAGE}/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Default Extension="jpg" ContentType="image/jpeg"/>'
            f'<Override PartName="/word/document.xml" ContentType="{MIME}.document.main+xml"/>'
            f'<Override PartName="/word/styles.xml" ContentType="{MIME}.styles+xml"/>'
            f'<Override PartName="/word/numbering.xml" ContentType="{MIME}.numbering+xml"/>'
            f'<Override PartName="/word/settings.xml" ContentType="{MIME}.settings+xml"/>'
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
            + relation.format("rId3", "settings", "settings.xml", "")
            + (relation.format("photo", "image", "media/foto.jpg", "") if photo else "")
            + "".join(relation.format(f"link{i}", "hyperlink", xml_escape(target, quote), ' TargetMode="External"')
                      for i, target in enumerate(links, 1))
            + '</Relationships>',
        "word/numbering.xml":
            # Word mengikat satu daftar ke satu gaya, jadi kedua gaya poin butuh daftar sendiri.
            f'<w:numbering xmlns:w="{WORD}">'
            + "".join(f'<w:abstractNum w:abstractNumId="{n}"><w:multiLevelType w:val="hybridMultilevel"/>'
                      '<w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="bullet"/><w:lvlText w:val="•"/><w:lvlJc w:val="left"/>'
                      '<w:pPr><w:ind w:left="284" w:hanging="200"/></w:pPr></w:lvl></w:abstractNum>' for n in (1, 2))
            + "".join(f'<w:num w:numId="{n}"><w:abstractNumId w:val="{n}"/></w:num>' for n in (1, 2)) + '</w:numbering>',
        "word/settings.xml":
            # Mode Word 2013+: tepi tabel sejajar dengan margin halaman.
            f'<w:settings xmlns:w="{WORD}"><w:compat><w:compatSetting w:name="compatibilityMode" '
            'w:uri="http://schemas.microsoft.com/office/word" w:val="15"/></w:compat></w:settings>',
        "word/document.xml":
            f'<w:document xmlns:w="{WORD}" xmlns:r="{OFFICE}"><w:body>{"".join(body)}'
            '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
            f'<w:pgMar w:top="{margin_y}" w:right="{margin_x}" w:bottom="{margin_y}" w:left="{margin_x}" '
            'w:header="0" w:footer="0" w:gutter="0"/></w:sectPr></w:body></w:document>',
    }
    with ZipFile(path, "w", ZIP_DEFLATED) as docx:
        for name, content in files.items():
            docx.writestr(name, XML + content)
        docx.writestr("word/styles.xml", _docx_styles(spec, accent, text_width))
        if photo:
            docx.writestr("word/media/foto.jpg", photo)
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
