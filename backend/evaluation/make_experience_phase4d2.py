"""
Phase 4D.2: writes the experience attribution sets (labels 4d2.1,
ground_truth/phase4d2_experience_policy.md). Run once, before any
experience rule is changed; the files it writes are committed and pinned.

    venv/bin/python -m evaluation.make_experience_phase4d2

Synthetic postings only. Every label is written next to the text it labels.
The dev and held-out sets use different sentence banks, titles and
companies, so no sentence template appears in both.
"""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATASET = HERE / "dataset"
TRUTH = HERE / "ground_truth"
LABELS_VERSION = "4d2.1"

MATCHING_LEVEL = {"intern": 0, "apprentice": 0, "new_grad": 1, "entry": 1, "junior": 1, "mid": 2, "senior": 3,
                  "staff": 4, "lead": 4, "manager": 5, "director": 5}


def case(cid, area, title, lines, level, *, clear=True, conflict=False, years=None, pref=None, noexp=False,
         notapp=(), targeted=None, kinds=(), details=None):
    lines = [line for line in lines if line is not None]
    out = {
        "id": cid, "area": area, "title": title, "description": "\n".join(lines),
        "expected": {
            "level": level, "level_clear": clear, "level_conflict": conflict,
            "required_years": None if years is None else {"min": years[0], "max": years[1]},
            "preferred_years": None if pref is None else {"min": pref[0], "max": pref[1]},
            "no_experience_required": noexp, "not_applicant_years": list(notapp), "targeted": targeted,
        },
        "kinds": sorted(set(kinds) | {"long" if len(lines) >= 12 else "short"}),
    }
    if details:
        out["search_details"] = details
    return out


# ============================================================== dev

DEV_ABOUT = [
    "About us: Example Brightfield Group builds tools for small and mid-sized organisations.",
    "We are a hybrid team with offices in two cities and a strong culture of written communication.",
    "Benefits include health coverage, paid time off, a learning budget and a retirement plan.",
    "We are an equal opportunity employer and welcome applicants from every background.",
    "Our interview process has three steps: a short call, a practical exercise and a team conversation.",
    "Questions about accommodations can be sent to the recruiting team at any stage.",
]


def dev_cases():
    c = []
    n = iter(range(1, 400))

    def i():
        return f"E{next(n):03d}"

    # --- intern titles with other people's seniority (targeted negatives)
    c.append(case(i(), "software", "Software Engineering Intern", [
        "Join our platform group for the summer.",
        "You will work alongside senior engineers on internal tooling.",
        "Requirements:", "- Coursework in Java or Python", "- Currently pursuing a bachelor's degree in computer science"],
        "intern", targeted="negative", kinds=["other_person", "internship"]))
    c.append(case(i(), "data", "Data Science Intern", [
        "Spend ten weeks with the analytics group.",
        "Pair with senior analysts who review every notebook you write.",
        "Skills: Python, SQL, pandas."],
        "intern", targeted="negative", kinds=["other_person", "internship"]))
    c.append(case(i(), "cybersecurity", "Cybersecurity Intern", [
        "Help the security operations team triage alerts.",
        "This role reports to the Director of Information Security.",
        "Familiarity with Linux and networking basics is required."],
        "intern", targeted="negative", kinds=["reports_to", "internship"]))
    c.append(case(i(), "accounting", "Accounting Intern", [
        "Support month-end close for our finance department.",
        "Senior managers here earn about $120,000 a year, and many started as interns.",
        "Must be a college junior or senior majoring in accounting.",
        "Excel and attention to detail required."],
        "intern", targeted="negative", kinds=["salary_other", "academic_standing", "internship", "multi_person"]))
    c.append(case(i(), "marketing", "Marketing Intern", [
        "Create social posts and help with campaign reporting.",
        "Lead a small project as an intern and present it to the marketing team in August.",
        "Interns may become full-time coordinators after graduation."],
        "intern", targeted="negative", kinds=["responsibility", "future_role", "internship"]))
    c.append(case(i(), "it_support", "IT Help Desk Intern", [
        "Answer tickets and image laptops for new staff.",
        "Learn from experienced technicians who have run our help desk for years.",
        "Prior internship experience preferred."],
        "intern", targeted="negative", kinds=["other_person", "internship"]))
    c.append(case(i(), "healthcare_admin", "Healthcare Administration Intern", [
        "Work with clinic managers on scheduling and patient intake.",
        "Assist senior citizens with appointment reminders by phone.",
        "Senior students are encouraged to apply."],
        "intern", targeted="negative", kinds=["other_person", "academic_standing", "internship"]))
    c.append(case(i(), "software", "Co-op Student, Software Development", [
        "A four-month co-op term on our web team.",
        "Your mentor is a principal engineer who will meet with you every week.",
        "JavaScript and React experience from school projects is helpful."],
        "intern", targeted="negative", kinds=["other_person", "internship"]))
    c.append(case(i(), "it_support", "Student Assistant, IT Services", [
        "Part-time student position in the campus technology office.",
        "Present findings to the senior leadership team at the end of each term.",
        "Must be enrolled at least half-time."],
        "intern", targeted="negative", kinds=["other_person", "internship"]))
    c.append(case(i(), "data", "Graduate Research Assistant, Analytics", [
        "A paid assistantship for students in the master's programme.",
        "You will support a faculty director and two senior researchers.",
        "R or Python required."],
        "intern", targeted="negative", kinds=["other_person", "internship"]))
    # --- apprenticeship
    c.append(case(i(), "software", "Software Developer Apprentice", [
        "A two-year apprenticeship with paid training.",
        "You will learn from senior developers in a structured programme.",
        "No prior professional experience required."],
        "apprentice", noexp=True, targeted="negative", kinds=["other_person", "no_experience"]))
    c.append(case(i(), "it_support", "IT Apprenticeship", [
        "Earn while you learn in our infrastructure team.",
        "Apprentices rotate through networking, service desk and security.",
        "No experience necessary."],
        "apprentice", noexp=True, kinds=["no_experience"]))
    # --- graduate programme / new grad
    c.append(case(i(), "data", "Graduate Analyst Programme", [
        "A two-year rotational programme for this year's graduates.",
        "Work alongside senior consultants on client projects.",
        "A bachelor's degree completed by June is required."],
        "new_grad", targeted="negative", kinds=["other_person"]))
    c.append(case(i(), "software", "New Grad Software Engineer", [
        "Start your career on our payments team.",
        "Our engineers have 10 years of experience on average, and they love to teach.",
        "Requirements:", "- A degree in computer science or a related field", "- Comfort with Git"],
        "new_grad", notapp=[10], targeted="negative", kinds=["other_years", "other_person"]))
    c.append(case(i(), "accounting", "Staff Accountant", [
        "Prepare journal entries and reconciliations.",
        "This role is ideal for recent graduates who want to sit for the CPA exam.",
        "Requires a bachelor's degree in accounting."],
        "new_grad", kinds=["title_not_level", "text_level"]))
    # --- entry
    c.append(case(i(), "customer_service", "Entry-Level Customer Service Representative", [
        "Help customers by phone and chat.",
        "Team leads review calls weekly and share coaching notes.",
        "No prior professional experience required."],
        "entry", noexp=True, targeted="negative", kinds=["other_person", "no_experience"]))
    c.append(case(i(), "marketing", "Associate Marketing Specialist", [
        "Coordinate email campaigns and track results.",
        "1-2 years of experience preferred.",
        "Present results to the senior leadership team each quarter."],
        "entry", pref=(1, 2), targeted="negative", kinds=["preferred_years", "other_person"]))
    c.append(case(i(), "it_support", "Help Desk Technician I", [
        "Resolve first-line tickets for 400 employees.",
        "Requires 1+ years of professional experience in a support role.",
        "Work with a manager who has 15 years of experience in IT operations."],
        "entry", years=(1, None), notapp=[15], targeted="negative", kinds=["required_years", "other_years"]))
    c.append(case(i(), "administrative", "Office Assistant", [
        "Greet visitors, sort mail and keep the supply room stocked.",
        "This is an entry-level position with on-the-job training.",
        "Founded 20 years ago, we serve families across the region."],
        "entry", notapp=[20], kinds=["text_level", "org_history"]))
    c.append(case(i(), "healthcare_admin", "Patient Access Representative", [
        "Register patients and verify insurance.",
        "We are hiring an entry-level representative for our busy outpatient clinic.",
        "Our company has 25 years of industry experience in healthcare services."],
        "entry", notapp=[25], kinds=["text_level", "org_history"]))
    # --- junior
    c.append(case(i(), "software", "Junior Developer", [
        "Junior developer reporting to a senior developer on the mobile team.",
        "Applicants must have 1 year of JavaScript experience.",
        "You will build features in React Native."],
        "junior", years=(1, None), targeted="negative", kinds=["reports_to", "required_years", "multi_person"]))
    c.append(case(i(), "data", "Junior Data Analyst", [
        "Build dashboards for the operations group.",
        "Our senior analysts earn $110,000; this junior role pays $62,000 to $70,000 a year.",
        "SQL and Excel required."],
        "junior", targeted="negative", kinds=["salary_other", "multi_person"]))
    c.append(case(i(), "cybersecurity", "Jr. Security Analyst", [
        "Monitor the SIEM and escalate incidents.",
        "Learn from professionals with 8+ years of experience in incident response.",
        "Security+ certification preferred."],
        "junior", notapp=[8], targeted="negative", kinds=["other_years", "other_person"]))
    # --- mid
    c.append(case(i(), "software", "Software Engineer II", [
        "Own services in our order pipeline.",
        "Requires 3+ years of professional software development experience.",
        "Mentor interns and review their pull requests."],
        "mid", years=(3, None), kinds=["required_years", "responsibility"]))
    c.append(case(i(), "data", "Data Engineer", [
        "Maintain our batch and streaming pipelines.",
        "This is a mid-level role on a team of six engineers.",
        "3-5 years of experience with Python and SQL."],
        "mid", years=(3, 5), kinds=["text_level", "required_years"]))
    c.append(case(i(), "accounting", "Mid-Level Accountant", [
        "Lead reconciliations for three entities.",
        "Minimum 4 years of relevant experience.",
        "Report to the Accounting Manager."],
        "mid", years=(4, None), kinds=["required_years", "reports_to"]))
    # --- senior (targeted positives)
    c.append(case(i(), "software", "Senior Software Engineer", [
        "Design and build our core APIs.",
        "Mentor junior engineers and new hires.",
        "Requirements:", "- 6+ years of professional software development experience", "- Strong Go or Java skills"],
        "senior", years=(6, None), targeted="positive", kinds=["genuine_senior", "required_years", "responsibility"]))
    c.append(case(i(), "data", "Sr. Data Analyst", [
        "Own reporting for the finance organisation.",
        "Work alongside junior analysts and an intern.",
        "Minimum 5 years of relevant experience."],
        "senior", years=(5, None), targeted="positive", kinds=["genuine_senior", "required_years", "multi_person"]))
    c.append(case(i(), "cybersecurity", "Security Engineer", [
        "We are hiring a senior security engineer to lead our cloud hardening work.",
        "Requires 7+ years of experience in information security.",
        "AWS and Terraform required."],
        "senior", years=(7, None), targeted="positive", kinds=["genuine_senior", "text_level", "required_years"]))
    c.append(case(i(), "accounting", "Senior Accountant", [
        "Prepare consolidated statements.",
        "Reports to the Controller.",
        "Requires 5+ years of accounting experience; CPA preferred."],
        "senior", years=(5, None), targeted="positive", kinds=["genuine_senior", "reports_to", "required_years"]))
    c.append(case(i(), "healthcare_admin", "Senior Medical Billing Specialist", [
        "Resolve complex claims and train new billers.",
        "3+ years of medical billing experience required."],
        "senior", years=(3, None), targeted="positive", kinds=["genuine_senior", "required_years"]))
    # --- staff / principal / lead
    c.append(case(i(), "software", "Staff Software Engineer", [
        "Set technical direction for the platform group.",
        "Requires 10+ years of software engineering experience."],
        "staff", years=(10, None), targeted="positive", kinds=["genuine_senior", "required_years"]))
    c.append(case(i(), "data", "Principal Data Scientist", [
        "Lead modelling strategy across product lines.",
        "8+ years of experience in applied statistics or machine learning."],
        "staff", years=(8, None), targeted="positive", kinds=["genuine_senior", "required_years"]))
    c.append(case(i(), "it_support", "Lead IT Support Technician", [
        "Lead a team of four technicians and own escalations.",
        "Requires 5+ years of IT support experience."],
        "lead", years=(5, None), targeted="positive", kinds=["genuine_senior", "required_years"]))
    c.append(case(i(), "customer_service", "Team Lead, Customer Support", [
        "Coach a team of eight agents and manage the schedule.",
        "2+ years of customer support experience required."],
        "lead", years=(2, None), targeted="positive", kinds=["genuine_senior", "required_years"]))
    # --- manager / director
    c.append(case(i(), "software", "Engineering Manager", [
        "Manage a team of eight engineers.",
        "Requires 8+ years of software experience, including 2 years managing people."],
        "manager", years=(8, None), targeted="positive", kinds=["management", "required_years"]))
    c.append(case(i(), "accounting", "Accounting Manager", [
        "Oversee the general ledger team of five.",
        "Minimum 7 years of accounting experience."],
        "manager", years=(7, None), targeted="positive", kinds=["management", "required_years"]))
    c.append(case(i(), "administrative", "Office Manager", [
        "Manage front-desk staff, vendors and the office budget.",
        "3+ years of office administration experience required."],
        "manager", years=(3, None), targeted="positive", kinds=["management", "required_years"]))
    c.append(case(i(), "marketing", "Director of Marketing", [
        "Own brand, demand generation and the marketing budget.",
        "Requires 10+ years of marketing experience, including team leadership."],
        "director", years=(10, None), targeted="positive", kinds=["management", "required_years"]))
    c.append(case(i(), "management", "VP of Operations", [
        "Lead operations across four distribution centres.",
        "15+ years of operations experience required."],
        "director", years=(15, None), targeted="positive", kinds=["management", "required_years"]))
    c.append(case(i(), "customer_service", "Head of Customer Support", [
        "Build and lead a support organisation of 40 agents.",
        "Requires 8+ years in customer support, with 3 years in management."],
        "director", years=(8, None), targeted="positive", kinds=["management", "required_years"]))
    # --- no level in title; other people only (expected null, targeted negatives)
    c.append(case(i(), "software", "Backend Developer", [
        "Build APIs for our scheduling product.",
        "You will work alongside senior engineers and a staff architect.",
        "Requires 2+ years of professional experience with Python."],
        None, years=(2, None), targeted="negative", kinds=["other_person", "required_years"]))
    c.append(case(i(), "data", "Business Intelligence Analyst", [
        "Turn data into weekly reports.",
        "This role reports to the Director of Analytics.",
        "SQL and Power BI required."],
        None, targeted="negative", kinds=["reports_to"]))
    c.append(case(i(), "cybersecurity", "SOC Analyst", [
        "Investigate alerts across our customer environments.",
        "Learn from experienced developers and responders in weekly reviews.",
        "Applicants must have 2 years of SOC experience."],
        None, years=(2, None), targeted="negative", kinds=["other_person", "required_years"]))
    c.append(case(i(), "marketing", "Marketing Coordinator", [
        "Coordinate events and email campaigns.",
        "Senior managers here earn about $120,000, and coordinators grow into those roles.",
        "1-2 years of marketing experience preferred."],
        None, pref=(1, 2), targeted="negative", kinds=["salary_other", "future_role", "preferred_years"]))
    c.append(case(i(), "healthcare_admin", "Medical Office Coordinator", [
        "Schedule appointments and manage referrals.",
        "Assist senior citizens with appointment reminders and transport requests.",
        "Requires 2+ years of medical office experience."],
        None, years=(2, None), targeted="negative", kinds=["other_person", "required_years"]))
    c.append(case(i(), "customer_service", "Customer Support Agent", [
        "Answer questions by chat and email.",
        "Team leads and senior agents are available on every shift.",
        "No prior professional experience required."],
        None, noexp=True, targeted="negative", kinds=["other_person", "no_experience"]))
    c.append(case(i(), "administrative", "Administrative Assistant", [
        "Support a busy office of 25 people.",
        "Report to the Director of Operations and support two senior managers.",
        "Requirements:", "- 2+ years of administrative experience", "- Microsoft Office"],
        None, years=(2, None), targeted="negative", kinds=["reports_to", "other_person", "required_years"]))
    c.append(case(i(), "it_support", "IT Support Specialist", [
        "Keep our laptops, printers and accounts running.",
        "Interns may become full-time technicians after graduation, and technicians can grow into senior roles.",
        "Requires 1+ years of IT support experience."],
        None, years=(1, None), targeted="negative", kinds=["future_role", "required_years"]))
    c.append(case(i(), "accounting", "Accounts Payable Specialist", [
        "Process invoices and vendor payments.",
        "Lead a small project to clean up vendor records.",
        "3-5 years of experience in accounts payable."],
        None, years=(3, 5), targeted="negative", kinds=["responsibility", "required_years"]))
    c.append(case(i(), "data", "Data Analyst", [
        "Help the analytics team clean data and build reports.",
        "Our senior engineers earn $140,000 a year and mentor every analyst.",
        "Excel and SQL required."],
        None, targeted="negative", kinds=["salary_other", "other_person"]))
    c.append(case(i(), "software", "Frontend Developer", [
        "Build accessible interfaces in React.",
        "Manage the component library and lead weekly design reviews.",
        "Requires 3+ years of frontend development experience."],
        None, years=(3, None), targeted="negative", kinds=["responsibility", "required_years"]))
    # --- titles that are not levels
    c.append(case(i(), "management", "Product Manager", [
        "Own the roadmap for our mobile app.",
        "Requires 4+ years of product management experience."],
        None, years=(4, None), kinds=["title_not_level", "required_years"]))
    c.append(case(i(), "management", "Project Manager", [
        "Run delivery for client implementations.",
        "PMP preferred; 3+ years of project management experience required."],
        None, years=(3, None), kinds=["title_not_level", "required_years"]))
    c.append(case(i(), "healthcare_admin", "Senior Care Coordinator", [
        "Coordinate services for older adults in our senior care programme.",
        "Requires 2+ years of care coordination experience."],
        None, years=(2, None), targeted="negative", kinds=["title_not_level", "required_years"]))
    c.append(case(i(), "marketing", "Lead Generation Specialist", [
        "Build prospect lists and run outbound email sequences.",
        "1+ years of sales or marketing experience required."],
        None, years=(1, None), targeted="negative", kinds=["title_not_level", "required_years"]))
    c.append(case(i(), "administrative", "Executive Assistant", [
        "Support the CEO and the executive team with travel and calendars.",
        "Requires 4+ years of executive support experience."],
        None, years=(4, None), targeted="negative", kinds=["title_not_level", "required_years"]))
    c.append(case(i(), "customer_service", "Account Manager", [
        "Keep a book of 60 client accounts happy and growing.",
        "2+ years of account management experience required."],
        None, years=(2, None), kinds=["title_not_level", "required_years"]))
    # --- years owned by other people or the organisation
    c.append(case(i(), "software", "Software Engineer", [
        "Build features for our logistics platform.",
        "The team brings 50 years of combined experience in logistics software.",
        "Requires 2+ years of professional experience."],
        None, years=(2, None), notapp=[50], kinds=["other_years", "required_years"]))
    c.append(case(i(), "data", "Data Analyst", [
        "Our analysts average 12 years of experience.",
        "You need 2+ years of SQL experience.",
        "Tableau is a plus."],
        None, years=(2, None), notapp=[12], kinds=["other_years", "required_years"]))
    c.append(case(i(), "accounting", "Financial Analyst", [
        "Build forecasts and variance reports.",
        "Our company has 25 years of industry experience in manufacturing finance.",
        "Excel modelling required."],
        None, notapp=[25], kinds=["org_history"]))
    c.append(case(i(), "marketing", "Content Marketing Specialist", [
        "Write blog posts, guides and newsletters.",
        "Founded 20 years ago, we publish resources for small business owners.",
        "Strong writing samples required."],
        None, notapp=[20], kinds=["org_history"]))
    c.append(case(i(), "cybersecurity", "Security Analyst", [
        "Review vulnerability scans and track remediation.",
        "Work with a manager who has 15 years of experience in security operations.",
        "Splunk experience required."],
        None, notapp=[15], kinds=["other_years"]))
    c.append(case(i(), "it_support", "Help Desk Technician", [
        "Support staff across three offices.",
        "Learn from professionals with 8+ years of experience in enterprise IT.",
        "No experience necessary; we provide full training."],
        None, noexp=True, notapp=[8], kinds=["other_years", "no_experience"]))
    c.append(case(i(), "customer_service", "Customer Service Representative", [
        "Help customers track orders and returns.",
        "Our engineers have 10 years of experience building the tools you will use.",
        "Friendly phone manner required."],
        None, notapp=[10], kinds=["other_years"]))
    c.append(case(i(), "healthcare_admin", "Health Information Specialist", [
        "Maintain patient records and release information.",
        "After two years, specialists may apply for supervisor roles.",
        "RHIT preferred."],
        None, kinds=["future_role"]))
    # --- required versus preferred years
    c.append(case(i(), "software", "Software Engineer", [
        "Applicants must have 3 years of Python experience.",
        "Experience with Docker is a plus."],
        None, years=(3, None), kinds=["required_years"]))
    c.append(case(i(), "data", "Business Intelligence Analyst", [
        "Build Power BI dashboards.",
        "Nice to have: 2+ years with Tableau."],
        None, pref=(2, None), kinds=["preferred_years"]))
    c.append(case(i(), "cybersecurity", "Cybersecurity Engineer", [
        "Harden our cloud accounts.",
        "Requirements:", "- 4+ years in security engineering", "Preferred:", "- 2 years of AWS experience"],
        None, years=(4, None), pref=(2, None), kinds=["required_years", "preferred_years"]))
    c.append(case(i(), "it_support", "Systems Administrator", [
        "Manage Windows servers and Active Directory.",
        "Minimum 3 years of systems administration experience.",
        "5 years of experience is preferred."],
        None, years=(3, None), pref=(5, None), kinds=["required_years", "preferred_years"]))
    c.append(case(i(), "accounting", "Accountant", [
        "Handle reconciliations and month-end close.",
        "Currently pursuing a bachelor's degree in accounting, or recently graduated.",
        "Prior internship experience preferred."],
        None, kinds=["no_years"]))
    c.append(case(i(), "marketing", "Digital Marketing Analyst", [
        "Analyse campaign data across channels.",
        "Bachelor's degree or 4 years of equivalent experience.",
        "Google Analytics required."],
        None, kinds=["alternative"]))
    c.append(case(i(), "administrative", "Receptionist", [
        "Answer phones and welcome visitors.",
        "No prior professional experience required."],
        None, noexp=True, kinds=["no_experience"]))
    c.append(case(i(), "healthcare_admin", "Patient Scheduler", [
        "Schedule visits for six providers.",
        "Requires 2+ years of professional experience in a medical office.",
        "Bilingual English and Spanish is a plus."],
        None, years=(2, None), kinds=["required_years"]))
    # --- conflicts
    c.append(case(i(), "data", "Senior Data Analyst", [
        "This is an entry-level role on our reporting team.",
        "SQL required."],
        "senior", conflict=True, targeted="positive", kinds=["conflict"]))
    c.append(case(i(), "software", "Junior Developer", [
        "Build internal tools.",
        "Requires 6+ years of professional software experience."],
        "junior", conflict=True, years=(6, None), kinds=["conflict", "required_years"]))
    c.append(case(i(), "marketing", "Marketing Intern", [
        "Support campaign planning.",
        "Requires 3+ years of marketing experience."],
        "intern", conflict=True, years=(3, None), kinds=["conflict", "required_years", "internship"]))
    # --- text-only level statements
    c.append(case(i(), "customer_service", "Client Support Specialist", [
        "This role is ideal for recent graduates who enjoy helping people.",
        "Our support managers will train you for two weeks."],
        "new_grad", targeted="negative", kinds=["text_level", "other_person"]))
    c.append(case(i(), "software", "Platform Engineer", [
        "As a senior engineer, you will own our Kubernetes platform.",
        "Requires 6+ years of infrastructure experience."],
        "senior", years=(6, None), targeted="positive", kinds=["text_level", "genuine_senior", "required_years"]))
    c.append(case(i(), "accounting", "Payroll Specialist", [
        "Run biweekly payroll for 300 employees.",
        "This is a mid-level position reporting to the Payroll Manager.",
        "3+ years of payroll experience required."],
        "mid", years=(3, None), kinds=["text_level", "reports_to", "required_years"]))
    c.append(case(i(), "it_support", "Desktop Support Technician", [
        "This 12-week internship runs from June to August.",
        "You will shadow senior technicians in our service centre."],
        "intern", targeted="negative", kinds=["text_level", "internship", "other_person"]))
    # --- ambiguous (scored apart)
    c.append(case(i(), "data", "Data Analyst", [
        "Junior or senior candidates will be considered; the level depends on experience.",
        "SQL required."],
        None, clear=False, kinds=["ambiguous"]))
    c.append(case(i(), "software", "Software Developer (Mid/Senior)", [
        "Build web services in C#.",
        "Level and pay depend on experience."],
        None, clear=False, kinds=["ambiguous"]))
    c.append(case(i(), "data", "Analyst (Entry or Mid-Level)", [
        "Support pricing analysis; the level will be set at offer.",
        "Excel required."],
        None, clear=False, kinds=["ambiguous"]))
    # --- long postings
    c.append(case(i(), "software", "Senior Backend Engineer", DEV_ABOUT + [
        "The role:", "You will design services, review code and mentor junior engineers.",
        "Our engineers have 10 years of experience on average.",
        "Requirements:", "- 5+ years of backend development experience", "- PostgreSQL",
        "Preferred:", "- 2 years of Kafka experience"],
        "senior", years=(5, None), pref=(2, None), notapp=[10], targeted="positive",
        kinds=["genuine_senior", "required_years", "preferred_years", "other_years"]))
    c.append(case(i(), "data", "Data Analyst Intern", DEV_ABOUT + [
        "The internship:", "Work with SQL and Python and learn from experienced mentors.",
        "Our senior engineers earn $145,000 a year and run weekly lunch-and-learns for interns.",
        "Founded 20 years ago, we now serve 3,000 customers.",
        "Requirements:", "- Currently pursuing a bachelor's degree", "- Coursework in statistics"],
        "intern", notapp=[20], targeted="negative",
        kinds=["salary_other", "other_person", "org_history", "internship"]))
    c.append(case(i(), "healthcare_admin", "Billing Manager", DEV_ABOUT + [
        "You will manage a team of six billers and report to the Director of Revenue Cycle.",
        "The team brings 50 years of combined experience in medical billing.",
        "Requirements:", "- 6+ years of medical billing experience", "- 2 years supervising staff"],
        "manager", years=(6, None), notapp=[50], targeted="positive",
        kinds=["management", "required_years", "other_years", "reports_to"]))
    c.append(case(i(), "customer_service", "Customer Service Representative", DEV_ABOUT + [
        "The job:", "Help customers by phone, email and chat.",
        "Team leads and senior agents review difficult calls with you.",
        "Our company has 25 years of industry experience in home services.",
        "No prior professional experience required."],
        None, noexp=True, notapp=[25], targeted="negative", kinds=["other_person", "org_history", "no_experience"]))
    c.append(case(i(), "cybersecurity", "Cybersecurity Analyst", DEV_ABOUT + [
        "What you will do:", "Investigate alerts and improve detection rules.",
        "Learn from professionals with 8+ years of experience in threat hunting.",
        "Requirements:", "- 2+ years of SOC or incident response experience", "- Security+",
        "Preferred:", "- 1 year of cloud security experience"],
        None, years=(2, None), pref=(1, None), notapp=[8], targeted="negative",
        kinds=["other_years", "required_years", "preferred_years"]))
    c.append(case(i(), "administrative", "Administrative Coordinator", DEV_ABOUT + [
        "The role:", "Keep calendars, travel and supplies in order for a team of 30.",
        "This role reports to the Director of Finance.",
        "Requirements:", "- 1-3 years of administrative experience", "- Excel"],
        None, years=(1, 3), targeted="negative", kinds=["reports_to", "required_years"]))
    c.append(case(i(), "management", "Operations Manager", DEV_ABOUT + [
        "The role:", "Manage warehouse supervisors and daily operations.",
        "Requirements:", "- 7+ years of operations experience", "- 3 years leading teams"],
        "manager", years=(7, None), targeted="positive", kinds=["management", "required_years"]))
    c.append(case(i(), "software", "Software Engineering Intern", DEV_ABOUT + [
        "About the internship:", "Ship a feature with your team and present it at demo day.",
        "Lead a small project as an intern, with a senior engineer as your mentor.",
        "Interns may become full-time engineers after graduation.",
        "Requirements:", "- Must be a college junior or senior", "- Java or Python"],
        "intern", targeted="negative", kinds=["responsibility", "future_role", "academic_standing", "internship"]))
    # --- more short variety across areas
    c.append(case(i(), "marketing", "Marketing Manager", [
        "Manage two coordinators and our campaign calendar.",
        "Requires 5+ years of marketing experience."],
        "manager", years=(5, None), targeted="positive", kinds=["management", "required_years"]))
    c.append(case(i(), "it_support", "IT Manager", [
        "Lead the IT team of five and own the infrastructure budget.",
        "Minimum 8 years of IT experience, with 3 years in management."],
        "manager", years=(8, None), targeted="positive", kinds=["management", "required_years"]))
    c.append(case(i(), "cybersecurity", "Chief Information Security Officer", [
        "Own the security programme and report to the board.",
        "15+ years of security experience required."],
        "director", years=(15, None), targeted="positive", kinds=["management", "required_years"]))
    c.append(case(i(), "data", "Lead Data Engineer", [
        "Lead a team of four engineers building our lakehouse.",
        "Requires 7+ years of data engineering experience."],
        "lead", years=(7, None), targeted="positive", kinds=["genuine_senior", "required_years"]))
    c.append(case(i(), "accounting", "Senior Financial Analyst", [
        "Own the annual budget model.",
        "Learn from our CFO, who has 20 years of experience in the industry.",
        "Requires 5+ years of FP&A experience."],
        "senior", years=(5, None), notapp=[20], targeted="positive", kinds=["genuine_senior", "required_years", "other_years"]))
    c.append(case(i(), "customer_service", "Customer Success Associate", [
        "Onboard new customers and answer product questions.",
        "Our customer success managers have 10 years of experience and will coach you.",
        "No experience necessary."],
        "entry", noexp=True, notapp=[10], targeted="negative", kinds=["other_years", "no_experience"]))
    c.append(case(i(), "administrative", "Administrative Assistant II", [
        "Support the legal department.",
        "Requires 3+ years of administrative experience."],
        "mid", years=(3, None), kinds=["required_years"]))
    c.append(case(i(), "healthcare_admin", "Medical Receptionist", [
        "Check in patients and answer phones.",
        "Requires 1 year of professional experience in a medical office."],
        None, years=(1, None), kinds=["required_years"]))
    c.append(case(i(), "software", "Software Engineer III", [
        "Lead design of new services.",
        "Requires 5+ years of software development experience."],
        "senior", years=(5, None), targeted="positive", kinds=["genuine_senior", "required_years"]))
    c.append(case(i(), "data", "Data Analyst", [
        "Requires 2+ years of professional experience.",
        "Work with a manager who has 15 years of experience and two senior analysts."],
        None, years=(2, None), notapp=[15], targeted="negative", kinds=["required_years", "other_years", "other_person"]))
    c.append(case(i(), "it_support", "Network Technician", [
        "Install and troubleshoot network equipment.",
        "2 to 4 years of networking experience required.",
        "Our company has 25 years of industry experience in telecom."],
        None, years=(2, 4), notapp=[25], kinds=["required_years", "org_history"]))
    c.append(case(i(), "marketing", "Social Media Manager", [
        "Plan and post content across our channels.",
        "2+ years of social media experience required."],
        None, years=(2, None), kinds=["title_not_level", "required_years"]))
    c.append(case(i(), "management", "General Manager", [
        "Run a 40-seat restaurant and manage a staff of 25.",
        "Requires 5+ years of restaurant management experience."],
        "manager", years=(5, None), targeted="positive", kinds=["management", "required_years"]))
    c.append(case(i(), "accounting", "Junior Accountant", [
        "Post journal entries and reconcile bank accounts.",
        "Report to a senior accountant and the Controller.",
        "1+ years of accounting experience preferred."],
        "junior", pref=(1, None), targeted="negative", kinds=["reports_to", "preferred_years"]))
    c.append(case(i(), "cybersecurity", "Associate Security Analyst", [
        "Triage phishing reports.",
        "Work alongside senior engineers on the incident response team.",
        "No prior professional experience required."],
        "entry", noexp=True, targeted="negative", kinds=["other_person", "no_experience"]))
    c.append(case(i(), "healthcare_admin", "Clinic Manager", [
        "Manage front-office staff and clinic operations.",
        "Requires 5+ years of healthcare administration experience."],
        "manager", years=(5, None), targeted="positive", kinds=["management", "required_years"]))
    c.append(case(i(), "software", "Software Engineer", [
        "Build our billing services.",
        "Requirements:", "- 3+ years of experience with Java", "- SQL"],
        None, years=(3, None), kinds=["required_years"]))
    c.append(case(i(), "data", "Data Scientist", [
        "Build forecasting models.",
        "Requires 4+ years of professional experience in data science.",
        "Present to the senior leadership team monthly."],
        None, years=(4, None), targeted="negative", kinds=["required_years", "other_person"]))
    c.append(case(i(), "customer_service", "Call Center Supervisor", [
        "Supervise a shift of 15 agents.",
        "Requires 3+ years of call center experience, including 1 year as a team lead."],
        None, years=(3, None), kinds=["required_years", "title_not_level"]))
    return c


# ============================================================== held-out

HELD_ABOUT = [
    "Who we are: Example Larkspur Collective is a cooperative of regional service businesses.",
    "Our staff work from a central hub and several satellite sites.",
    "Perks: medical and dental cover, a transit allowance and two volunteering days a year.",
    "We hire on merit and encourage people of all backgrounds to apply.",
    "Expect a phone screen, a skills conversation and a meeting with the hiring panel.",
    "Tell us if you need any adjustments during the process.",
]


def heldout_cases():
    c = []
    n = iter(range(1, 400))

    def i():
        return f"F{next(n):03d}"

    # --- intern / student / co-op with other people (targeted negatives)
    c.append(case(i(), "software", "Summer Intern, Web Engineering", [
        "Shadow the senior members of the web team during your first weeks.",
        "Some exposure to HTML, CSS and JavaScript from class or personal projects."],
        "intern", targeted="negative", kinds=["other_person", "internship"]))
    c.append(case(i(), "data", "Analytics Internship", [
        "A paid placement in our insights unit.",
        "Seasoned practitioners mentor every placement student.",
        "You should know some SQL."],
        "intern", targeted="negative", kinds=["other_person", "internship"]))
    c.append(case(i(), "cybersecurity", "Security Operations Intern", [
        "You will report directly to our VP of Security.",
        "Basic scripting in Python or PowerShell."],
        "intern", targeted="negative", kinds=["reports_to", "internship"]))
    c.append(case(i(), "accounting", "Audit Intern", [
        "Join engagement teams during busy season.",
        "Open to rising seniors and juniors in an accredited accounting programme.",
        "For context, our principal consultants bill $200 an hour."],
        "intern", targeted="negative", kinds=["academic_standing", "salary_other", "internship"]))
    c.append(case(i(), "marketing", "Brand Marketing Intern", [
        "Draft copy and help organise launch events.",
        "Strong performers can be considered for a permanent senior position later on.",
        "Canva or Adobe Express skills are useful."],
        "intern", targeted="negative", kinds=["future_role", "internship"]))
    c.append(case(i(), "it_support", "Technical Support Intern", [
        "Set up equipment and answer walk-up questions.",
        "Your supervisor has spent 18 years in enterprise support and will check in daily.",
        "Previous internships are a bonus."],
        "intern", notapp=[18], targeted="negative", kinds=["other_years", "internship"]))
    c.append(case(i(), "healthcare_admin", "Hospital Administration Intern", [
        "Rotate through admissions, billing and quality.",
        "Help senior patients complete registration forms.",
        "Final-year students and those in their senior year of college may apply."],
        "intern", targeted="negative", kinds=["other_person", "academic_standing", "internship"]))
    c.append(case(i(), "data", "Co-op, Data Engineering", [
        "An eight-month co-op on our pipelines team.",
        "You will sit with our lead engineer and the head of data.",
        "Python coursework expected."],
        "intern", targeted="negative", kinds=["other_person", "internship"]))
    c.append(case(i(), "administrative", "Student Worker, Front Office", [
        "Flexible hours for enrolled students.",
        "You will brief executives and directors on visitor numbers each month.",
        "Friendly and organised."],
        "intern", targeted="negative", kinds=["other_person", "internship"]))
    c.append(case(i(), "software", "Graduate Teaching Assistant, Computing", [
        "Support lab sessions for first-year programming.",
        "Work under a senior lecturer and the programme director.",
        "Enrolled in a graduate degree in computing."],
        "intern", targeted="negative", kinds=["other_person", "internship"]))
    # --- apprenticeship
    c.append(case(i(), "cybersecurity", "Cyber Apprentice", [
        "An 18-month apprenticeship with a recognised qualification.",
        "Senior analysts guide apprentices through real investigations.",
        "No experience necessary; full training provided."],
        "apprentice", noexp=True, targeted="negative", kinds=["other_person", "no_experience"]))
    c.append(case(i(), "accounting", "Finance Apprenticeship", [
        "Study towards an accounting qualification while you work.",
        "Apprentices spend one day a week at college."],
        "apprentice", kinds=["short"]))
    # --- graduate / new grad
    c.append(case(i(), "software", "Graduate Software Engineer", [
        "Our graduate intake starts in September.",
        "Senior engineers run a ten-week bootcamp for every new joiner.",
        "A computing degree awarded this year or last year."],
        "new_grad", targeted="negative", kinds=["other_person"]))
    c.append(case(i(), "data", "New Graduate Data Analyst", [
        "Designed for new grads who finished their degree within the last year.",
        "You'll shadow analysts with 9+ years of experience.",
        "Excel and some SQL."],
        "new_grad", notapp=[9], targeted="negative", kinds=["other_years", "text_level"]))
    c.append(case(i(), "marketing", "Marketing Executive", [
        "A first role for people who recently finished their degree; ideal for new graduates.",
        "Help plan campaigns with our brand team."],
        "new_grad", kinds=["text_level", "title_not_level"]))
    # --- entry
    c.append(case(i(), "customer_service", "Customer Care Advisor - Entry Level", [
        "Answer customer calls about billing.",
        "Our floor supervisors and senior advisors are there on every shift.",
        "No experience necessary; full training provided."],
        "entry", noexp=True, targeted="negative", kinds=["other_person", "no_experience"]))
    c.append(case(i(), "data", "Associate Data Analyst", [
        "Maintain weekly KPI reports.",
        "Ideally you have 1 year of experience with Power BI.",
        "You will brief executives and directors on the results."],
        "entry", pref=(1, None), targeted="negative", kinds=["preferred_years", "other_person"]))
    c.append(case(i(), "it_support", "Service Desk Analyst I", [
        "Handle first-line calls and tickets.",
        "Candidates need 1 or more years of experience in a customer-facing technical role.",
        "Your mentor has spent 18 years in IT service management."],
        "entry", years=(1, None), notapp=[18], targeted="negative", kinds=["required_years", "other_years"]))
    c.append(case(i(), "administrative", "Office Administrator", [
        "Keep the office running smoothly for 20 staff.",
        "We welcome applicants at the start of their careers; the role is entry level.",
        "We have been serving clients for over 30 years."],
        "entry", notapp=[30], kinds=["text_level", "org_history"]))
    c.append(case(i(), "healthcare_admin", "Front Desk Coordinator", [
        "Greet patients and manage the waiting room.",
        "The coordinator position is an entry level opening in our family practice.",
        "Established in 2004, the practice has 22 years of history in the community."],
        "entry", notapp=[22], kinds=["text_level", "org_history"]))
    # --- junior
    c.append(case(i(), "software", "Jr. Web Developer", [
        "You'll be the junior member of a three-person team led by our tech lead.",
        "You should bring at least 1 year of hands-on experience with PHP."],
        "junior", years=(1, None), targeted="negative", kinds=["other_person", "required_years"]))
    c.append(case(i(), "marketing", "Junior Copywriter", [
        "Write product pages and emails.",
        "Our creative director earns over $150,000, and our juniors learn from her daily.",
        "A portfolio of writing samples."],
        "junior", targeted="negative", kinds=["salary_other", "other_person"]))
    c.append(case(i(), "cybersecurity", "Junior Penetration Tester", [
        "Run scoped tests under supervision.",
        "Collectively, our testers hold more than 40 years of experience.",
        "OSCP or equivalent study is welcome."],
        "junior", notapp=[40], targeted="negative", kinds=["other_years"]))
    # --- mid
    c.append(case(i(), "data", "Data Analyst II", [
        "Own analytics for two product lines.",
        "Candidates need 3 or more years of experience in analytics.",
        "Coach interns on SQL style."],
        "mid", years=(3, None), kinds=["required_years", "responsibility"]))
    c.append(case(i(), "software", "Backend Engineer", [
        "We are hiring at the mid level for this opening.",
        "You should bring at least 3 years of hands-on experience with Node.js."],
        "mid", years=(3, None), kinds=["text_level", "required_years"]))
    c.append(case(i(), "cybersecurity", "Mid-Level SOC Analyst", [
        "Investigate escalated alerts.",
        "Required: 3+ years of experience in a security operations centre.",
        "You will report directly to our Head of Detection."],
        "mid", years=(3, None), kinds=["required_years", "reports_to"]))
    # --- senior positives
    c.append(case(i(), "software", "Sr. Backend Developer", [
        "Own the reliability of our order services.",
        "Work alongside junior developers and support their growth.",
        "Required: 6+ years of experience building backend systems."],
        "senior", years=(6, None), targeted="positive", kinds=["genuine_senior", "required_years", "multi_person"]))
    c.append(case(i(), "it_support", "Senior Systems Administrator", [
        "Run our Linux estate and on-call rota.",
        "Candidates need 6 or more years of experience in systems administration."],
        "senior", years=(6, None), targeted="positive", kinds=["genuine_senior", "required_years"]))
    c.append(case(i(), "marketing", "Campaign Strategist", [
        "This is a senior position with ownership of our paid media budget.",
        "Required: 7+ years of experience in performance marketing."],
        "senior", years=(7, None), targeted="positive", kinds=["genuine_senior", "text_level", "required_years"]))
    c.append(case(i(), "customer_service", "Senior Support Engineer", [
        "Handle the hardest technical tickets and write runbooks.",
        "You will report directly to our VP of Customer Experience.",
        "Candidates need 5 or more years of experience in technical support."],
        "senior", years=(5, None), targeted="positive", kinds=["genuine_senior", "reports_to", "required_years"]))
    c.append(case(i(), "healthcare_admin", "Senior Revenue Cycle Analyst", [
        "Analyse denials and payer trends.",
        "Required: 5+ years of experience in revenue cycle analytics."],
        "senior", years=(5, None), targeted="positive", kinds=["genuine_senior", "required_years"]))
    # --- staff / principal / lead
    c.append(case(i(), "cybersecurity", "Principal Security Architect", [
        "Define security architecture standards for the group.",
        "Required: 12+ years of experience in security engineering."],
        "staff", years=(12, None), targeted="positive", kinds=["genuine_senior", "required_years"]))
    c.append(case(i(), "software", "Staff Engineer, Infrastructure", [
        "Shape our infrastructure roadmap across teams.",
        "Candidates need 10 or more years of experience in infrastructure."],
        "staff", years=(10, None), targeted="positive", kinds=["genuine_senior", "required_years"]))
    c.append(case(i(), "software", "Tech Lead, Mobile", [
        "Guide a squad of five mobile developers.",
        "Required: 7+ years of experience in mobile development."],
        "lead", years=(7, None), targeted="positive", kinds=["genuine_senior", "required_years"]))
    c.append(case(i(), "accounting", "Lead Accountant", [
        "Lead the close process and review the work of two accountants.",
        "Candidates need 6 or more years of experience in accounting."],
        "lead", years=(6, None), targeted="positive", kinds=["genuine_senior", "required_years"]))
    # --- manager / director
    c.append(case(i(), "data", "Manager, Data Engineering", [
        "Grow and manage a team of six data engineers.",
        "Required: 9+ years of experience in data engineering, including people management."],
        "manager", years=(9, None), targeted="positive", kinds=["management", "required_years"]))
    c.append(case(i(), "customer_service", "Customer Service Manager", [
        "Run a contact centre team of 25 advisors.",
        "Candidates need 5 or more years of experience in customer service leadership."],
        "manager", years=(5, None), targeted="positive", kinds=["management", "required_years"]))
    c.append(case(i(), "accounting", "Finance Manager", [
        "Own reporting and manage two analysts.",
        "Required: 7+ years of experience in finance."],
        "manager", years=(7, None), targeted="positive", kinds=["management", "required_years"]))
    c.append(case(i(), "it_support", "Director of IT", [
        "Lead technology strategy and a department of 15.",
        "Required: 12+ years of experience in IT, including 5 in leadership."],
        "director", years=(12, None), targeted="positive", kinds=["management", "required_years"]))
    c.append(case(i(), "healthcare_admin", "Executive Director, Community Clinic", [
        "Lead a nonprofit clinic network with a staff of 80.",
        "Candidates need 10 or more years of experience in healthcare leadership."],
        "director", years=(10, None), targeted="positive", kinds=["management", "required_years"]))
    c.append(case(i(), "software", "Chief Technology Officer", [
        "Lead engineering, security and IT for the company.",
        "Required: 15+ years of experience in software, including executive leadership."],
        "director", years=(15, None), targeted="positive", kinds=["management", "required_years"]))
    # --- no level in title; other people only (expected null)
    c.append(case(i(), "software", "Web Developer", [
        "Shadow the senior members of the web team before taking your own tickets.",
        "You should bring at least 2 years of hands-on experience with JavaScript."],
        None, years=(2, None), targeted="negative", kinds=["other_person", "required_years"]))
    c.append(case(i(), "data", "Reporting Analyst", [
        "You will report directly to our VP of Finance.",
        "Advanced Excel."],
        None, targeted="negative", kinds=["reports_to"]))
    c.append(case(i(), "cybersecurity", "Threat Intelligence Analyst", [
        "Seasoned practitioners mentor every new hire in our intelligence cell.",
        "Candidates need 2 or more years of experience in threat intelligence."],
        None, years=(2, None), targeted="negative", kinds=["other_person", "required_years"]))
    c.append(case(i(), "marketing", "Email Marketing Specialist", [
        "Build and test lifecycle emails.",
        "For context, our principal consultants bill $200 an hour, and specialists support them.",
        "A year of email marketing experience would be a plus."],
        None, pref=(1, None), targeted="negative", kinds=["salary_other", "preferred_years"]))
    c.append(case(i(), "healthcare_admin", "Patient Services Coordinator", [
        "Help senior patients schedule follow-up visits.",
        "Required: 2+ years of experience in patient services."],
        None, years=(2, None), targeted="negative", kinds=["other_person", "required_years"]))
    c.append(case(i(), "customer_service", "Customer Care Advisor", [
        "Our floor supervisors and senior advisors coach new joiners.",
        "No experience necessary; full training provided."],
        None, noexp=True, targeted="negative", kinds=["other_person", "no_experience"]))
    c.append(case(i(), "administrative", "Office Coordinator", [
        "You will brief executives and directors on the office calendar and support the senior management team.",
        "Required: 2+ years of experience in office coordination."],
        None, years=(2, None), targeted="negative", kinds=["other_person", "required_years"]))
    c.append(case(i(), "it_support", "Desktop Support Analyst", [
        "Strong performers can be considered for a permanent senior position later on.",
        "Candidates need 1 or more years of experience in desktop support."],
        None, years=(1, None), targeted="negative", kinds=["future_role", "required_years"]))
    c.append(case(i(), "accounting", "Billing Specialist", [
        "You will manage the front desk schedule and lead the weekly supply order.",
        "Required: 2+ years of experience in billing."],
        None, years=(2, None), targeted="negative", kinds=["responsibility", "required_years"]))
    c.append(case(i(), "data", "Insights Analyst", [
        "Our directors of analytics earn more than $180,000, and they review your work.",
        "Some SQL."],
        None, targeted="negative", kinds=["salary_other", "other_person"]))
    c.append(case(i(), "software", "Mobile Developer", [
        "You will manage releases and lead the weekly bug triage.",
        "Candidates need 3 or more years of experience in iOS development."],
        None, years=(3, None), targeted="negative", kinds=["responsibility", "required_years"]))
    # --- not levels
    c.append(case(i(), "management", "Program Manager, Partnerships", [
        "Run partner programmes end to end.",
        "Required: 4+ years of experience in partnerships."],
        None, years=(4, None), kinds=["title_not_level", "required_years"]))
    c.append(case(i(), "healthcare_admin", "Case Manager", [
        "Coordinate care plans for patients after discharge.",
        "Candidates need 2 or more years of experience in case management."],
        None, years=(2, None), kinds=["title_not_level", "required_years"]))
    c.append(case(i(), "healthcare_admin", "Senior Living Activities Coordinator", [
        "Plan activities for residents of our senior living community.",
        "Required: 1+ years of experience in activities coordination."],
        None, years=(1, None), targeted="negative", kinds=["title_not_level", "required_years"]))
    c.append(case(i(), "marketing", "Lead Generation Coordinator", [
        "Qualify inbound leads and keep the CRM tidy.",
        "Candidates need 1 or more years of experience in sales support."],
        None, years=(1, None), targeted="negative", kinds=["title_not_level", "required_years"]))
    c.append(case(i(), "accounting", "Staff Auditor", [
        "Test controls on client engagements.",
        "Required: 1+ years of experience in audit."],
        None, years=(1, None), kinds=["title_not_level", "required_years"]))
    c.append(case(i(), "management", "Property Manager", [
        "Manage leases and maintenance for 200 units.",
        "Candidates need 3 or more years of experience in property management."],
        None, years=(3, None), kinds=["title_not_level", "required_years"]))
    # --- years owned by others / organisation
    c.append(case(i(), "healthcare_admin", "Clinic Administrator", [
        "Our clinicians average 12 years in practice.",
        "Required: 3+ years of experience in clinic administration."],
        None, years=(3, None), notapp=[12], kinds=["other_years", "required_years"]))
    c.append(case(i(), "customer_service", "Contact Centre Advisor", [
        "We have been serving clients for over 30 years.",
        "Friendly and patient on the phone."],
        None, notapp=[30], kinds=["org_history"]))
    c.append(case(i(), "cybersecurity", "Incident Responder", [
        "Your mentor has spent 18 years in cybersecurity.",
        "Candidates need 2 or more years of experience in incident response."],
        None, years=(2, None), notapp=[18], kinds=["other_years", "required_years"]))
    c.append(case(i(), "accounting", "Tax Associate", [
        "Collectively, our accountants hold more than 40 years of experience.",
        "Prepare individual and business returns."],
        "entry", notapp=[40], kinds=["other_years"]))
    c.append(case(i(), "administrative", "Records Clerk", [
        "Established in 2004, the firm has 22 years of history.",
        "File, scan and index records."],
        None, notapp=[22], kinds=["org_history"]))
    c.append(case(i(), "data", "Research Analyst", [
        "You'll shadow analysts with 9+ years of experience.",
        "Excel and survey tools."],
        None, notapp=[9], kinds=["other_years"]))
    c.append(case(i(), "marketing", "Retail Marketing Coordinator", [
        "Our founders bring 20 years of retail experience; you bring at least 1 year of marketing experience.",
        "Organise in-store promotions."],
        None, years=(1, None), notapp=[20], kinds=["other_years", "required_years", "multi_person"]))
    c.append(case(i(), "it_support", "Field Technician", [
        "Within 3 years, many technicians move into team lead roles.",
        "Valid driving licence required."],
        None, targeted="negative", kinds=["future_role"]))
    # --- required versus preferred years
    c.append(case(i(), "software", "Python Developer", [
        "You should bring at least 2 years of hands-on experience with SQL.",
        "Django knowledge would be a plus."],
        None, years=(2, None), kinds=["required_years"]))
    c.append(case(i(), "cybersecurity", "Detection Engineer", [
        "Write detections for our SIEM.",
        "Ideally you have 3 years of experience with Splunk."],
        None, pref=(3, None), kinds=["preferred_years"]))
    c.append(case(i(), "it_support", "Network Administrator", [
        "Candidates need 4 or more years of experience in network administration.",
        "A year of firewall experience would be a plus."],
        None, years=(4, None), pref=(1, None), kinds=["required_years", "preferred_years"]))
    c.append(case(i(), "data", "Machine Learning Engineer", [
        "Required: 5+ years of experience in machine learning.",
        "Desired: 2 years of experience with MLOps tooling."],
        None, years=(5, None), pref=(2, None), kinds=["required_years", "preferred_years"]))
    c.append(case(i(), "software", "Application Developer", [
        "You are enrolled in a bachelor's programme in computer science.",
        "Previous internships are a bonus."],
        None, kinds=["no_years"]))
    c.append(case(i(), "it_support", "Cloud Support Engineer", [
        "A degree in IT, or 3 years of comparable work experience.",
        "AWS basics."],
        None, kinds=["alternative"]))
    c.append(case(i(), "customer_service", "Customer Care Advisor", [
        "No experience necessary; full training provided."],
        None, noexp=True, kinds=["no_experience"]))
    c.append(case(i(), "healthcare_admin", "Medical Billing Coordinator", [
        "2 to 4 years of experience in medical billing.",
        "Familiarity with Epic is a plus."],
        None, years=(2, 4), kinds=["required_years"]))
    c.append(case(i(), "accounting", "Bookkeeper", [
        "Experience: 1 year minimum in bookkeeping.",
        "QuickBooks."],
        None, years=(1, None), kinds=["required_years"]))
    # --- conflicts
    c.append(case(i(), "it_support", "Entry-Level IT Technician", [
        "Minimum 4 years of experience in IT support.",
        "Install and repair hardware."],
        "entry", conflict=True, years=(4, None), kinds=["conflict", "required_years"]))
    c.append(case(i(), "accounting", "Lead Accountant, Payables", [
        "This is an entry-level opportunity for someone new to accounting.",
        "Process invoices."],
        "lead", conflict=True, targeted="positive", kinds=["conflict"]))
    c.append(case(i(), "data", "Analytics Intern", [
        "Required: 4+ years of experience in data analysis."],
        "intern", conflict=True, years=(4, None), kinds=["conflict", "required_years", "internship"]))
    # --- text-only level statements
    c.append(case(i(), "software", "Site Reliability Engineer", [
        "As a senior SRE, you will lead incident reviews.",
        "Required: 6+ years of experience in operations or SRE."],
        "senior", years=(6, None), targeted="positive", kinds=["text_level", "genuine_senior", "required_years"]))
    c.append(case(i(), "customer_service", "Support Representative", [
        "Designed for new grads who want to start in customer-facing work.",
        "Our floor supervisors will train you."],
        "new_grad", targeted="negative", kinds=["text_level", "other_person"]))
    c.append(case(i(), "data", "Operations Analyst", [
        "The placement is a paid summer internship in our operations unit.",
        "You'll shadow analysts with 9+ years of experience."],
        "intern", notapp=[9], targeted="negative", kinds=["text_level", "internship", "other_years"]))
    c.append(case(i(), "accounting", "Accounts Receivable Analyst", [
        "We are hiring at the mid level for this opening on our receivables team.",
        "Candidates need 3 or more years of experience in receivables."],
        "mid", years=(3, None), kinds=["text_level", "required_years"]))
    # --- ambiguous (scored apart)
    c.append(case(i(), "cybersecurity", "Security Engineer (Junior to Senior)", [
        "We will match the level to your background."],
        None, clear=False, kinds=["ambiguous"]))
    c.append(case(i(), "marketing", "Marketing Specialist", [
        "Open to junior and senior applicants; the title will reflect experience."],
        None, clear=False, kinds=["ambiguous"]))
    c.append(case(i(), "it_support", "IT Specialist (Junior/Mid)", [
        "Support users and servers; we will place you at the right level."],
        None, clear=False, kinds=["ambiguous"]))
    # --- long postings
    c.append(case(i(), "data", "Senior Analytics Engineer", HELD_ABOUT + [
        "What you'll do:", "Model data in dbt, review pull requests and support the junior analysts.",
        "Collectively, our analysts hold more than 40 years of experience.",
        "What you bring:", "- 5+ years of analytics engineering experience", "- dbt and SQL",
        "Nice to have:", "- 2 years of experience with Airflow"],
        "senior", years=(5, None), pref=(2, None), notapp=[40], targeted="positive",
        kinds=["genuine_senior", "required_years", "preferred_years", "other_years"]))
    c.append(case(i(), "software", "Software Engineering Internship", HELD_ABOUT + [
        "The placement:", "Build a real feature with your squad.",
        "Our senior engineers make $160,000 a year, and you will pair with them every week.",
        "We have been serving clients for over 30 years.",
        "What you bring:", "- Enrolled in a computing degree", "- Some Java, Python or C#"],
        "intern", notapp=[30], targeted="negative", kinds=["salary_other", "other_person", "org_history", "internship"]))
    c.append(case(i(), "it_support", "Service Desk Manager", HELD_ABOUT + [
        "The job:", "Lead a team of nine analysts and report to the Director of Technology.",
        "Your predecessor spent 18 years building this team.",
        "What you bring:", "- 6+ years of service desk experience", "- 2 years managing people"],
        "manager", years=(6, None), notapp=[18], targeted="positive",
        kinds=["management", "required_years", "other_years", "reports_to"]))
    c.append(case(i(), "customer_service", "Customer Care Advisor", HELD_ABOUT + [
        "The job:", "Help customers with orders, returns and account questions.",
        "Our floor supervisors and senior advisors coach every new advisor.",
        "Established in 2004, we have 22 years of history in home retail.",
        "No experience necessary; full training provided."],
        None, noexp=True, notapp=[22], targeted="negative", kinds=["other_person", "org_history", "no_experience"]))
    c.append(case(i(), "cybersecurity", "Security Analyst", HELD_ABOUT + [
        "The job:", "Triage alerts and tune detections.",
        "Your mentor has spent 18 years in cybersecurity.",
        "What you bring:", "- 2+ years of security operations experience", "- Network fundamentals",
        "Nice to have:", "- 1 year of experience with Sentinel"],
        None, years=(2, None), pref=(1, None), notapp=[18], targeted="negative",
        kinds=["other_years", "required_years", "preferred_years"]))
    c.append(case(i(), "administrative", "Office Coordinator", HELD_ABOUT + [
        "The job:", "Run the front desk, supplies and travel for a team of 40.",
        "You will report directly to our VP of People.",
        "What you bring:", "- 2-4 years of office coordination experience", "- Google Workspace"],
        None, years=(2, 4), targeted="negative", kinds=["reports_to", "required_years"]))
    c.append(case(i(), "management", "Warehouse Manager", HELD_ABOUT + [
        "The job:", "Manage shift supervisors and inventory accuracy across two sites.",
        "What you bring:", "- 6+ years of warehouse experience", "- 2 years managing supervisors"],
        "manager", years=(6, None), targeted="positive", kinds=["management", "required_years"]))
    c.append(case(i(), "data", "Data Science Internship", HELD_ABOUT + [
        "The placement:", "Build a small model and present it to the team.",
        "You will lead a short research project, supported by a principal data scientist.",
        "Strong performers can be considered for a permanent role after graduation.",
        "What you bring:", "- Open to rising seniors and juniors", "- Python and statistics coursework"],
        "intern", targeted="negative", kinds=["responsibility", "future_role", "academic_standing", "internship"]))
    # --- more short variety
    c.append(case(i(), "marketing", "Head of Growth", [
        "Lead acquisition and retention across channels.",
        "Required: 10+ years of experience in growth marketing."],
        "director", years=(10, None), targeted="positive", kinds=["management", "required_years"]))
    c.append(case(i(), "healthcare_admin", "Practice Manager", [
        "Manage reception, billing and scheduling staff.",
        "Candidates need 5 or more years of experience in practice management."],
        "manager", years=(5, None), targeted="positive", kinds=["management", "required_years"]))
    c.append(case(i(), "customer_service", "Lead Support Specialist", [
        "Lead a pod of six specialists.",
        "Required: 4+ years of experience in customer support."],
        "lead", years=(4, None), targeted="positive", kinds=["genuine_senior", "required_years"]))
    c.append(case(i(), "cybersecurity", "Senior Cloud Security Engineer", [
        "Secure our multi-cloud estate.",
        "Your manager has spent 20 years in security.",
        "Candidates need 7 or more years of experience in security engineering."],
        "senior", years=(7, None), notapp=[20], targeted="positive", kinds=["genuine_senior", "required_years", "other_years"]))
    c.append(case(i(), "administrative", "Associate Office Administrator", [
        "Support the office manager with daily tasks.",
        "No experience necessary; full training provided."],
        "entry", noexp=True, kinds=["no_experience"]))
    c.append(case(i(), "it_support", "Systems Engineer II", [
        "Maintain our virtualisation platform.",
        "Required: 3+ years of experience with VMware."],
        "mid", years=(3, None), kinds=["required_years"]))
    c.append(case(i(), "accounting", "Payroll Administrator", [
        "Process payroll for 150 staff.",
        "Required: 2+ years of experience in payroll."],
        None, years=(2, None), kinds=["required_years"]))
    c.append(case(i(), "data", "Sr. Business Analyst", [
        "Gather requirements and lead workshops.",
        "Candidates need 6 or more years of experience in business analysis."],
        "senior", years=(6, None), targeted="positive", kinds=["genuine_senior", "required_years"]))
    c.append(case(i(), "software", "QA Engineer", [
        "Required: 2+ years of experience in software testing.",
        "Your manager has spent 20 years in quality engineering, and two senior testers review your plans."],
        None, years=(2, None), notapp=[20], targeted="negative", kinds=["required_years", "other_years", "other_person"]))
    c.append(case(i(), "it_support", "Telecom Technician", [
        "2 to 5 years of experience in telecom installation.",
        "We have been serving clients for over 30 years."],
        None, years=(2, 5), notapp=[30], kinds=["required_years", "org_history"]))
    c.append(case(i(), "marketing", "Content Manager", [
        "Own the editorial calendar.",
        "Required: 3+ years of experience in content marketing."],
        None, years=(3, None), kinds=["title_not_level", "required_years"]))
    c.append(case(i(), "management", "Store Manager", [
        "Run a retail store and manage 18 associates.",
        "Candidates need 4 or more years of experience in retail management."],
        "manager", years=(4, None), targeted="positive", kinds=["management", "required_years"]))
    c.append(case(i(), "accounting", "Jr. Bookkeeper", [
        "Work under a senior bookkeeper and the finance director.",
        "A year of bookkeeping experience would be a plus."],
        "junior", pref=(1, None), targeted="negative", kinds=["reports_to", "preferred_years"]))
    c.append(case(i(), "software", "Associate Software Engineer", [
        "Shadow the senior members of the platform team.",
        "No experience necessary; full training provided."],
        "entry", noexp=True, targeted="negative", kinds=["other_person", "no_experience"]))
    c.append(case(i(), "healthcare_admin", "Billing Office Manager", [
        "Manage a billing team of seven.",
        "Required: 5+ years of experience in medical billing."],
        "manager", years=(5, None), targeted="positive", kinds=["management", "required_years"]))
    c.append(case(i(), "data", "Quantitative Analyst", [
        "Candidates need 3 or more years of experience in quantitative research.",
        "You will brief executives and directors on model results."],
        None, years=(3, None), targeted="negative", kinds=["required_years", "other_person"]))
    c.append(case(i(), "customer_service", "Shift Supervisor, Contact Centre", [
        "Supervise a shift of 12 advisors.",
        "Required: 2+ years of experience in a contact centre."],
        None, years=(2, None), kinds=["required_years", "title_not_level"]))
    c.append(case(i(), "cybersecurity", "GRC Analyst", [
        "Maintain policies and run control testing.",
        "Required: 2+ years of experience in governance, risk or compliance."],
        None, years=(2, None), kinds=["required_years"]))
    return c


# ============================================================== regression (observed, word for word)

def regression_cases():
    salary = {}
    for name in ("salary_phase4d1_regression.json", "salary_phase4d1_heldout.json"):
        for item in json.loads((DATASET / name).read_text(encoding="utf-8"))["cases"]:
            salary[item["id"]] = item
    c = []
    ref = {"D18": ("data", "intern"), "H017": ("software", "new_grad"), "H018": ("software", "new_grad"),
           "H065": ("software", "new_grad"), "H091": ("software", "new_grad"), "H037": ("software", None)}
    for sid, (area, level) in ref.items():
        item = salary[sid]
        c.append({"id": f"R-{sid}", "area": area, "title": item["title"], "description": item["description"],
                  "source": f"Phase 4D.1 salary set, case {sid} (observed: read 'senior' from other people)",
                  "expected": {"level": level, "level_clear": True, "level_conflict": False, "required_years": None,
                               "preferred_years": None, "no_experience_required": False, "not_applicant_years": [],
                               "targeted": "negative"},
                  "kinds": ["observed", "other_person", "salary_other" if sid in ("D18", "H037") else "other_person"]})
    # The owner's Phase 4D.2 example (screenshot text as given in the instructions).
    c.append(case("R-4D2-BUG", "data", "Data Analyst Intern", [
        "You will help the analytics team clean data, build reports and present findings to people who use them. "
        "Work with SQL and Python and learn from experienced mentors. Our senior engineers earn $150,000 a year; "
        "this internship is a chance to learn from them."],
        "intern", targeted="negative", kinds=["observed", "salary_other", "other_person", "internship"]))
    owner = [
        ("Work alongside senior engineers.", None, None, "negative", ["other_person"]),
        ("Report to the Director of Engineering.", None, None, "negative", ["reports_to"]),
        ("Learn from experienced developers.", None, None, "negative", ["other_person"]),
        ("Interns may become full-time engineers.", None, None, "negative", ["future_role"]),
        ("Senior students are encouraged to apply.", None, None, "negative", ["academic_standing"]),
        ("Must be a college junior or senior.", None, None, "negative", ["academic_standing"]),
        ("Lead a small project as an intern.", "intern", None, "negative", ["responsibility"]),
        ("Our engineers have 10 years of experience.", None, [10], None, ["other_years"]),
        ("Our company has 25 years of industry experience.", None, [25], None, ["org_history"]),
        ("Work with a manager who has 15 years of experience.", None, [15], None, ["other_years"]),
        ("The team brings 50 years of combined experience.", None, [50], None, ["other_years"]),
        ("Founded 20 years ago.", None, [20], None, ["org_history"]),
        ("Learn from professionals with 8+ years of experience.", None, [8], None, ["other_years"]),
    ]
    for index, (sentence, level, notapp, targeted, kinds) in enumerate(owner, start=1):
        # "as an intern" says the opening is an internship: that example gets an internship title.
        title = "Software Development Intern" if level == "intern" else "Software Developer"
        c.append(case(f"R-OWN{index:02d}", "software", title, [
            "Build and test features for our web application.", sentence],
            level, notapp=notapp or (), targeted=targeted, kinds=["owner_example"] + kinds))
    c.append(case("R-OWN14", "software", "Senior Software Engineer", ["Build our core services.", "Senior Software Engineer."],
                  "senior", targeted="positive", kinds=["owner_example", "genuine_senior"]))
    c.append(case("R-OWN15", "software", "Junior Developer", ["Junior developer reporting to a senior developer."],
                  "junior", targeted="negative", kinds=["owner_example", "reports_to"]))
    positives = [
        ("Applicants must have 3 years of Python experience.", (3, None), None, False),
        ("Requires 2+ years of professional experience.", (2, None), None, False),
        ("1-2 years preferred.", None, (1, 2), False),
        ("Minimum 5 years of relevant experience.", (5, None), None, False),
        ("Prior internship experience preferred.", None, None, False),
        ("No prior professional experience required.", None, None, True),
        ("Currently pursuing a bachelor's degree.", None, None, False),
    ]
    for index, (sentence, years, pref, noexp) in enumerate(positives, start=16):
        c.append(case(f"R-OWN{index:02d}", "software", "Software Developer", [
            "Build and test features for our web application.", sentence],
            None, years=years, pref=pref, noexp=noexp, kinds=["owner_example", "years"]))
    return c


# ============================================================== ranking set

RELATED = {("software", "data"), ("data", "software"), ("it_support", "software"), ("software", "it_support"),
           ("it_support", "cybersecurity"), ("cybersecurity", "it_support")}

SKILLS = {
    "software": ["Python", "JavaScript", "React", "SQL", "Git"],
    "data": ["SQL", "Python", "Excel", "Tableau", "Statistics"],
    "it_support": ["Windows", "Active Directory", "Troubleshooting", "Networking", "Customer service"],
}
BASE = {"software": "Software Engineer", "data": "Data Analyst", "it_support": "IT Support Technician"}


def ranking_jobs():
    jobs = []
    for area, prefix in (("software", "KS"), ("data", "KD"), ("it_support", "KI")):
        s = SKILLS[area]
        base = BASE[area]
        req = ["Requirements:"] + [f"- {name}" for name in s[:3]]
        specs = [
            ("01", f"{base} Intern", ["A summer internship on our team.",
                                      "You will work alongside senior engineers and present to the senior leadership team."] + req,
             "intern"),
            ("02", f"{base} Intern", ["A paid internship for students.", "This role reports to the Director of Technology."] + req,
             "intern"),
            ("03", f"{base}", ["This is an entry-level position.",
                               "Our senior staff earn $140,000 a year and mentor every new hire."] + req, "entry"),
            ("04", f"Associate {base}", ["Join our team in your first role.", "Report to the Director of Operations."] + req,
             "entry"),
            ("05", f"Junior {base}", ["Junior role reporting to a senior team member."] + req +
             ["- 1+ years of professional experience"], "junior"),
            ("06", f"{base}", ["This is a mid-level role on a small team.", "Learn from professionals with 8+ years of experience."]
             + req + ["- 3+ years of professional experience"], "mid"),
            ("07", f"{base} II", ["Own projects end to end."] + req + ["- 3+ years of professional experience"], "mid"),
            ("08", f"Senior {base}", ["Mentor junior colleagues and interns."] + req +
             ["- 6+ years of professional experience"], "senior"),
            ("09", f"{base}", ["We are hiring a senior specialist to own this area.",
                               "Requires 6+ years of professional experience."] + req, "senior"),
            ("10", f"Lead {base}", ["Lead a team of four."] + req + ["- 8+ years of professional experience"], "lead"),
            ("11", f"{base}", ["You will work alongside senior engineers on a growing team.",
                               "Our company has 25 years of industry experience.",
                               "Pair with senior analysts who review your work."] + req, None),
            ("12", f"{base}", ["Help the team clean data, build reports and fix issues.",
                               "Our senior engineers earn $150,000 a year; this role is a chance to learn from them."] + req,
             None),
        ]
        for suffix, title, lines, level in specs:
            jobs.append({"id": f"{prefix}{suffix}", "title": title, "company": f"Example {area.title()} Works {suffix}",
                         "location": "Baltimore, MD", "source": "Synthetic", "job_url": f"https://jobs.example.com/{prefix}{suffix}".lower(),
                         "description_lines": lines, "search_details": {"created": f"2026-11-{int(suffix) + 1:02d}"},
                         "label": {"area": area, "level": level,
                                   "matching_level": None if level is None else MATCHING_LEVEL[level]}})
    return jobs


def _candidate(cid, area, target, persona, headline, lines, profile):
    base = {"headline": headline, "career_goal": "", "education": "", "expected_graduation": "", "skills": [],
            "experience": [], "projects": [], "certifications": [], "languages": ["English"],
            "preferred_job_titles": [], "employment_types": [], "experience_level": "", "preferred_locations": [],
            "work_arrangements": [], "preferred_industries": [], "preferred_technologies": [],
            "excluded_keywords": [], "career_areas": [], "preference_modes": {}}
    base.update(profile)
    return {"id": cid, "group": "phase4d2", "area": area, "target_level": target, "persona": persona,
            "resume_sections": lines, "profile": base}


def ranking_candidates():
    return [
        _candidate("K01", "software", 0, "Computer science student looking for a software internship.",
                   "Computer science student",
                   [{"heading": "Synthetic Candidate K01", "lines": ["Computer science student"]},
                    {"heading": "Education", "lines": ["B.S. Computer Science, Example State University, Aug 2024 - May 2028 (expected)"]},
                    {"heading": "Projects", "lines": ["Course scheduler - Python, React, SQL, Git"]},
                    {"heading": "Skills", "lines": ["Python, JavaScript, React, SQL, Git"]}],
                   {"skills": ["Python", "JavaScript", "React", "SQL", "Git"], "employment_types": ["Internship"],
                    "experience_level": "student", "career_areas": ["Software engineering"]}),
        _candidate("K02", "data", 1, "New graduate looking for a first data analyst role.", "Data analyst (new graduate)",
                   [{"heading": "Synthetic Candidate K02", "lines": ["Data analyst"]},
                    {"heading": "Education", "lines": ["B.S. Statistics, Example City College, Aug 2022 - May 2026"]},
                    {"heading": "Experience", "lines": ["Data Analyst Intern, Example Retail Co, Jun 2025 - Aug 2025",
                                                        "- Built Tableau dashboards from SQL queries"]},
                    {"heading": "Skills", "lines": ["SQL, Python, Excel, Tableau, Statistics"]}],
                   {"skills": ["SQL", "Python", "Excel", "Tableau", "Statistics"], "employment_types": ["Full-time"],
                    "experience_level": "entry", "career_areas": ["Data analysis"]}),
        _candidate("K03", "it_support", 1, "Teacher changing careers into IT support, with a CompTIA A+ certificate.",
                   "IT support (career change from teaching)",
                   [{"heading": "Synthetic Candidate K03", "lines": ["IT support technician"]},
                    {"heading": "Experience", "lines": ["Teacher, Example Middle School, Aug 2017 - Jun 2025",
                                                        "- Managed classroom laptops and troubleshooting for 30 students"]},
                    {"heading": "Certifications", "lines": ["CompTIA A+"]},
                    {"heading": "Skills", "lines": ["Windows, Troubleshooting, Customer service, Active Directory"]}],
                   {"skills": ["Windows", "Troubleshooting", "Customer service", "Active Directory"],
                    "employment_types": ["Full-time"], "experience_level": "entry", "career_areas": ["IT support"]}),
        _candidate("K04", "software", 2, "Mid-level software engineer with four years of experience.", "Software engineer",
                   [{"heading": "Synthetic Candidate K04", "lines": ["Software engineer"]},
                    {"heading": "Experience", "lines": ["Software Engineer, Example Logistics, Jan 2022 - Present",
                                                        "- Built React and Python services backed by SQL"]},
                    {"heading": "Skills", "lines": ["Python, JavaScript, React, SQL, Git"]}],
                   {"skills": ["Python", "JavaScript", "React", "SQL", "Git"], "employment_types": ["Full-time"],
                    "experience_level": "mid", "career_areas": ["Software engineering"]}),
        _candidate("K05", "data", 3, "Senior data analyst with nine years of experience.", "Senior data analyst",
                   [{"heading": "Synthetic Candidate K05", "lines": ["Senior data analyst"]},
                    {"heading": "Experience", "lines": ["Senior Data Analyst, Example Insurance, Jan 2017 - Present",
                                                        "- Led SQL, Python and Tableau reporting"]},
                    {"heading": "Skills", "lines": ["SQL, Python, Excel, Tableau, Statistics"]}],
                   {"skills": ["SQL", "Python", "Excel", "Tableau", "Statistics"], "employment_types": ["Full-time"],
                    "experience_level": "senior", "career_areas": ["Data analysis"]}),
        _candidate("K06", "software", 3, "Senior software engineer with ten years of experience.", "Senior software engineer",
                   [{"heading": "Synthetic Candidate K06", "lines": ["Senior software engineer"]},
                    {"heading": "Experience", "lines": ["Senior Software Engineer, Example Bank, Jan 2016 - Present",
                                                        "- Led Python and React services"]},
                    {"heading": "Skills", "lines": ["Python, JavaScript, React, SQL, Git"]}],
                   {"skills": ["Python", "JavaScript", "React", "SQL", "Git"], "employment_types": ["Full-time"],
                    "experience_level": "senior", "career_areas": ["Software engineering"]}),
        _candidate("K07", "data", None, "Incomplete profile: skills only, no work history (experience stays unknown).",
                   "Data analysis", [],
                   {"skills": ["SQL", "Excel", "Tableau"], "career_areas": ["Data analysis"]}),
        _candidate("K08", "data", 0, "International master's student looking for a data internship.",
                   "Data analytics student",
                   [{"heading": "Synthetic Candidate K08", "lines": ["Data analytics student"]},
                    {"heading": "Education", "lines": ["M.S. Business Analytics, Example University, Aug 2025 - May 2027 (expected)"]},
                    {"heading": "Projects", "lines": ["Sales forecasting - Python, SQL, Tableau"]},
                    {"heading": "Skills", "lines": ["SQL, Python, Excel, Tableau, Statistics"]}],
                   {"skills": ["SQL", "Python", "Excel", "Tableau", "Statistics"], "employment_types": ["Internship"],
                    "experience_level": "student", "career_areas": ["Data analysis"]}),
    ]


def grade(candidate, label):
    """The written rule (policy section 8)."""
    same = candidate["area"] == label["area"]
    related = (candidate["area"], label["area"]) in RELATED
    target = candidate["target_level"]
    if target is None:
        return 2 if same else 1 if related else 0
    level = label["matching_level"]
    if level is None:
        return 1 if same else 0
    steps = abs(level - target)
    if same and steps <= 0.5:
        return 3
    if (same and steps <= 1) or (related and steps <= 0.5):
        return 2
    if (same and steps <= 2) or (related and steps <= 1):
        return 1
    return 0


def write(path, data):
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def main():
    note = ("Synthetic postings written by the same author as the reader (Phase 4D.2). Labels follow "
            "ground_truth/phase4d2_experience_policy.md, written before any experience rule changed.")
    dev, held, reg = dev_cases(), heldout_cases(), regression_cases()
    ids = [x["id"] for x in dev + held + reg]
    assert len(ids) == len(set(ids)), "duplicate ids"
    write(DATASET / "experience_phase4d2_dev.json", {"labels_version": LABELS_VERSION, "set": "dev", "about": note, "cases": dev})
    write(DATASET / "experience_phase4d2_heldout.json",
          {"labels_version": LABELS_VERSION, "set": "heldout", "about": note + " Run once, after the reader is frozen.",
           "cases": held})
    write(DATASET / "experience_phase4d2_regression.json",
          {"labels_version": LABELS_VERSION, "set": "regression",
           "about": "Examples already observed or given by the owner: regression only, never a held-out set.", "cases": reg})
    jobs, candidates = ranking_jobs(), ranking_candidates()
    write(DATASET / "jobs_phase4d2_ranking.json", {"_about": "Phase 4D.2 ranking set (synthetic).", "jobs": jobs})
    write(DATASET / "candidates_phase4d2.json", {"_about": "Phase 4D.2 ranking set candidates (synthetic).",
                                                 "split": "ranking", "candidates": candidates})
    grades = {c["id"]: {j["id"]: grade(c, j["label"]) for j in jobs} for c in candidates}
    write(TRUTH / "relevance_phase4d2.json", {"_about": "Grades by the written rule in phase4d2_experience_policy.md section 8, "
                                                        "computed from the hand labels before any rule change.",
                                              "grades": grades})
    print(f"dev {len(dev)}, held-out {len(held)}, regression {len(reg)}, ranking {len(candidates)} x {len(jobs)}")


if __name__ == "__main__":
    main()
