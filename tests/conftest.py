"""Separate deterministic regression checks from paid model calls."""

from pathlib import Path

import pytest


def pytest_addoption(parser):
    parser.addoption("--live", action="store_true", help="Run live LLM judge tests.")


def pytest_configure(config):
    config.addinivalue_line("markers", "live: calls a paid model provider")
    config.addinivalue_line("markers", "warehouse: requires the historical DuckDB warehouse")


def pytest_collection_modifyitems(config, items):
    warehouse = Path(__file__).resolve().parents[1] / "data" / "warehouse" / "retail.duckdb"
    for item in items:
        if "live" in item.keywords and not config.getoption("--live"):
            item.add_marker(pytest.mark.skip(reason="Pass --live to run API tests."))
        if "warehouse" in item.keywords and not warehouse.is_file():
            item.add_marker(pytest.mark.skip(reason="Historical warehouse not present."))
