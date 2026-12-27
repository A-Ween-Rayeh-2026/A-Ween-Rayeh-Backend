from app.core.security import PasswordHasher, SessionTokens

passwords = PasswordHasher()
tokens = SessionTokens()


def test_a_hashed_password_checks_out_but_is_not_stored_as_is() -> None:
    password_hash = passwords.hash("correct horse battery")

    assert "correct horse battery" not in password_hash
    assert passwords.verify(password_hash, "correct horse battery")


def test_a_wrong_password_or_a_broken_hash_does_not_check_out() -> None:
    password_hash = passwords.hash("correct horse battery")

    assert not passwords.verify(password_hash, "wrong horse battery")
    assert not passwords.verify("not a hash", "correct horse battery")


def test_each_token_is_new_and_its_hash_is_stable() -> None:
    first, second = tokens.new(), tokens.new()

    assert first != second
    assert tokens.hash(first) == tokens.hash(first)
    assert len(tokens.hash(first)) == 64
    assert first not in tokens.hash(first)
