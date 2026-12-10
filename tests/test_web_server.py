"""Tests for web listener startup."""

from unittest.mock import Mock

import pytest

import web_server


def test_redirect_bind_failure_does_not_start_release_checker(monkeypatch):
    monkeypatch.setattr(web_server.config, 'WEB_TLS_CERT', 'cert.pem')
    monkeypatch.setattr(web_server.config, 'WEB_HTTP_REDIRECT_PORT', 8081)
    monkeypatch.setattr(web_server.ssl, 'SSLContext', Mock())
    monkeypatch.setattr(web_server, '_Server', Mock())
    monkeypatch.setattr(web_server.threading, 'Thread', Mock())
    monkeypatch.setattr(
        web_server, '_RedirectServer', Mock(side_effect=OSError('port in use')),
    )
    server = web_server.WebServer(Mock(W=128, H=64), Mock(), Mock())
    monkeypatch.setattr(server.release, 'start', Mock())

    with pytest.raises(OSError, match='port in use'):
        server.start()

    server.release.start.assert_not_called()
