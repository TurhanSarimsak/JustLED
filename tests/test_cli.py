"""CLI testleri (--mock ile, donanımsız)."""

from __future__ import annotations

import pytest

from justled import cli
from justled.backends import openrgb_backend


def test_list_mock(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["--mock", "list"]) == 0
    out = capsys.readouterr().out
    assert "mock:kb0" in out
    assert "keyboard" in out
    assert "104 LED" in out
    assert "#ff8c00" in out.lower()
    assert "G915 Wireless" in out


def test_set_single_device(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["--mock", "set", "mock:gpu0", "#ff0000"]) == 0
    assert "GeForce RTX 4070" in capsys.readouterr().out


def test_set_zone(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["--mock", "set", "mock:mb0", "00ff00", "--zone", "1"]) == 0
    assert "bölge 1" in capsys.readouterr().out


def test_set_all(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["--mock", "set", "all", "#0000ff"]) == 0
    assert "Tüm cihazlar" in capsys.readouterr().out


def test_set_invalid_color(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["--mock", "set", "all", "kirmizi"]) == 2
    assert "Geçersiz renk" in capsys.readouterr().err


def test_set_unknown_device(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["--mock", "set", "mock:yok", "#ffffff"]) == 1
    assert "Cihaz bulunamadı" in capsys.readouterr().err


def test_set_invalid_zone(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["--mock", "set", "mock:gpu0", "#ffffff", "--zone", "9"]) == 1
    assert "Hata" in capsys.readouterr().err


def test_connection_failure(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def boom(host: str, port: int, name: str) -> None:
        raise ConnectionRefusedError("refused")

    monkeypatch.setattr(openrgb_backend, "_default_client_factory", boom)
    assert cli.main(["--host", "1.2.3.4", "--port", "9999", "list"]) == 1
    err = capsys.readouterr().err
    assert "1.2.3.4:9999" in err
    assert "SDK Server" in err
