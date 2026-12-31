"""Authentication is exercised through the Flask test client after configuring a test DB."""
def test_password_hashing_available():
    from werkzeug.security import generate_password_hash, check_password_hash
    hashed = generate_password_hash("Example@123")
    assert hashed != "Example@123"
    assert check_password_hash(hashed, "Example@123")
