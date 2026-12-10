"""T01-T05: the five use cases from the report, run end to end."""
import pytest

from pca.scenarios import USE_CASES
from run_scenarios import check, run_case


@pytest.mark.parametrize("case", USE_CASES, ids=[c["id"] for c in USE_CASES])
def test_use_case(case, settings):
    dm, log, _ = run_case(case, settings)
    assert check(case, dm, log) == []
