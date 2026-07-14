from app.auth.security import create_access_token, decode_token, get_password_hash, verify_password


def test_password_hashing_and_verification() -> None:
    password = "SecurePass123!"
    hashed = get_password_hash(password)

    assert hashed != password
    assert verify_password(password, hashed) is True
    assert verify_password("wrong-password", hashed) is False


def test_access_token_round_trip() -> None:
    token = create_access_token(subject="user-123")
    payload = decode_token(token)

    assert payload["sub"] == "user-123"
    assert payload["type"] == "access"


def test_access_token_includes_role_claim() -> None:
    token = create_access_token(subject="user-123", role="admin")
    payload = decode_token(token)

    assert payload["role"] == "admin"
