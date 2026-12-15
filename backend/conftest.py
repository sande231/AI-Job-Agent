"""
Shared pytest fixtures for the backend tests.
"""

import importlib
import os

import pytest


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
