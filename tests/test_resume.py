import base64
import io
import json
import re
import unittest
from zipfile import ZipFile
from xml.etree import ElementTree

import resume
from cv_match import read_cv
from workspace_data import Store
from tests import scratch_directory


SAMPLE = {
    "name": "Rina <Lestari> & Co", "headline": "Data Analyst", "email": "rina@email.com",
    "skills": "SQL, Power BI; Python", "summary": "Analis data.",
    "experience": [{"role": "Analyst", "org": "PT A", "start": "Jan 2023", "end": "",
                    "details": "- Membuat dashboard\n• Otomasi laporan"}],
    "education": [{"degree": "S1 SI", "school": "Kampus", "start": "2017", "end": "2021"}],
}


class ResumeModelTests(unittest.TestCase):
    def test_normalize_drops_bad_values(self):
        data = resume.normalize({"name": 5, "lang": "xx", "template": "?", "experience": ["bad", {"role": "R"}]})
        self.assertEqual(data["name"], "5")
        self.assertEqual((data["lang"], data["template"]), ("id", "ats"))
        self.assertEqual(data["experience"], [dict({key: "" for key in resume.ENTRY_LISTS["experience"]}, role="R")])
        self.assertTrue(resume.is_empty(resume.blank()))

    def test_text_and_present_label(self):
        text = resume.to_text(SAMPLE)
        self.assertIn("Jan 2023 – Sekarang", text)
        self.assertIn("- Otomasi laporan", text)
        self.assertIn("SQL, Power BI, Python", text)
        self.assertIn("Present", resume.to_text(dict(SAMPLE, lang="en")))

    def test_docx_is_valid_and_readable(self):
        with scratch_directory() as tmp:
            path = tmp / "cv.docx"
            resume.save_docx(dict(SAMPLE, template="modern"), path)
            with ZipFile(path) as docx:
                ElementTree.fromstring(docx.read("word/document.xml"))
                self.assertIn("[Content_Types].xml", docx.namelist())
            text = read_cv(path)
        self.assertIn("Rina <Lestari> & Co", text)
        self.assertIn("Membuat dashboard", text)

    def test_every_template_exports_readable_pdf_and_docx(self):
        # Banyak entri supaya pemotongan halaman ikut teruji; karakter kontrol tidak boleh merusak XML.
        data = dict(SAMPLE, email="rina@email.com", links="linkedin.com/in/rina?a=1&b=2", awards="Juara\x0b 1",
                    experience=SAMPLE["experience"] * 12)
        with scratch_directory() as tmp:
            for template in resume.TEMPLATES:
                with self.subTest(template):
                    pdf, docx = tmp / f"{template}.pdf", tmp / f"{template}.docx"
                    resume.save_pdf(dict(data, template=template), pdf)
                    resume.save_docx(dict(data, template=template), docx)
                    for path in (pdf, docx):
                        text = read_cv(path)
                        self.assertIn("Rina <Lestari> & Co", text)
                        self.assertEqual(text.count("Otomasi laporan"), 12)
                    with ZipFile(docx) as archive:
                        for name in archive.namelist():
                            ElementTree.fromstring(archive.read(name))
                        self.assertIn("https://linkedin.com/in/rina?a=1&amp;b=2",
                                      archive.read("word/_rels/document.xml.rels").decode())

    def test_layout_settings_change_pdf_and_docx(self):
        from pypdf import PdfReader
        data = dict(SAMPLE, experience=SAMPLE["experience"] * 30)
        small = dict(textSize="small", spacing="tight", margin="narrow", font="serif")
        large = dict(textSize="large", spacing="loose", margin="wide", font="sans")
        self.assertEqual(resume.normalize({"textSize": "huge", "margin": ["wide"]})["textSize"], "")
        self.assertEqual(resume.normalize({"margin": ["wide"]})["margin"], "")
        self.assertEqual(resume._design(resume.normalize({}))[0]["size"], resume.TEMPLATES["ats"]["size"])
        with scratch_directory() as tmp:
            for template in resume.TEMPLATES:
                with self.subTest(template):
                    pages, margins = [], []
                    for layout in (small, {}, large):
                        resume.save_pdf(dict(data, template=template, **layout), tmp / "cv.pdf")
                        resume.save_docx(dict(data, template=template, **layout), tmp / "cv.docx")
                        pages.append(len(PdfReader(tmp / "cv.pdf").pages))
                        self.assertEqual(read_cv(tmp / "cv.pdf").count("Otomasi laporan"), 30)
                        with ZipFile(tmp / "cv.docx") as docx:
                            document, styles = (docx.read(f"word/{name}.xml").decode() for name in ("document", "styles"))
                            for number in re.findall(r'w:(?:w|sz|line|before|left)="([^"]*)"', document + styles):
                                self.assertRegex(number, r"^\d+$")
                            margins.append(int(re.search(r'<w:pgMar w:top="(\d+)"', document)[1]))
                            self.assertEqual("Palatino" in styles, layout is small or (not layout and template == "formal"))
                    self.assertEqual((pages, margins), (sorted(pages), sorted(set(margins))))
                    self.assertLess(pages[0], pages[2])

    def test_photo_is_embedded_and_bad_photo_is_ignored(self):
        from PIL import Image
        from pypdf import PdfReader
        source = io.BytesIO()
        Image.new("RGB", (300, 300), "red").save(source, "JPEG")
        photo = "data:image/jpeg;base64," + base64.b64encode(source.getvalue()).decode()
        broken = "data:image/jpeg;base64," + base64.b64encode(b"bukan gambar").decode()
        for value in ("data:image/svg+xml;base64,AAAA", "https://a.id/x.jpg", 5, photo + "A" * resume.MAX_PHOTO):
            self.assertEqual(resume.normalize({"photo": value})["photo"], "")
        with scratch_directory() as tmp:
            for template in resume.TEMPLATES:
                for value, count in ((photo, 1), (broken, 0)):
                    with self.subTest(template=template, count=count):
                        data = dict(SAMPLE, template=template, photo=value)
                        resume.save_pdf(data, tmp / "cv.pdf")
                        resume.save_docx(data, tmp / "cv.docx")
                        self.assertEqual(len(PdfReader(tmp / "cv.pdf").pages[0].images), count)
                        with ZipFile(tmp / "cv.docx") as docx:
                            self.assertEqual("word/media/foto.jpg" in docx.namelist(), bool(count))
                            self.assertEqual("<w:drawing>" in docx.read("word/document.xml").decode(), bool(count))

    def test_long_sidebar_continues_on_next_page(self):
        data = dict(SAMPLE, template="sidebar", certifications="\n".join(f"Pelatihan {i}." for i in range(120)))
        with scratch_directory() as tmp:
            resume.save_pdf(data, tmp / "cv.pdf")
            text = read_cv(tmp / "cv.pdf")
        self.assertTrue(all(f"Pelatihan {i}." in text for i in range(120)))
        self.assertLess(text.index("Rina <Lestari>"), text.index("Pelatihan 0."))

    def test_publications_keep_active_links(self):
        self.assertEqual(resume.split_urls("Jurnal A. https://doi.org/10.1/x(2)a."),
                         [("Jurnal A. ", ""), ("https://doi.org/10.1/x(2)a", "https://doi.org/10.1/x(2)a"), (".", "")])
        data = dict(SAMPLE, publications="Lestari, R. (2024). Judul <A>. https://doi.org/10.1/a?b=1&c=2\nLestari, R. (2023). Judul B.")
        self.assertIn("PUBLIKASI", resume.to_text(data))
        with scratch_directory() as tmp:
            resume.save_pdf(data, tmp / "cv.pdf")
            resume.save_docx(data, tmp / "cv.docx")
            self.assertIn(b"https://doi.org/10.1/a?b=1&c=2", (tmp / "cv.pdf").read_bytes())
            self.assertIn("Judul <A>.", read_cv(tmp / "cv.docx"))
            with ZipFile(tmp / "cv.docx") as docx:
                self.assertIn("https://doi.org/10.1/a?b=1&amp;c=2", docx.read("word/_rels/document.xml.rels").decode())

    def test_order_hidden_and_custom_section(self):
        data = dict(SAMPLE, order=["education", "skills", "x"], hidden=["summary"], custom="SIM A", customTitle="Lisensi")
        keys = [(key, title) for key, title, _ in resume.sections(resume.normalize(data))]
        self.assertEqual(keys, [("education", "Pendidikan"), ("skills", "Keahlian"),
                                ("experience", "Pengalaman Kerja"), ("custom", "Lisensi")])
        self.assertNotIn("Analis data.", resume.to_text(data))

    def test_skill_groups_period_and_links(self):
        self.assertEqual(resume.skill_groups("SQL, Excel\nAlat: SAP; Jira\nKomunikasi"),
                         [("", ["SQL", "Excel", "Komunikasi"]), ("Alat", ["SAP", "Jira"])])
        self.assertEqual(resume.period({"start": "2024", "end": "2024"}, "id"), "2024")
        self.assertEqual([resume.link_target(v) for v in
                          ("a@b.co", "github.com/a", "http://a.id", "javascript:alert(1)", "Bandung, Jawa Barat", "0812")],
                         ["mailto:a@b.co", "https://github.com/a", "http://a.id", "", "", ""])

    def test_old_single_resume_is_moved_once(self):
        with scratch_directory() as tmp:
            store = Store(tmp / "a.sqlite3")
            store.save_preference("resume", json.dumps(SAMPLE))
            store.close()
            store = Store(tmp / "a.sqlite3")
            [record] = store.resumes()
            self.assertEqual((record["label"], record["resume"]["email"]), ("CV saya", "rina@email.com"))
            store.delete_resume(record["id"])
            store.close()
            store = Store(tmp / "a.sqlite3")
            self.assertEqual(store.resumes(), [])
            store.close()

    def test_missing_skills_uses_word_boundaries(self):
        self.assertEqual(resume.missing_skills(SAMPLE, ["SQL", "Docker", "Java", "Python"]), ["Docker", "Java"])
