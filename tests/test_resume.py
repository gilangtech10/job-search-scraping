import unittest
from zipfile import ZipFile
from xml.etree import ElementTree

import resume
from cv_match import read_cv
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
