import json
import os
import unittest
from unittest.mock import patch
from zipfile import ZipFile
from xml.etree import ElementTree

import resume
from cv_match import read_cv
from tests import scratch_directory

try:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication, QFileDialog
    from desktop import Window
    import resume_page
except ModuleNotFoundError as exc:
    if exc.name != "PySide6":
        raise
    Window = None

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
        self.assertEqual(data["experience"], [dict(resume.blank_entry("experience"), role="R")])
        self.assertTrue(resume.is_empty(resume.blank()))

    def test_text_html_and_present_label(self):
        text = resume.to_text(SAMPLE)
        self.assertIn("Jan 2023 – Sekarang", text)
        self.assertIn("- Otomasi laporan", text)
        self.assertIn("SQL, Power BI, Python", text)
        html = resume.to_html(SAMPLE)
        self.assertIn("Rina &lt;Lestari&gt; &amp; Co", html)
        self.assertNotIn("<Lestari>", html)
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

    def test_missing_skills_uses_word_boundaries(self):
        self.assertEqual(resume.missing_skills(SAMPLE, ["SQL", "Docker", "Java", "Python"]), ["Docker", "Java"])


@unittest.skipUnless(Window, "GUI tidak terpasang")
class ResumePageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window()

    def tearDown(self):
        self.w.close()

    def test_autosave_pdf_and_match(self):
        page = self.w.resume
        self.w.navigate(6)
        page.set_data(SAMPLE)
        page.fields["name"].setText("Rina Lestari")
        page.flush()
        stored = json.loads(self.w.store.preference("resume"))
        self.assertEqual(stored["name"], "Rina Lestari")
        page.use_for_match()
        self.assertIn("Power BI", self.w.cv)
        self.assertEqual(self.w.cv_button.text(), "CV aktif")
        with scratch_directory() as tmp:
            target = tmp / "cv"
            with patch.object(QFileDialog, "getSaveFileName", return_value=(str(target), "")):
                page.export("pdf")
            pdf = target.with_suffix(".pdf")
            self.assertTrue(pdf.read_bytes().startswith(b"%PDF"))
            self.assertIn("Power BI", " ".join(read_cv(pdf).split()))
        self.assertGreaterEqual(len(resume_page.page_images(page.data(), 400)), 1)

    def test_entries_move_and_reload(self):
        page = self.w.resume
        page.set_data(dict(SAMPLE, experience=[{"role": "Satu"}, {"role": "Dua"}]))
        first = page.lists["experience"].items[0]
        page.lists["experience"].shift(first, 1)
        self.assertEqual([e["role"] for e in page.data()["experience"]], ["Dua", "Satu"])
        page.flush()
        again = resume_page.ResumePage(self.w)
        self.assertEqual([e["role"] for e in again.data()["experience"]], ["Dua", "Satu"])
