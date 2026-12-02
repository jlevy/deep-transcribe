"""
Serve a finished export over loopback HTTP and open it in the browser.

An export opened straight from disk reaches the browser as a `file://` URL, and YouTube
refuses to embed its player for a page that sends no referer: the embed fails with player
error 153. The page's own fallback then opens YouTube in a new tab, so a click on a
timeline block or a timestamp leaves the transcript instead of opening the popover the
page is built around. Serving the same file over `http://127.0.0.1` gives the page a real
origin and the embedded player works, at the cost of a process that stays in the
foreground while the user reads.

Only the page and the files in its own assets folder are served. The page often sits in a
folder the user keeps other things in, and anything a page on another site can make the
browser fetch from this port, it can read, so nothing else is reachable: no sibling
files, no listings, nothing outside the assets folder through a link, and no request
that arrives under another host name.
"""

import logging
import mimetypes
import os
import shutil
import socket
import threading
import webbrowser
from dataclasses import dataclass
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import IO, Any, cast, override
from urllib.parse import quote, unquote, urlsplit

log = logging.getLogger(__name__)

LOOPBACK_HOST = "127.0.0.1"
"""
The only address this ever binds.

A transcript is private, and this is a convenience for the person at the keyboard rather
than a web server, so the socket must not be reachable from the network.
"""

DEFAULT_PORT = 8471
"""
The port asked for first.

The page remembers where the reader put the video player in the browser's localStorage,
which is kept per origin, and the port is part of the origin. Asking for the same port
every time keeps that box from one run to the next. When something already answers on
it, any free port will do, and the box starts from the default placement.
"""


class _ExportHTTPServer(ThreadingHTTPServer):
    """A loopback server that knows the one page it serves and that page's assets folder."""

    def __init__(self, port: int, page: Path) -> None:
        self.page: Path = page
        self.assets: Path = page.with_name(f"{page.stem}.assets")
        super().__init__((LOOPBACK_HOST, port), _ExportHandler)

    @property
    def port(self) -> int:
        return int(self.server_address[1])

    @property
    def allowed_hosts(self) -> frozenset[str]:
        """
        The Host headers a browser sends for this server's own URLs. Anything else is a
        page elsewhere reaching this port through a name it controls (DNS rebinding).
        """
        return frozenset({f"{LOOPBACK_HOST}:{self.port}", f"localhost:{self.port}"})

    def file_for(self, request_path: str) -> Path | None:
        """
        The file a request path names, or None unless it is the page or a file inside the
        page's assets folder once every symlink is resolved.
        """
        try:
            name = unquote(urlsplit(request_path).path, errors="strict")
        except UnicodeDecodeError:
            return None
        if not name.startswith("/") or "\\" in name or "\0" in name:
            return None
        relative = name[1:]
        if relative == self.page.name:
            candidate, root = self.page, self.page.parent
        elif relative.startswith(f"{self.assets.name}/") and not self.assets.is_symlink():
            parts = relative[len(self.assets.name) + 1 :].split("/")
            # No empty, dot, or hidden names: no `..`, no listing, no dotfiles.
            if any(not part or part.startswith(".") for part in parts):
                return None
            candidate, root = self.assets.joinpath(*parts), self.assets
        else:
            return None
        try:
            real = candidate.resolve(strict=True)
            inside = real.is_relative_to(root.resolve(strict=True))
        except (OSError, RuntimeError):
            return None
        return real if inside and real.is_file() else None


class _ExportHandler(BaseHTTPRequestHandler):
    """GET and HEAD for the page and its assets; 404 for every other path."""

    @property
    def export_server(self) -> _ExportHTTPServer:
        return cast(_ExportHTTPServer, self.server)

    def do_GET(self) -> None:
        body = self._send_head()
        if body is not None:
            with body:
                shutil.copyfileobj(body, self.wfile)

    def do_HEAD(self) -> None:
        body = self._send_head()
        if body is not None:
            body.close()

    def _send_head(self) -> IO[bytes] | None:
        host = (self.headers.get("Host") or "").strip().lower()
        if host not in self.export_server.allowed_hosts:
            self.send_error(HTTPStatus.FORBIDDEN, "Unexpected Host header")
            return None
        path = self.export_server.file_for(self.path)
        if path is None:
            self.send_error(HTTPStatus.NOT_FOUND, "File not found")
            return None
        try:
            body = path.open("rb")
        except OSError:
            self.send_error(HTTPStatus.NOT_FOUND, "File not found")
            return None
        try:
            size = os.fstat(body.fileno()).st_size
            self.send_response(HTTPStatus.OK)
            self.send_header(
                "Content-Type", mimetypes.guess_type(path.name)[0] or "application/octet-stream"
            )
            self.send_header("Content-Length", str(size))
            # The port is the same from run to run, so a page or frame from an earlier
            # export must not be reused from the browser's cache.
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
        except BaseException:
            body.close()
            raise
        return body

    @override
    def log_message(self, format: str, *args: Any) -> None:
        # One page pulls hundreds of frame captures, and a line each would scroll the URL
        # the user is meant to read off the screen. The log file still gets them.
        log.debug("%s - %s", self.address_string(), format % args)


@dataclass(frozen=True)
class ExportServer:
    """
    A running loopback server for one export, and the URL that reaches it.

    `host` and `port` are read back from the bound socket rather than from what was asked
    for, so they describe what the kernel actually did.
    """

    url: str
    host: str
    port: int
    directory: Path
    _server: ThreadingHTTPServer
    _thread: threading.Thread

    def shutdown(self) -> None:
        """Stop serving and release the port."""
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=5)

    def block_until_interrupt(self) -> None:
        """
        Serve until the user interrupts, then stop.

        `KeyboardInterrupt` is re-raised so the CLI's own handler reports the interrupt in
        the usual way. Joining with a timeout rather than waiting outright is what lets
        the signal reach this thread at all.
        """
        try:
            while self._thread.is_alive():
                self._thread.join(timeout=0.2)
        except KeyboardInterrupt:
            self.shutdown()
            raise


def _answers(port: int) -> bool:
    """
    Whether something already accepts connections on the loopback port.

    Binding alone does not say: with the address reuse the server sets, a socket bound to
    the same port on the wildcard address does not always stop the bind, and the reader
    would then be talking to whichever server the kernel picks.
    """
    try:
        socket.create_connection((LOOPBACK_HOST, port), timeout=0.5).close()
    except OSError:
        return False
    return True


def _bind(page: Path, port: int) -> _ExportHTTPServer:
    """A server on `port` when it is free, or else on a port the OS picks."""
    if port and not _answers(port):
        try:
            return _ExportHTTPServer(port, page)
        except OSError as error:
            log.info("Port %s is not available (%s); using a free port", port, error)
    elif port:
        log.info("Port %s is in use; using a free port", port)
    return _ExportHTTPServer(0, page)


def serve_export(export_path: Path, port: int = DEFAULT_PORT) -> ExportServer:
    """
    Start serving the page at `export_path` and its sibling `<stem>.assets/` folder, on
    `port` when it is free and on an OS-assigned port when it is not.

    Nothing else in the page's directory is served: the images have to be reachable under
    the same origin as the page, and nothing more does.
    """
    export_path = export_path.resolve()
    server = _bind(export_path, port)
    host, bound_port = server.socket.getsockname()[:2]
    thread = threading.Thread(
        target=server.serve_forever,
        name="deep-transcribe-export-server",
        daemon=True,
    )
    thread.start()
    log.info("Serving %s and %s on %s:%s", export_path, server.assets, host, bound_port)
    return ExportServer(
        url=f"http://{host}:{int(bound_port)}/{quote(export_path.name)}",
        host=str(host),
        port=int(bound_port),
        directory=export_path.parent,
        _server=server,
        _thread=thread,
    )


def serve_and_open(
    export_path: Path,
    *,
    open_browser: bool = True,
    block: bool = True,
    port: int = DEFAULT_PORT,
) -> ExportServer:
    """
    Serve one export, open it in the default browser, and keep serving.

    The URL is `ExportServer.url`. Pass `open_browser=False` to leave the browser alone
    and `block=False` to get the server back immediately, which is also what a caller
    that has to print the URL before it stops for the user needs.
    """
    served = serve_export(export_path, port)
    if open_browser:
        webbrowser.open(served.url)
    if block:
        served.block_until_interrupt()
    return served


## Tests


def test_serve_export_serves_the_page_and_its_assets_over_loopback(tmp_path: Path) -> None:
    """
    The two things the flag exists for: the page comes back, and so do the images beside
    it, both from an address that only this machine can reach.
    """
    import urllib.request

    import pytest

    exports = tmp_path / "exports"
    assets = exports / "recording.assets"
    assets.mkdir(parents=True)
    page = exports / "recording.html"
    page_bytes = b"<html><body><img src='recording.assets/frame_0000.jpg'></body></html>"
    page.write_bytes(page_bytes)
    frame_bytes = b"\xff\xd8\xff\xe0 not really a jpeg"
    (assets / "frame_0000.jpg").write_bytes(frame_bytes)

    served = serve_and_open(page, open_browser=False, block=False, port=0)
    try:
        assert served.url == f"http://127.0.0.1:{served.port}/recording.html"

        with urllib.request.urlopen(served.url, timeout=10) as response:
            assert response.status == 200
            assert response.read() == page_bytes

        asset_url = f"http://127.0.0.1:{served.port}/recording.assets/frame_0000.jpg"
        with urllib.request.urlopen(asset_url, timeout=10) as response:
            assert response.status == 200
            assert response.read() == frame_bytes

        # Read back from the socket, so this is the bind the kernel made and not the
        # constant above: a wildcard bind would report 0.0.0.0 here.
        assert served.host == LOOPBACK_HOST

        # And nothing on this host's own routable addresses answers on that port.
        routable = {
            str(info[4][0])
            for info in socket.getaddrinfo(
                socket.gethostname(), served.port, socket.AF_INET, socket.SOCK_STREAM
            )
        } - {LOOPBACK_HOST}
        for address in sorted(routable):
            with pytest.raises(OSError):
                socket.create_connection((address, served.port), timeout=2).close()
    finally:
        served.shutdown()

    # The port is free again, which is the observable half of a clean shutdown.
    with pytest.raises(OSError):
        socket.create_connection((LOOPBACK_HOST, served.port), timeout=2).close()
