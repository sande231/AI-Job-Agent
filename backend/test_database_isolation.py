"""
Automated tests can never open the real database (see conftest.py).
"""

import os
from pathlib import Path

import pytest

import conftest
from database import database


def test_tests_run_in_a_temporary_folder():
    assert Path.cwd().resolve() != database.REAL_DATABASE_PATH.parent.resolve()
    assert Path(database.DATABASE_NAME).resolve() != database.REAL_DATABASE_PATH.resolve()


def test_the_real_database_is_refused(monkeypatch):
    real = database.REAL_DATABASE_PATH
    existed = real.exists()
    monkeypatch.setattr(database, "DATABASE_NAME", str(real))

    with pytest.raises(database.RealDatabaseAccessError):
        database.get_applications_from_db()

    with pytest.raises(database.RealDatabaseAccessError):
        database.create_resume_profile_table()

    assert real.exists() == existed  # no file was created either


def test_the_real_database_is_refused_by_relative_path(monkeypatch):
    monkeypatch.chdir(database.REAL_DATABASE_PATH.parent)

    with pytest.raises(database.RealDatabaseAccessError):
        database.get_connection()


def test_the_guard_is_on_for_the_whole_run_and_subprocesses():
    assert os.environ[database.TESTING_ENV_VAR] == "1"


def test_the_gmail_sign_in_script_is_never_collected():
    assert "test_gmail_auth.py" in conftest.collect_ignore
