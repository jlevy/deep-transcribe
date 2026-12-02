"""
Write the exported page under a name the user chose, with its images beside it.

The workspace names its export after the step that produced it (`watch_1_2.html`), which
is right for a cache and wrong for a file someone is going to keep, send, or publish. The
copy at PATH is the same page; only its name and its sidematter folder change. The
workspace export stays where it is, because reruns and `--export-only` read and rewrite
the workspace, not this copy.
"""

import logging
import os
import re
import shutil
from html.parser import HTMLParser
from pathlib import Path
from tempfile import mkdtemp
from typing import override
from urllib.parse import unquote, urlsplit

from strif import atomic_output_file

log = logging.getLogger(__name__)

HTML_SUFFIXES = (".html", ".htm")

# A relative reference into a sidematter folder, quoted or (after minification) bare,
# e.g. `watch_1_2.assets/frame_0003.jpg`. The leading guard keeps it from starting in the
# middle of a longer name or an absolute URL's path.
_ASSET_REF = re.compile(
    r"(?<![\w./-])(?P<prefix>[A-Za-z0-9][A-Za-z0-9._-]*\.assets)/(?P<rest>[^\"'\s<>()?#]+)"
)


class HtmlExportError(Exception):
    """The page could not be written at the requested path."""


def assets_dir_for(page: Path) -> Path:
    """The sidematter folder for a page at `page`: `<stem>.assets` beside it."""
    return page.with_name(f"{page.stem}.assets")


def export_html(html: Path, destination: Path) -> Path:
    """
    Copy the exported page to `destination` and its referenced assets to the sibling
    `<stem>.assets/`, repointing the page's references at the new folder.

    Safe to repeat: the page is replaced atomically, and the assets folder is rebuilt from
    what the page references now, so a frame dropped since the last run does not linger.
    Returns the absolute destination.
    """
    source = html.expanduser().absolute()
    destination = destination.expanduser().absolute()
    if destination.suffix.lower() not in HTML_SUFFIXES:
        raise HtmlExportError(f"--html must name a .html file, not {destination.name}")
    if destination.resolve() == source.resolve():
        raise HtmlExportError(f"--html names the workspace export itself: {destination}")
    target_assets = assets_dir_for(destination)
    if target_assets.resolve() in {
        assets_dir_for(source).resolve(),
        source.parent.resolve(),
    }:
        raise HtmlExportError(f"--html would overwrite the workspace's assets: {target_assets}")

    text = source.read_text(encoding="utf-8")
    references = {(m["prefix"], unquote(m["rest"])) for m in _ASSET_REF.finditer(text)}
    destination.parent.mkdir(parents=True, exist_ok=True)

    staged = Path(mkdtemp(prefix=f".{target_assets.name}.", dir=destination.parent))
    try:
        copied = 0
        for prefix, rest in sorted(references):
            # Only plain paths inside the folder; text that merely looks like a reference
            # must never copy from, or write to, anywhere outside it.
            if any(part in ("", ".", "..") for part in rest.split("/")):
                continue
            found = source.parent / prefix / rest
            if not found.is_file():
                log.warning("The page references an asset that is not there: %s", found)
                continue
            copy = staged / rest
            copy.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(found, copy)
            copied += 1
        _replace_dir(staged if copied else None, target_assets)
    finally:
        shutil.rmtree(staged, ignore_errors=True)

    for prefix in sorted({prefix for prefix, _ in references}):
        text = re.sub(rf"(?<![\w./-]){re.escape(prefix)}/", f"{target_assets.name}/", text)
    with atomic_output_file(destination, tmp_suffix=destination.suffix) as staged_page:
        staged_page.write_text(text, encoding="utf-8")

    missing = unresolved_references(destination)
    if missing:
        log.warning(
            "%s relative references in %s do not resolve: %s",
            len(missing),
            destination,
            ", ".join(missing[:5]),
        )
    log.info("Wrote %s with %s assets in %s", destination, copied, target_assets)
    return destination


def _replace_dir(new: Path | None, target: Path) -> None:
    """
    Put `new` at `target`, or clear `target` when `new` is None.

    The old folder is moved aside before the new one goes in, so a failure leaves either
    the old folder or the new one in place, never a half-merged mix of both.
    """
    if target.is_symlink() or target.is_file():
        raise HtmlExportError(f"Expected a folder of page assets, found something else: {target}")
    retired = None
    if target.exists():
        retired = target.with_name(f".{target.name}.old-{os.getpid()}")
        shutil.rmtree(retired, ignore_errors=True)
        target.rename(retired)
    try:
        if new is not None:
            new.rename(target)
    except BaseException:
        if retired is not None and not target.exists():
            retired.rename(target)
        raise
    if retired is not None:
        shutil.rmtree(retired, ignore_errors=True)


class _ReferenceCollector(HTMLParser):
    """The `src` and `href` values of every element, leaving scripts and styles alone."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.references: list[str] = []

    @override
    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for name, value in attrs:
            if name in ("src", "href") and value:
                self.references.append(value)


def unresolved_references(page: Path) -> list[str]:
    """
    The relative `src` and `href` values in `page` that name no file beside it.

    Absolute URLs, protocol-relative URLs, `data:` and similar schemes, and in-page
    fragments are not files and are skipped.
    """
    collector = _ReferenceCollector()
    collector.feed(page.read_text(encoding="utf-8"))
    missing: list[str] = []
    for reference in collector.references:
        parts = urlsplit(reference)
        if parts.scheme or parts.netloc or not parts.path:
            continue
        if not (page.parent / unquote(parts.path)).exists():
            missing.append(reference)
    return missing
