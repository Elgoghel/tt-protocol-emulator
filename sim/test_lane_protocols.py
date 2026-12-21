import pytest
from verification.lanes import CASES,check


@pytest.mark.parametrize('case',list(CASES))
def test_lane_pins(case,tmp_path):
    check(case,tmp_path)
