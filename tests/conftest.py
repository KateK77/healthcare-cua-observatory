import pytest

from scripts.build_english import build


@pytest.fixture(scope='session', autouse=True)
def english_downloads():
    """Exercise the same deterministic export build used before production startup."""
    build()
