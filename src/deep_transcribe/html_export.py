"""
Write the exported page under a name the user chose, with its images beside it.

The workspace names its export after the step that produced it (`watch_1_2.html`), which
is right for a cache and wrong for a file someone is going to keep, send, or publish. The
copy at PATH is the same page; only its name and its sidematter folder change. The
workspace export stays where it is, because reruns and `--export-only` read and rewrite
the workspace, not this copy.

The sidematter folder sits beside a file the user named, where a folder of their own may
already be, so it is only ever replaced when it carries the marker this module writes.
"""

import json
import logging
import os
import re
import secrets
import shutil
from collections.abc import Callable
from filecmp import cmp
from html import escape, unescape
from html.parser import HTMLParser
from pathlib import Path
from typing import override
from urllib.parse import quote, unquote, urlsplit

from strif import atomic_output_file

log = logging.getLogger(__name__)

HTML_SUFFIXES = (".html", ".htm")

ASSETS_MARKER = "deep-transcribe-assets.json"
"""
The file that marks an assets folder as one this module wrote.

Only a folder holding it is ever replaced, so a folder of the user's own that happens to
have the same name is never deleted. It is not a dotfile, because the published examples
may contain none, and the page never references it.
"""

URL_ATTRIBUTES = frozenset({"src", "href", "srcset", "poster"})
"""The attributes whose values are URLs that can point into an assets folder."""

# A relative reference into a sidematter folder, e.g. `watch_1_2.assets/frame_0003.jpg`,
# matched from the start of a URL. The folder name cannot hold `:` or `/`, so an absolute
# or scheme-qualified URL never matches.
_ASSET_URL = re.compile(r"(?P<prefix>[A-Za-z0-9][A-Za-z0-9._-]*\.assets)/(?P<rest>.*)", re.DOTALL)

# The places a reference can be: a start tag's attributes, and the string values of a
# JSON data block (the transcript index lists each frame's image). Comments, and the raw
# text of other scripts and of styles, are passed over, as is everything between tags,
# which is the visible text.
_TAG_ATTRIBUTES = r"(?:[^>\"']|\"[^\"]*\"|'[^']*')*"
_MARKUP = re.compile(
    r"<!--.*?-->"
    rf"|<(?P<raw>script|style)\b(?P<raw_attrs>{_TAG_ATTRIBUTES})>(?P<raw_text>.*?)</(?P=raw)\s*>"
    rf"|<[A-Za-z][^\s/>]*(?P<attrs>{_TAG_ATTRIBUTES})>",
    re.IGNORECASE | re.DOTALL,
)
_ATTRIBUTE = re.compile(
    r"""(?P<name>[^\s"'>/=]+)(?:\s*=\s*(?P<value>"[^"]*"|'[^']*'|[^\s"'>]+))?"""
)
_JSON_STRING = re.compile(r'"(?:[^"\\]|\\.)*"', re.DOTALL)
# One image candidate's URL in a `srcset`: it may hold commas, but not start or end with
# one, since those separate the candidates.
_SRCSET_URL = re.compile(r"(?:^|,)\s*(?P<url>[^\s,](?:\S*[^\s,])?)")
# What an unquoted attribute value cannot hold.
_UNQUOTED_UNSAFE = re.compile(r"[\s\"'=<>`]")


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
    A folder at that name that this function did not write is never touched: the export
    stops with `HtmlExportError` before writing anything. Returns the absolute destination.
    """
    source = html.expanduser().absolute()
    destination = destination.expanduser().absolute()
    if destination.suffix.lower() not in HTML_SUFFIXES:
        raise HtmlExportError(f"--html must name a .html file, not {destination.name}")
    if _same_path(destination, source):
        raise HtmlExportError(f"--html names the workspace export itself: {destination}")
    target_assets = assets_dir_for(destination)
    if any(_same_path(target_assets, kept) for kept in (assets_dir_for(source), source.parent)):
        raise HtmlExportError(f"--html would overwrite the workspace's assets: {target_assets}")
    _check_replaceable(target_assets)

    text = source.read_text(encoding="utf-8")
    references: set[tuple[str, str]] = set()

    def collect(url: str) -> None:
        reference = _asset_reference(url)
        if reference is not None:
            references.add(reference)

    _map_references(text, collect)
    destination.parent.mkdir(parents=True, exist_ok=True)

    copied: set[tuple[str, str]] = set()
    staged = _staging_dir(destination.parent, target_assets.name)
    try:
        origins: dict[Path, Path] = {}
        for prefix, rest in sorted(references):
            found = source.parent / prefix / rest
            copy = staged / rest
            # Only plain paths inside the folder: a reference must never copy from, or
            # write to, anywhere outside it, on any platform's idea of a path.
            if not _is_plain_relative(rest) or not copy.resolve().is_relative_to(staged.resolve()):
                log.warning("Skipping a reference that leaves its folder: %s/%s", prefix, rest)
                continue
            if rest.casefold() == ASSETS_MARKER.casefold():
                raise HtmlExportError(f"The page references a file named {ASSETS_MARKER}: {found}")
            if not found.is_file():
                log.warning("The page references an asset that is not there: %s", found)
                continue
            if copy.exists():
                # Two source folders hold a file of the same name. Identical bytes can
                # share the copy; different ones cannot both live at one path.
                if copy.is_file() and cmp(found, copy, shallow=False):
                    copied.add((prefix, rest))
                    continue
                raise HtmlExportError(
                    f"Two different assets would both be written to {target_assets / rest}: "
                    f"{origins.get(copy, copy)} and {found}"
                )
            try:
                copy.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(found, copy)
            except OSError as error:
                raise HtmlExportError(
                    f"Could not place {found} at {target_assets / rest}: {error}"
                ) from error
            origins[copy] = found
            copied.add((prefix, rest))
        if copied:
            (staged / ASSETS_MARKER).write_text(_marker_text(destination), encoding="utf-8")
        _replace_dir(staged if copied else None, target_assets)
    finally:
        shutil.rmtree(staged, ignore_errors=True)

    new_prefix = quote(target_assets.name)

    def repoint(url: str) -> str | None:
        match = _ASSET_URL.match(url)
        if match is None or _asset_reference(url) not in copied:
            return None
        return f"{new_prefix}/{match['rest']}"

    text = _map_references(text, repoint)
    with atomic_output_file(destination, tmp_suffix=destination.suffix) as staged_page:
        staged_page.write_text(text, encoding="utf-8")

    # A broken reference into an assets folder is an export bug, so it fails the export.
    # Any other relative link (a model-written `www.example.com` or `/about`) was broken
    # in the source page too, so it only earns a warning.
    missing = unresolved_references(destination)
    broken_assets = [
        ref for ref in missing if ref.startswith(f"{new_prefix}/") or _ASSET_URL.match(ref)
    ]
    if broken_assets:
        raise HtmlExportError(
            f"{len(broken_assets)} asset references in {destination} do not resolve: "
            + ", ".join(broken_assets[:5])
        )
    if missing:
        log.warning(
            "%s relative links in %s do not resolve: %s",
            len(missing),
            destination,
            ", ".join(missing[:5]),
        )
    log.info("Wrote %s with %s assets in %s", destination, len(copied), target_assets)
    return destination


def _same_path(a: Path, b: Path) -> bool:
    """
    Whether two paths name one file or folder: the same resolved path, or, when both
    exist, the same file by identity. Identity catches what string comparison misses: a
    case variant on a case-insensitive filesystem, and a hard link.
    """
    if a.resolve() == b.resolve():
        return True
    try:
        return os.path.samefile(a, b)
    except OSError:
        return False


def _is_plain_relative(rest: str) -> bool:
    """A forward-slash path of ordinary names: no `..`, no drive, no backslash."""
    if any(char in rest for char in "\\:\0"):
        return False
    return all(part not in ("", ".", "..") for part in rest.split("/"))


def _asset_reference(url: str) -> tuple[str, str] | None:
    """
    The assets folder and the file path inside it that a URL names, decoded, or None when
    the URL does not point into an assets folder.
    """
    match = _ASSET_URL.match(url)
    if match is None:
        return None
    path = re.split(r"[?#]", match["rest"], maxsplit=1)[0]
    return match["prefix"], unquote(path)


def _map_references(text: str, visit: Callable[[str], str | None]) -> str:
    """
    Pass every URL in the page's URL attributes, and every string in its JSON data
    blocks, to `visit`, decoded. A string it returns replaces that URL, encoded for where
    it sits; None leaves it as it was. Visible text is never visited.
    """

    def in_attribute(attribute: re.Match[str]) -> str:
        value = attribute["value"]
        if value is None or attribute["name"].lower() not in URL_ATTRIBUTES:
            return attribute[0]
        quote_char = value[0] if value[0] in "\"'" else ""
        raw = value[1:-1] if quote_char else value
        decoded = unescape(raw)
        if attribute["name"].lower() == "srcset":
            replaced = _SRCSET_URL.sub(lambda m: _replace_in(m, "url", visit), decoded)
        else:
            replaced = visit(decoded.strip())
        if replaced is None or replaced == decoded:
            return attribute[0]
        encoded = escape(replaced, quote=True)
        if not quote_char and _UNQUOTED_UNSAFE.search(encoded):
            quote_char = '"'
        start = attribute.start("value") - attribute.start()
        return f"{attribute[0][:start]}{quote_char}{encoded}{quote_char}"

    def in_json(string: re.Match[str]) -> str:
        try:
            decoded = json.loads(string[0])
        except ValueError:
            return string[0]
        replaced = visit(decoded)
        if replaced is None:
            return string[0]
        # Kept from closing the script element it sits in.
        return json.dumps(replaced).replace("</", "<\\/")

    def in_markup(markup: re.Match[str]) -> str:
        whole = markup[0]
        if markup["raw"] is not None:
            if markup["raw"].lower() != "script" or not _is_json_type(markup["raw_attrs"]):
                return whole
            group, new = "raw_text", _JSON_STRING.sub(in_json, markup["raw_text"])
        elif markup["attrs"] is not None:
            group, new = "attrs", _ATTRIBUTE.sub(in_attribute, markup["attrs"])
        else:
            return whole
        start, end = markup.start(group) - markup.start(), markup.end(group) - markup.start()
        return f"{whole[:start]}{new}{whole[end:]}"

    return _MARKUP.sub(in_markup, text)


def _replace_in(match: re.Match[str], group: str, visit: Callable[[str], str | None]) -> str:
    """`match` with its `group` replaced by what `visit` returns for it, if anything."""
    replaced = visit(match[group])
    if replaced is None:
        return match[0]
    start, end = match.start(group) - match.start(), match.end(group) - match.start()
    return f"{match[0][:start]}{replaced}{match[0][end:]}"


def _is_json_type(attributes: str) -> bool:
    """Whether a script tag's attributes declare a JSON data block."""
    for attribute in _ATTRIBUTE.finditer(attributes):
        if attribute["name"].lower() == "type" and attribute["value"] is not None:
            value = attribute["value"].strip("\"'")
            return unescape(value).strip().lower() == "application/json"
    return False


def _staging_dir(parent: Path, name: str) -> Path:
    """
    A new, empty folder beside the target to build the assets in.

    Made with `mkdir`, so it gets the permissions the user's umask gives any new folder;
    `mkdtemp` would make it private to the owner, and the rename would carry that over.
    """
    staged = parent / f".{name[:64]}.{secrets.token_hex(8)}.staging"
    staged.mkdir()
    return staged


def _marker_text(page: Path) -> str:
    return (
        json.dumps(
            {
                "note": (
                    "Written by deep-transcribe --html. The next export of the page "
                    "replaces this folder."
                ),
                "page": page.name,
            },
            indent=2,
        )
        + "\n"
    )


def _check_replaceable(target: Path) -> None:
    """Refuse unless `target` is absent or an assets folder this module wrote."""
    if target.is_symlink() or (target.exists() and not target.is_dir()):
        raise HtmlExportError(f"Expected a folder of page assets, found something else: {target}")
    marker = target / ASSETS_MARKER
    if target.exists() and (marker.is_symlink() or not marker.is_file()):
        raise HtmlExportError(
            f"{target} already exists and was not written by deep-transcribe --html, so it "
            "is left alone. Move or delete it, or choose another PATH."
        )


def _replace_dir(new: Path | None, target: Path) -> None:
    """
    Put `new` at `target`, or clear `target` when `new` is None.

    Only a `target` this module wrote is ever cleared. The old folder is moved aside
    before the new one goes in, so a failure leaves either the old folder or the new one
    in place, never a half-merged mix of both.
    """
    _check_replaceable(target)
    retired = None
    if target.exists():
        retired = target.with_name(f".{target.name[:64]}.old-{os.getpid()}")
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
    """
    The URL attribute values of every element, and the asset paths in JSON data blocks,
    leaving other scripts and styles alone.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.references: list[str] = []
        self._in_json: bool = False

    @override
    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for name, value in attrs:
            if not value or name not in URL_ATTRIBUTES:
                continue
            if name == "srcset":
                self.references.extend(m["url"] for m in _SRCSET_URL.finditer(value))
            else:
                self.references.append(value.strip())
        if tag == "script":
            types = [value for name, value in attrs if name == "type"]
            self._in_json = bool(types) and (types[0] or "").strip().lower() == "application/json"

    @override
    def handle_endtag(self, tag: str) -> None:
        if tag == "script":
            self._in_json = False

    @override
    def handle_data(self, data: str) -> None:
        if not self._in_json:
            return
        for string in _JSON_STRING.finditer(data):
            try:
                value = json.loads(string[0])
            except ValueError:
                continue
            if isinstance(value, str) and _ASSET_URL.match(value):
                self.references.append(value)


def unresolved_references(page: Path) -> list[str]:
    """
    The relative URLs in `page` (in `src`, `href`, `srcset`, and `poster`, and asset paths
    in JSON data blocks) that name no file beside it.

    Absolute URLs, protocol-relative URLs, `data:` and similar schemes, and in-page
    fragments are not files and are skipped.
    """
    collector = _ReferenceCollector()
    collector.feed(page.read_text(encoding="utf-8"))
    collector.close()
    missing: list[str] = []
    for reference in collector.references:
        parts = urlsplit(reference)
        if parts.scheme or parts.netloc or not parts.path:
            continue
        if not (page.parent / unquote(parts.path)).exists():
            missing.append(reference)
    return missing
