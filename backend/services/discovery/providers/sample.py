"""
Sample jobs (Phase 4A adapter): the three built-in demonstration
internships, for trying the app without job search keys. They are never
live postings: their source is "Sample Jobs", the API marks them
data_kind "sample", and they are never used in place of a live search
that failed.
"""

from services.discovery import errors
from services.discovery.base import ALWAYS_AVAILABLE, JobProvider
from services.discovery.models import KIND_SAMPLE, JobPosting

SAMPLE_JOBS = (
    {
        "id": "sample-1",
        "title": "Software Engineering Intern",
        "company": "Future Tech",
        "description": (
            "Looking for a computer science student with "
            "Python, Git, REST API, Docker, and SQL experience."
        ),
        "location": "Remote",
        "url": "https://example.com/jobs/software-engineering-intern",
    },
    {
        "id": "sample-2",
        "title": "Machine Learning Intern",
        "company": "AI Labs",
        "description": (
            "Seeking an intern with Python, machine learning, "
            "NumPy, Pandas, Scikit-learn, and Git experience."
        ),
        "location": "New York, NY",
        "url": "https://example.com/jobs/ml-intern",
    },
    {
        "id": "sample-3",
        "title": "Frontend Developer Intern",
        "company": "Web Systems",
        "description": (
            "Looking for React, JavaScript, CSS, HTML, "
            "and frontend development experience."
        ),
        "location": "Remote",
        "url": "https://example.com/jobs/frontend-intern",
    },
)


class SampleProvider(JobProvider):
    id = "sample"
    display_name = "Sample Jobs"
    kind = KIND_SAMPLE
    source_type = "sample"
    max_page_size = len(SAMPLE_JOBS)

    def configuration_status(self):
        return ALWAYS_AVAILABLE

    def fetch(self, query, page, page_size, timeout):
        if page != 1:
            raise errors.ProviderFailure(errors.REQUEST_REJECTED, self.display_name)
        return {"results": [dict(job) for job in SAMPLE_JOBS]}

    def results_of(self, answer):
        return answer["results"], False

    def normalize(self, raw, query, retrieved_at):
        return JobPosting(
            provider=self.id,
            provider_name=self.display_name,
            kind=self.kind,
            retrieved_at=retrieved_at,
            title=raw["title"],
            provider_job_id=raw["id"],
            company=raw["company"],
            location=raw["location"],
            description=raw["description"],
            posting_url=raw["url"],
        )
