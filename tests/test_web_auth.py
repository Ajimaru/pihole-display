"""Tests for login, password policy and sessions."""

import web_auth


def _manager(tmp_path):
    return web_auth.AuthManager(str(tmp_path / 'web_auth.json'))


def test_fresh_install_starts_with_the_default_password(tmp_path):
    auth = _manager(tmp_path)

    assert auth.user == 'admin'
    assert auth.is_default_password() is True
    assert auth.must_change() is True
    assert auth.verify('admin', 'pihole') is True
    assert auth.verify('admin', 'wrong') is False


def test_username_is_matched_case_insensitively(tmp_path):
    auth = _manager(tmp_path)

    assert auth.verify('ADMIN', 'pihole') is True
    assert auth.verify('  admin  ', 'pihole') is True


def test_password_problem_rejects_short_mismatched_and_default():
    problem = web_auth.AuthManager.password_problem

    assert problem('short', 'short') is not None
    assert problem('Test1234!', 'Test1234?') is not None
    assert problem(web_auth.DEFAULT_PASSWORD, web_auth.DEFAULT_PASSWORD) is not None
    assert problem('Test1234!', 'Test1234!') is None


def test_set_password_ends_the_default_state(tmp_path):
    auth = _manager(tmp_path)

    auth.set_password('Test1234!')

    assert auth.is_default_password() is False
    assert auth.must_change() is False
    assert auth.verify('admin', 'Test1234!') is True
    assert auth.verify('admin', 'pihole') is False


def test_sessions_are_created_and_destroyed(tmp_path):
    auth = _manager(tmp_path)

    token = auth.create_session()
    assert auth.validate_session(token) is True

    auth.destroy_session(token)
    assert auth.validate_session(token) is False
    assert auth.validate_session('not-a-session') is False
    assert auth.validate_session(None) is False


def test_repeated_failures_lock_the_client_out(tmp_path):
    auth = _manager(tmp_path)

    for _ in range(5):
        auth.record_failure('192.168.1.50')

    assert auth.lockout_remaining('192.168.1.50') > 0
    assert auth.lockout_remaining('192.168.1.51') == 0

    auth.record_success('192.168.1.50')
    assert auth.lockout_remaining('192.168.1.50') == 0
