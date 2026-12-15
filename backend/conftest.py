"""
Shared pytest fixtures for the backend tests.
"""

import importlib
import os

import pytest
from fastapi.testclient import TestClient

from database import database
from services import ai_service, email_service, job_discovery_service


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


@pytest.fixture
def client(main_module, tmp_path, monkeypatch):
    """
    A test client using a brand-new, empty database in a temp folder.
    The email scheduler never starts (no "with TestClient(...)").
    """
    monkeypatch.chdir(tmp_path)
    create_all_tables()

    return TestClient(main_module.app)
