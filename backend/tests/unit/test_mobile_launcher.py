"""Launch argument validation without starting network services."""

import sys
from pathlib import Path

import pytest

from scripts.run_all import parse_args


@pytest.mark.parametrize("host", ["0.0.0.0", "8.8.8.8", "::", "invalid", "169.254.10.1"])
def test_refuses_unscoped_lan(monkeypatch, host):
    monkeypatch.setattr(sys, "argv", ["run_all", "--host", host, "--allow-insecure-lan"])
    with pytest.raises(SystemExit) as exc:
        parse_args()
    assert exc.value.code == 2


def test_default_loopback(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["run_all"])
    assert parse_args().host == "127.0.0.1"


def test_private_http_requires_explicit_demo(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["run_all", "--host", "192.168.1.20"])
    with pytest.raises(SystemExit):
        parse_args()
    monkeypatch.setattr(sys, "argv", ["run_all", "--host", "192.168.1.20", "--allow-insecure-lan"])
    assert parse_args().allow_insecure_lan


def test_tls_pair(monkeypatch, tmp_path):
    cert = Path(tmp_path, "cert.pem")
    key = Path(tmp_path, "key.pem")
    cert.touch()
    key.touch()
    monkeypatch.setattr(sys, "argv", ["run_all", "--host", "10.0.0.4", "--cert", str(cert), "--key", str(key)])
    assert parse_args().cert == cert
    monkeypatch.setattr(sys, "argv", ["run_all", "--host", "10.0.0.4", "--cert", str(cert)])
    with pytest.raises(SystemExit):
        parse_args()
