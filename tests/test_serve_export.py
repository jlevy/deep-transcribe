"""
`--open` serves one page and its assets folder over loopback, and nothing else: the page
usually sits in a folder holding other files, and any page on another site can make the
browser fetch from this port. The requests here are raw, so what is checked is what the
server does with exactly these paths and Host headers, not what a client normalized.
"""

import socket
from collections.abc import Iterator
from http.client import HTTPConnection
from pathlib import Path

import pytest

from deep_transcribe.serve_export import ExportServer, serve_and_open, serve_export

PAGE_BYTES = b"<html><body><img src='talk.assets/frame_0000.jpg'></body></html>"
FRAME_BYTES = b"\xff\xd8\xff\xe0 not really a jpeg"


@pytest.fixture(scope="module")
def served(tmp_path_factory: pytest.TempPathFactory) -> Iterator[ExportServer]:
    """A page beside the user's other files, with a few traps in and around its assets."""
    tmp_path = tmp_path_factory.mktemp("serve")
    folder = tmp_path / "share"
    assets = folder / "talk.assets"
    (assets / "nested").mkdir(parents=True)
    (folder / "talk.html").write_bytes(PAGE_BYTES)
    (assets / "frame_0000.jpg").write_bytes(FRAME_BYTES)
    (assets / "nested" / "frame 0001.jpg").write_bytes(b"nested")
    (assets / ".DS_Store").write_bytes(b"hidden")
    (folder / "secret.txt").write_text("a sibling file")
    (folder / ".env").write_text("TOKEN=1")
    (folder / "other.assets").mkdir()
    (folder / "other.assets" / "x.jpg").write_bytes(b"another page's asset")
    (tmp_path / "outside.txt").write_text("outside")
    (assets / "link.txt").symlink_to(tmp_path / "outside.txt")
    (assets / "linked-dir").symlink_to(folder)

    server = serve_and_open(folder / "talk.html", open_browser=False, block=False, port=0)
    try:
        yield server
    finally:
        server.shutdown()


def _get(server: ExportServer, path: str, host: str | None = None) -> tuple[int, bytes]:
    connection = HTTPConnection("127.0.0.1", server.port, timeout=10)
    try:
        connection.request("GET", path, headers={"Host": host or f"127.0.0.1:{server.port}"})
        response = connection.getresponse()
        return response.status, response.read()
    finally:
        connection.close()


def test_the_page_and_its_assets_are_served(served: ExportServer) -> None:
    assert _get(served, "/talk.html") == (200, PAGE_BYTES)
    assert _get(served, "/talk.assets/frame_0000.jpg") == (200, FRAME_BYTES)
    assert _get(served, "/talk.assets/nested/frame%200001.jpg") == (200, b"nested")
    assert _get(served, "/talk.html?v=2") == (200, PAGE_BYTES)
    # Both names the browser may use for loopback.
    assert _get(served, "/talk.html", host=f"localhost:{served.port}") == (200, PAGE_BYTES)


@pytest.mark.parametrize(
    "path",
    [
        "/secret.txt",
        "/.env",
        "/other.assets/x.jpg",
        "/",
        "/talk.assets",
        "/talk.assets/",
        "/talk.assets/nested/",
        "/talk.assets/.DS_Store",
        "/talk.assets/../secret.txt",
        "/talk.assets/%2e%2e/secret.txt",
        "/talk.assets/..%2fsecret.txt",
        "/talk.assets/%2E%2E%2F%2E%2E%2Foutside.txt",
        "/talk.assets/..%5csecret.txt",
        "/talk.assets/link.txt",
        "/talk.assets/linked-dir/secret.txt",
        "/%2e%2e/outside.txt",
        "/talk.html/",
        "/TALK.HTML",
        "/talk.assets/%ff.jpg",
    ],
)
def test_nothing_else_is_reachable(served: ExportServer, path: str) -> None:
    status, body = _get(served, path)
    assert status == 404, (path, status)
    assert b"a sibling file" not in body and b"outside" not in body


@pytest.mark.parametrize(
    "host",
    ["evil.example", "evil.example:{port}", "127.0.0.1", "127.0.0.1:1", "localhost.evil:{port}"],
)
def test_a_request_under_another_host_name_is_refused(served: ExportServer, host: str) -> None:
    status, body = _get(served, "/talk.html", host=host.format(port=served.port))
    assert status == 403
    assert PAGE_BYTES not in body


def test_the_default_port_is_reused_and_a_taken_one_is_not(tmp_path: Path) -> None:
    """
    The reader's player box is remembered per origin, so the server asks for the same
    port every time; when something else answers there, any free port does.
    """
    page = tmp_path / "talk.html"
    page.write_bytes(PAGE_BYTES)
    holder = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    holder.bind(("127.0.0.1", 0))
    holder.listen()
    taken = holder.getsockname()[1]
    try:
        fallback = serve_export(page, port=taken)
        try:
            assert fallback.port != taken
            assert _get(fallback, "/talk.html") == (200, PAGE_BYTES)
        finally:
            fallback.shutdown()
    finally:
        holder.close()

    asked = serve_export(page, port=taken)
    try:
        assert asked.port == taken
        assert asked.url == f"http://127.0.0.1:{taken}/talk.html"
    finally:
        asked.shutdown()
