
import pytest

from backend.models.incident import Incident


@pytest.mark.parametrize(
    "severity",
    ["P1", "P2", "P3", "P4"]
)
def test_valid_severity(severity):

    incident = Incident(
        1, "Database outage", severity
    )

    assert incident.severity == severity


@pytest.mark.parametrize(
    "severity",
    ["P0", "P5", "", "INVALID"]
)
def test_invalid_severity(severity):

    with pytest.raises(ValueError):
        Incident(
            1, "Database outage", severity
        )


def test_resolve_incident():

    incident = Incident(
        1, "Database outage", "P1"
    )

    incident.resolve()

    assert incident.status == "RESOLVED"


def test_reopen_incident():

    incident = Incident(
        1, "Database outage", "P1"
    )

    incident.resolve()
    incident.reopen()

    assert incident.status == "OPEN"


def test_resolve_already_resolved_incident():

    incident = Incident(
        1, "Database outage", "P1"
    )

    incident.resolve()

    with pytest.raises(ValueError):
        incident.resolve()
