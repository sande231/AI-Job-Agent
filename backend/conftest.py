"""
Shared pytest fixtures for the backend tests.

Isolation (nothing here may touch the real backend/applications.db):
- JOB_AGENT_TESTING=1 is set before the database module is imported:
  database.get_connection() then refuses the real database file, in
  this process and in any subprocess a test starts.
- Every test runs inside its own temporary folder, so the relative
  "applications.db" is always a fresh, temporary file.
- The real database file is fingerprinted at the start of the run and
  checked at the end; any change fails the whole run.
- test_gmail_auth.py is a manual Google sign-in script, never a test.
"""

import hashlib
import importlib
import os

os.environ["JOB_AGENT_TESTING"] = "1"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402,F401

from testing_consent import ConsentingClient  # noqa: E402

from database import database  # noqa: E402
from services import ai_service, email_service, job_discovery_service


collect_ignore = ["test_gmail_auth.py"]


def _real_database_state():
    """Size, modification time and SHA-256 of the real database (read only)."""
    path = database.REAL_DATABASE_PATH

    if not path.exists():
        return None

    stat = path.stat()

    return (stat.st_size, stat.st_mtime_ns, hashlib.sha256(path.read_bytes()).hexdigest())


def pytest_sessionstart(session):
    session.config.real_database_state = _real_database_state()


def pytest_sessionfinish(session, exitstatus):
    before = getattr(session.config, "real_database_state", None)

    if before != _real_database_state():
        session.exitstatus = 1
        print("\n*** The real backend/applications.db changed during the tests! ***")


@pytest.fixture(autouse=True)
def isolated_working_dir(tmp_path, monkeypatch):
    """Every test runs in its own temporary folder (fresh database)."""
    monkeypatch.chdir(tmp_path)


@pytest.fixture(scope="module")
def main_module(tmp_path_factory):
    """
    Import main.py from inside a temporary folder.

    main.py creates its SQLite tables on import using a relative
    path, so this keeps the real backend/applications.db untouched.
    """
    original_dir = os.getcwd()
    os.chdir(tmp_path_factory.mktemp("main_import"))

    try:
        module = importlib.import_module("main")
    finally:
        os.chdir(original_dir)

    return module


@pytest.fixture(autouse=True)
def forget_provider_retry_times():
    """Phase 4B: a provider's "wait before asking again" lives in memory;
    each test starts without one."""
    from services.discovery.orchestrator import RETRY_TIMES
    from services.duplicates import service as duplicates

    RETRY_TIMES.clear()
    duplicates.clear_cache()  # the last grouping (Phase 4B), kept per process
    yield
    RETRY_TIMES.clear()
    duplicates.clear_cache()


@pytest.fixture(autouse=True)
def block_external_services(monkeypatch):
    """
    Safety net for every test: OpenAI, Adzuna and Gmail can never be
    called for real. Tests that need them install a fake instead.
    """
    def blocked(*args, **kwargs):
        raise AssertionError("Test tried to call a real external service")

    monkeypatch.setattr(ai_service, "_get_client", blocked)
    monkeypatch.setattr(job_discovery_service.requests, "get", blocked)
    monkeypatch.setattr(email_service, "get_gmail_service", blocked)


def create_all_tables():
    database.create_database()
    database.create_resume_profile_table()
    database.create_resume_imports_table()
    database.create_processed_emails_table()
    database.create_interview_reminders_table()
    database.create_discovered_jobs_table()

    from database.materials import create_application_materials_tables
    create_application_materials_tables()

    from database.interviews import create_interview_tables
    create_interview_tables()

    from database.career_insights import create_career_insights_table
    create_career_insights_table()


@pytest.fixture
def client(main_module, tmp_path, monkeypatch):
    """
    A test client using a brand-new, empty database in a temp folder.
    The email scheduler never starts (no "with TestClient(...)").
    """
    monkeypatch.chdir(tmp_path)
    create_all_tables()

    # Confirms AI writing requests the way the app's dialog does (preview
    # first, then the request with its consent key): testing_consent.py.
    return ConsentingClient(main_module.app)
