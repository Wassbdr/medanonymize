from __future__ import annotations

import ipaddress
import socket
from pathlib import Path
from typing import Callable

import pytest
from fastapi.testclient import TestClient

from medanonymize.cli import main
from medanonymize.ocr import ocr_language_available
from medanonymize.phi_ner import ner_is_installed
from medanonymize.server import app, state
from medanonymize.synthetic import generate_reports, write_scanned_pdf, write_text_pdf


def write_batch(folder: Path) -> list[Path]:
    folder.mkdir(parents=True)
    sources = []
    for i, report in enumerate(generate_reports(20, seed=7123)):
        source = folder / f"report-{i:02d}.pdf"
        if i < 18:
            write_text_pdf(report, source)
        else:
            text = write_text_pdf(report, folder / "source.tmp")
            write_scanned_pdf(text, source)
            text.unlink()
        sources.append(source)
    return sources


@pytest.fixture(scope="module")
def batch(tmp_path_factory: pytest.TempPathFactory) -> list[Path]:
    if not ocr_language_available():
        pytest.skip("French Tesseract is required for the offline batch")
    return write_batch(tmp_path_factory.mktemp("offline") / "in")


def _is_loopback(host: object) -> bool:
    if isinstance(host, bytes):
        host = host.decode("ascii", errors="replace")
    if not isinstance(host, str):
        return False
    if host.lower().rstrip(".") == "localhost":
        return True
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return False
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
        address = address.ipv4_mapped
    return address.is_loopback


@pytest.fixture
def blocked_connections(monkeypatch: pytest.MonkeyPatch) -> list[object]:
    blocked: list[object] = []
    create_connection = socket.create_connection
    getaddrinfo = socket.getaddrinfo

    def check(host: object) -> None:
        if not _is_loopback(host):
            blocked.append(host)
            raise AssertionError(f"Non-loopback network attempt: {host!r}")

    def guarded_method(method: Callable) -> Callable:
        def connect(sock: socket.socket, address):
            if sock.family in (socket.AF_INET, socket.AF_INET6):
                check(address[0])
            return method(sock, address)
        return connect

    def guarded_create(address, *args, **kwargs):
        check(address[0])
        return create_connection(address, *args, **kwargs)

    def guarded_resolve(host, *args, **kwargs):
        check(host)
        return getaddrinfo(host, *args, **kwargs)

    monkeypatch.setattr(socket.socket, "connect", guarded_method(socket.socket.connect))
    monkeypatch.setattr(socket.socket, "connect_ex", guarded_method(socket.socket.connect_ex))
    monkeypatch.setattr(socket, "create_connection", guarded_create)
    monkeypatch.setattr(socket, "getaddrinfo", guarded_resolve)
    return blocked


def test_socket_guard_blocks_remote_destinations(blocked_connections: list[object]) -> None:
    with socket.socket() as sock:
        for connect in (sock.connect, sock.connect_ex, socket.create_connection):
            with pytest.raises(AssertionError, match="Non-loopback"):
                connect(("192.0.2.1", 80))
    with pytest.raises(AssertionError, match="Non-loopback"):
        socket.getaddrinfo("remote.example", 443)
    assert blocked_connections == ["192.0.2.1"] * 3 + ["remote.example"]
    assert socket.getaddrinfo("127.0.0.1", 80)


@pytest.mark.parametrize("mode", ("rules", "rules+ner"))
def test_cli_batch_without_network(batch: list[Path], blocked_connections: list[object],
                                   tmp_path: Path, mode: str) -> None:
    if mode == "rules+ner" and not ner_is_installed():
        pytest.skip("Run medanonymize download-ner for this test")
    out = tmp_path / "out"
    assert main([str(batch[0].parent), "--mode", mode, "-o", str(out)]) == 0
    outputs = list(out.glob("*.txt"))
    assert len(outputs) == len(batch)
    assert all(path.stat().st_size > 0 for path in outputs)
    assert blocked_connections == []


@pytest.mark.parametrize("mode", ("rules", "rules+ner"))
def test_server_batch_without_network(batch: list[Path], blocked_connections: list[object],
                                      monkeypatch: pytest.MonkeyPatch, mode: str) -> None:
    if mode == "rules+ner" and not ner_is_installed():
        pytest.skip("Run medanonymize download-ner for this test")
    monkeypatch.setenv("MEDANONYMIZE_MODE", mode)
    monkeypatch.setitem(state, "mode", mode)
    ocr_documents = 0
    with TestClient(app, base_url="http://127.0.0.1:8050") as client:
        for path in batch:
            response = client.post(
                "/api/anonymize", files={"file": (path.name, path.read_bytes(), "application/pdf")},
            )
            assert response.status_code == 200, response.text
            payload = response.json()
            assert payload["anonymized_markdown"]
            ocr_documents += payload["ocr_used"]
    assert ocr_documents == 2
    assert blocked_connections == []
