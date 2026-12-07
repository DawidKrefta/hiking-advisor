import pytest

from app.models import TrailFilters
from app.state_names import normalize_state, state_name_codes


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("Colorado", "Colorado"),
        ("  New York  ", "New York"),
        ("Puerto Rico", "Puerto Rico"),
        (None, None),
    ],
)
def test_normalize_state(value, expected):
    assert normalize_state(value) == expected


def test_filter_normalizes_full_state_name():
    assert TrailFilters(state="California").state == "California"
    assert TrailFilters(state="Colorado").state == "Colorado"


def test_filter_rejects_unknown_state():
    with pytest.raises(ValueError, match="state must be"):
        TrailFilters(state="Atlantis")
    with pytest.raises(ValueError, match="state must be"):
        TrailFilters(state="CO")


def test_state_names_support_multiple_codes():
    assert state_name_codes("CA;NV") == "California; Nevada"
