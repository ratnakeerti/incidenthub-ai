from backend.core.cache_keys import CacheKeys


def test_incident_cache_key():

    key = CacheKeys.incident(
        organization_id=10,
        incident_id=101,
    )

    assert key == (
        "incidenthub:v1:org:10:incident:101"
    )


def test_cache_keys_are_tenant_specific():

    first_key = CacheKeys.incident(
        organization_id=10,
        incident_id=101,
    )

    second_key = CacheKeys.incident(
        organization_id=20,
        incident_id=101,
    )

    assert first_key != second_key


def test_cache_keys_are_incident_specific():

    first_key = CacheKeys.incident(10, 101)

    second_key = CacheKeys.incident(10, 102)

    assert first_key != second_key