"""Kecocokan istilah pada CV, tanpa layanan eksternal.

Istilah lowongan dicocokkan beserta sinonimnya (JS = JavaScript, Bahasa Inggris =
English) dan keterampilan terkait yang lebih spesifik (PostgreSQL memenuhi SQL,
Laravel memenuhi PHP). Kecocokan lewat keterampilan terkait ditandai pada daftar.
"""
import re
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

VOCABULARY = (
    "Excel|Microsoft Word|PowerPoint|Microsoft Office|Google Sheets|SQL|Python|Power BI|"
    "Tableau|Looker|JavaScript|TypeScript|Java|C++|C#|PHP|Laravel|React|Node.js|Vue|"
    "HTML|CSS|Git|Docker|Linux|AWS|Azure|Kubernetes|Figma|Canva|Photoshop|Illustrator|"
    "SEO|SEM|Social Media|Digital Marketing|Copywriting|Marketing|Sales|CRM|SAP|"
    "Akuntansi|Accounting|Pajak|Tax|Customer Service|Administrasi|Data Entry|"
    "Bahasa Inggris|English|Negotiation|Komunikasi|Communication|Leadership|"
    "Project Management|Supply Chain|AutoCAD|Machine Learning|Analisis Data|Data Analysis|"
    # Istilah IT tambahan, sesuai fokus kata kunci aplikasi
    "Golang|Kotlin|Swift|Flutter|Dart|Android|iOS|React Native|Angular|Next.js|Django|"
    "Flask|FastAPI|Spring Boot|.NET|Ruby on Rails|PostgreSQL|MySQL|SQL Server|Oracle|"
    "MongoDB|Redis|Elasticsearch|NoSQL|GCP|Cloud|Terraform|Ansible|Jenkins|CI/CD|"
    "REST API|GraphQL|Microservices|Agile|Scrum|Jira|Pandas|NumPy|TensorFlow|PyTorch|"
    "Scikit-learn|Deep Learning|NLP|Computer Vision|Spark|Hadoop|Airflow|ETL|BigQuery|"
    "Data Visualization|Business Intelligence|Statistics|UI/UX|Cyber Security|"
    "Networking|Unit Testing|Selenium|Quality Assurance|Problem Solving|Teamwork"
).split("|")

# Sinonim: setiap kelompok dianggap istilah yang sama.
SYNONYMS = [
    ["JavaScript", "JS", "ECMAScript"], ["Node.js", "NodeJS", "Node JS"],
    ["React", "React.js", "ReactJS"], ["Vue", "Vue.js", "VueJS"],
    ["Angular", "AngularJS", "Angular.js"], ["Next.js", "NextJS"],
    ["Golang", "Go lang", "Go programming"], ["PostgreSQL", "Postgres", "PSQL"],
    ["SQL Server", "Microsoft SQL Server", "MSSQL", "MS SQL"], ["MongoDB", "Mongo"],
    ["Kubernetes", "K8s"], ["AWS", "Amazon Web Services"],
    ["GCP", "Google Cloud", "Google Cloud Platform"], ["Azure", "Microsoft Azure"],
    ["Machine Learning", "ML", "Pembelajaran Mesin"], ["Deep Learning", "Pembelajaran Mendalam"],
    ["Artificial Intelligence", "AI", "Kecerdasan Buatan"],
    ["NLP", "Natural Language Processing"], ["Computer Vision", "Visi Komputer"],
    ["CI/CD", "CICD", "Continuous Integration", "Continuous Delivery", "Continuous Deployment"],
    ["REST API", "RESTful API", "RESTful", "REST APIs"], ["Microservices", "Microservice"],
    ["Excel", "Microsoft Excel", "MS Excel"], ["Microsoft Word", "MS Word"],
    ["PowerPoint", "Microsoft PowerPoint", "MS PowerPoint"],
    ["Microsoft Office", "MS Office", "Office 365", "Microsoft 365"],
    ["Google Sheets", "GSheet", "Google Spreadsheet"], ["Power BI", "PowerBI"],
    ["Bahasa Inggris", "English", "Inggris"], ["Komunikasi", "Communication", "Communication Skills"],
    ["Leadership", "Kepemimpinan"], ["Negotiation", "Negosiasi"],
    ["Akuntansi", "Accounting"], ["Pajak", "Tax", "Perpajakan", "Taxation"],
    ["Analisis Data", "Data Analysis", "Data Analytics", "Analitik Data"],
    ["Project Management", "Manajemen Proyek"],
    ["Customer Service", "Layanan Pelanggan", "Pelayanan Pelanggan"],
    ["Administrasi", "Administration"], ["Teamwork", "Team Work", "Kerja Sama Tim", "Kerjasama Tim"],
    ["Problem Solving", "Pemecahan Masalah"], ["UI/UX", "UI UX", "UX/UI"],
    ["C#", "CSharp", "C Sharp"], ["C++", "CPP"], [".NET", "DotNet", "ASP.NET", ".NET Core"],
    ["HTML", "HTML5"], ["CSS", "CSS3"], ["Spring Boot", "SpringBoot"],
    ["Scikit-learn", "Sklearn", "Scikit Learn"], ["Cyber Security", "Cybersecurity", "Keamanan Siber"],
    ["Quality Assurance", "QA"], ["SEO", "Search Engine Optimization"],
    ["Digital Marketing", "Pemasaran Digital"], ["Social Media", "Media Sosial"],
    ["Supply Chain", "Rantai Pasok"], ["Data Visualization", "Visualisasi Data"],
    ["Statistics", "Statistik", "Statistika"], ["Unit Testing", "Unit Test"],
    ["Data Entry", "Entri Data", "Input Data"], ["Ruby on Rails", "Rails", "RoR"],
    ["Elasticsearch", "Elastic Search"],
]

# Keterampilan spesifik di CV yang juga memenuhi istilah umum di lowongan.
RELATED = {
    "SQL": ["PostgreSQL", "MySQL", "SQL Server", "Oracle", "SQLite", "MariaDB", "BigQuery"],
    "NoSQL": ["MongoDB", "Redis", "Cassandra", "DynamoDB", "Firebase", "Elasticsearch"],
    "JavaScript": ["TypeScript", "React", "Vue", "Angular", "Next.js", "Node.js", "jQuery", "Express"],
    "React": ["Next.js", "React Native"], "Vue": ["Nuxt"],
    "PHP": ["Laravel", "CodeIgniter", "Symfony", "WordPress"],
    "Python": ["Django", "Flask", "FastAPI", "Pandas", "NumPy"],
    "Java": ["Spring Boot", "Spring"], "Git": ["GitHub", "GitLab", "Bitbucket"],
    "Cloud": ["AWS", "GCP", "Azure"],
    "Machine Learning": ["Deep Learning", "TensorFlow", "PyTorch", "Scikit-learn", "Keras", "XGBoost"],
    "Deep Learning": ["TensorFlow", "PyTorch", "Keras"],
    "Artificial Intelligence": ["Machine Learning", "Deep Learning", "NLP", "Computer Vision"],
    "Data Visualization": ["Tableau", "Power BI", "Looker", "Metabase"],
    "Business Intelligence": ["Tableau", "Power BI", "Looker", "Metabase"],
    "Microsoft Office": ["Excel", "Microsoft Word", "PowerPoint"],
    "CI/CD": ["Jenkins", "GitHub Actions", "GitLab CI", "CircleCI", "ArgoCD"],
    "Agile": ["Scrum", "Kanban"],
    "Quality Assurance": ["Selenium", "Cypress", "Unit Testing", "Postman"],
}

_GROUP = {}
for _group in SYNONYMS:
    for _alias in _group:
        _GROUP[_alias.casefold()] = _group[0].casefold()
_ALIASES = {}
for _group in SYNONYMS:
    _ALIASES[_group[0].casefold()] = [a.casefold() for a in _group]
_RELATED = {}
for _general, _specifics in RELATED.items():
    _RELATED.setdefault(_GROUP.get(_general.casefold(), _general.casefold()), []).extend(_specifics)


def canonical(term):
    key = " ".join(str(term).split()).casefold()
    return _GROUP.get(key, key)


def forms(term):
    """Semua bentuk tulisan yang setara dengan istilah."""
    key = canonical(term)
    return _ALIASES.get(key, [key])


def read_cv(path):
    path = Path(path)
    if path.stat().st_size > 10_000_000:
        raise ValueError("Ukuran dokumen maksimal 10 MB.")
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        from pypdf import PdfReader
        pdf = PdfReader(path)
        if pdf.is_encrypted:
            raise ValueError("Gunakan PDF tanpa kata sandi.")
        text = "\n".join(page.extract_text() or "" for page in pdf.pages[:30])
    elif suffix == ".docx":
        with ZipFile(path) as doc:
            xml = doc.getinfo("word/document.xml")
            if xml.file_size > 12_000_000:
                raise ValueError("Isi DOCX terlalu besar.")
            root = ElementTree.fromstring(doc.read(xml))
            text = "\n".join("".join(t.text or "" for t in p.findall(".//{*}t"))
                             for p in root.findall(".//{*}p"))
    elif suffix == ".txt":
        text = path.read_text(encoding="utf-8-sig")
    else:
        raise ValueError("Pilih PDF, DOCX, atau TXT.")
    if not text.strip():
        raise ValueError("Teks tidak terbaca. Tempel teks CV atau gunakan dokumen tanpa pemindaian.")
    return text.strip()


def contains(text, term):
    return bool(re.search(r"(?<![\w+#])" + re.escape(term.casefold()) + r"(?![\w+#])", text))


def _present(text, term):
    return any(contains(text, form) for form in forms(term))


def match_term(cv, term):
    """"" bila tidak cocok, istilah itu sendiri, atau keterampilan terkait yang memenuhinya."""
    if _present(cv, term):
        return term
    for specific in _RELATED.get(canonical(term), []):
        if _present(cv, specific):
            return specific
    return ""


def job_terms(job):
    """Istilah keahlian unik lowongan; sinonim dihitung sekali."""
    raw = str(job.get("skills") or "")
    terms = {}
    for piece in re.split(r"[,;|\n•]", raw):
        term = " ".join(piece.split())
        if 0 < len(term) <= 80:
            terms.setdefault(canonical(term), term)
    if not terms:
        text = " ".join(str(job.get(k) or "") for k in
                        ("title", "description", "tags", "qualifications", "responsibilities"))
        text = " ".join(text.casefold().split())
        for term in VOCABULARY:
            if _present(text, term):
                terms.setdefault(canonical(term), term)
    return list(terms.values())


def compare(job, cv):
    """Kembalikan persentase, istilah sesuai dan istilah yang belum ditemukan."""
    if not cv:
        return None, [], []
    terms = job_terms(job)
    if not terms:
        return None, [], []
    cv = " ".join(cv.casefold().split())
    found, missing = [], []
    for term in terms:
        via = match_term(cv, term)
        if not via:
            missing.append(term)
        elif via == term:
            found.append(term)
        else:
            found.append(f"{term} (lewat {via})")
    return round(100 * len(found) / len(terms)), found, missing
