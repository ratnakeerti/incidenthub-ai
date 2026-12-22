
from backend.core.security import (
    hash_password,
    verify_password
)


PASSWORD = "ExamplePassword@123"


def test_password_hashing():

    hashed = hash_password(PASSWORD)

    assert hashed != PASSWORD

    assert hashed.startswith("$argon2id$")


def test_valid_password():

    hashed = hash_password(PASSWORD)

    assert verify_password(PASSWORD, hashed)


def test_invalid_password():

    hashed = hash_password(PASSWORD)

    assert not verify_password(
        "incorrect-password",
        hashed
    )


def test_unique_password_salts():

    hash1 = hash_password(PASSWORD)

    hash2 = hash_password(PASSWORD)

    assert hash1 != hash2
