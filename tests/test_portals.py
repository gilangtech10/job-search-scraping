"""Uji parser tanpa akses internet. Seluruh lowongan di sini fiktif."""
import csv
import json
from pathlib import Path
from tests import scratch_directory
from threading import Event
from unittest import TestCase
from unittest.mock import Mock, patch

from bs4 import BeautifulSoup
from openpyxl import load_workbook

import scraper
from export import save
from job_schema import FIELDS, LABELS
from scrapers import common, dealls, glints, indeed, jobstreet, kalibrr, linkedin, loker
from scrapers.details import job_posting, web_link


def response(text="", data=None, status=200):
    result = Mock(text=text, status_code=status, headers={})
    result.json.return_value = data
    return result


POSTING = {
    "@type": "JobPosting", "datePosted": "2026-11-29", "validThrough": "2027-01-15T00:00:00",
    "educationRequirements": {"credentialCategory": "S1"},
    "experienceRequirements": {"monthsOfExperience": 12},
    "description": "<p>Analisis laporan</p>", "jobBenefits": ["Asuransi", "Transportasi"],
    "skills": ["Python", "SQL"], "jobLocationType": "TELECOMMUTE",
    "baseSalary": {"currency": "IDR", "value": {
        "minValue": 6000000, "maxValue": 9000000, "unitText": "MONTH"}},
    "hiringOrganization": {"name": "Perusahaan Contoh", "sameAs": "https://example.org"},
}
DETAIL = ('<script type="application/ld+json">invalid</script>'
          '<script type="application/ld+json">' + json.dumps({"@graph": [POSTING]}) + '</script>')


class PortalTests(TestCase):
    def html_results(self, module, cards, detail=DETAIL):
        session = Mock()
        session.get.side_effect = [response(cards), response(detail)]
        with patch.object(module, "_session" if module in (indeed, jobstreet)
                          else "make_session", return_value=session):
            jobs = module.scrape("analyst", pages=1, details=True, delay=0)
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0]["deadline"], "2027-01-15")
        self.assertEqual(jobs[0]["description"], "Analisis laporan")
        self.assertEqual(set(jobs[0]), set(FIELDS))
        return jobs[0]

    def test_linkedin_nested_urn_and_criteria(self):
        job = self.html_results(linkedin, """
        <li><div data-entity-urn="urn:li:jobPosting:42">
        <a class="base-card__full-link" href="/jobs/view/data"></a>
        <h3 class="base-search-card__title">Data</h3>
        <h4 class="base-search-card__subtitle"><a href="/company/test?x=1">PT Tes</a></h4>
        </div></li>""", DETAIL + """
        <li class="description__job-criteria-item">
        <h3 class="description__job-criteria-subheader">Job function</h3>
        <span class="description__job-criteria-text">Research</span></li>""")
        self.assertEqual(job["job_id"], "42")
        self.assertEqual(job["company_url"], "https://www.linkedin.com/company/test")
        self.assertEqual(job["job_function"], "Research")

    def test_jobstreet_id_from_url(self):
        job = self.html_results(jobstreet, """
        <article data-automation="normalJob">
        <a href="/id/job/98?test" data-automation="jobTitle">Data</a>
        <p data-automation="jobShortDescription">Ringkas</p></article>""")
        self.assertEqual(job["job_id"], "98")
        self.assertEqual(job["salary_min"], 6000000)

    def test_loker_ignores_external_jobs(self):
        job = self.html_results(loker, """
        <article class="card"><a href="https://example.org/fake.html"><h3>X</h3></a></article>
        <article class="card"><a href="/data.html"><h3>Data</h3></a></article>""")
        self.assertEqual(job["url"], "https://www.loker.id/data.html")
        self.assertEqual(job["skills"], "Python, SQL")

    def test_indeed_attribute_is_not_always_salary(self):
        job = self.html_results(indeed, """
        <div class="job_seen_beacon"><a class="jcs-JobTitle" href="/viewjob?jk=abc">Data</a>
        <div data-testid="attribute_snippet_testid">Full-time</div></div>""")
        self.assertEqual(job["job_id"], "abc")
        self.assertIn("IDR", job["salary"])

    def test_dealls_zero_applicants_and_all_skills(self):
        item = {"id": "id", "slug": "data", "role": "Data", "workplaceType": "remote",
                "stats": {"applicantCount": 0}, "skills": [{"name": str(n)} for n in range(10)]}
        session = Mock()
        session.get.side_effect = [response(data={"data": {"docs": [item]}}), response(DETAIL)]
        with patch.object(dealls, "make_session", return_value=session):
            job, = dealls.scrape(details=True, delay=0)
        self.assertEqual(job["applicants"], "0 pelamar")
        self.assertTrue(job["skills"].endswith("8, 9"))
        self.assertEqual(job["education"], "S1")
        self.assertEqual(job["work_arrangement"], "Remote")

    def test_kalibrr_openings_not_applicants(self):
        item = {"id": 12, "name": "Data", "number_of_openings": 3,
                "qualifications": "<b>SQL</b>", "description": "x" * 5000,
                "is_hybrid": True, "base_salary": 5000000, "salary_interval": "month"}
        with patch.object(kalibrr, "_get", return_value=response(data={"jobs": [item]})):
            job, = kalibrr.scrape(details=True)
        self.assertEqual(job["openings"], 3)
        self.assertEqual(job["applicants"], "")
        self.assertEqual(job["qualifications"], "SQL")
        self.assertEqual(len(job["description"]), 5000)
        self.assertEqual(job["work_arrangement"], "Hybrid")

    def test_glints_next_fallback_and_salary(self):
        item = {"id": "job", "workArrangementOption": "ONSITE",
                "salaries": [{"minAmount": 60, "CurrencyCode": "USD", "salaryMode": "HOUR"}]}
        data = {"educationLevel": "Diploma", "minYearsOfExperience": 0,
                "maxYearsOfExperience": 2,
                "descriptionJsonString": json.dumps({"blocks": [{"text": "Uji"}]})}
        payload = {"props": {"pageProps": {"initialData": {"data": data}}}}
        session = Mock()
        session.post.return_value = response(data={"data": {"searchJobsV3": {"jobsInPage": [item]}}})
        session.get.return_value = response('<script id="__NEXT_DATA__">' + json.dumps(payload) + '</script>')
        with patch.object(glints, "_job_session", return_value=session):
            job, = glints.scrape(details=True, delay=0)
        self.assertEqual(job["description"], "Uji")
        self.assertEqual(job["experience"], "0–2 tahun")
        self.assertEqual(job["salary_min"], 60)
        self.assertEqual(job["currency"], "USD")

    def test_malformed_data_distinguished_from_no_results(self):
        args = scraper.build_parser().parse_args(["-p", "1"])
        for data, failed in (({}, True), ({"data": {"docs": []}}, False)):
            with patch.object(dealls, "_get", return_value=response(data=data)):
                jobs, _, error = scraper.scrape_source("dealls", args)
            self.assertFalse(jobs)
            self.assertEqual(bool(error), failed)

    def test_cancel_before_network(self):
        stop = Event()
        stop.set()
        with patch.object(dealls, "_get") as request:
            jobs, _, error = scraper.scrape_source("dealls", None, stop=stop)
        request.assert_not_called()
        self.assertEqual(error, "Dihentikan")

    def test_partial_keeps_jobs(self):
        args = scraper.build_parser().parse_args(["-p", "1", "--details", "--delay", "0"])
        session = Mock()
        session.get.side_effect = [response(data={"data": {"docs": [{"id": "a", "slug": "a"}]}}),
                                   response(status=404)]
        with patch.object(dealls, "make_session", return_value=session):
            jobs, _, error = scraper.scrape_source("dealls", args)
        self.assertEqual(len(jobs), 1)
        self.assertIn("404", error)

    def test_exports(self):
        info = job_posting(BeautifulSoup(DETAIL, "lxml"))
        self.assertEqual(info["experience"], "12 bulan")
        self.assertEqual(info["benefits"], "Asuransi, Transportasi")
        self.assertFalse(web_link("file:///private"))
        self.assertFalse(web_link("javascript:alert()"))
        job = common.new_job("sample", title="=test", **info)
        with scratch_directory() as tmp:
            for fmt in ["csv", "json", "xlsx"]:
                path = Path(tmp) / f"hasil.v2.{fmt}"
                self.assertEqual(save([job], fmt, str(path)), path)
                if fmt == "csv":
                    with path.open(encoding="utf-8-sig") as handle:
                        data = next(csv.DictReader(handle))
                    self.assertEqual(data["title"], "'=test")
                    self.assertEqual(data["education"], "S1")
                elif fmt == "json":
                    self.assertEqual(json.loads(path.read_text(encoding="utf-8")), [job])
                else:
                    wb = load_workbook(path)
                    ws = wb.active
                    self.assertEqual(ws.max_column, len(LABELS) + 1)
                    self.assertEqual(ws.cell(2, FIELDS.index("salary_min") + 2).value, 6000000)
                    self.assertEqual(ws.cell(2, FIELDS.index("company_url") + 2).hyperlink.target,
                                     "https://example.org")
                    wb.close()
