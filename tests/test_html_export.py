"""
`--html PATH` writes the workspace's page under a chosen name, with its images in a
sibling `<stem>.assets/` folder. A copy whose references point at the old folder name
loads with every frame broken, so the references are checked on disk, not as strings.
"""

import json
import os
import stat
from html.parser import HTMLParser
from pathlib import Path
from typing import override
from urllib.parse import unquote

import pytest

from deep_transcribe.html_export import (
    ASSETS_MARKER,
    HtmlExportError,
    assets_dir_for,
    export_html,
    unresolved_references,
)


def _workspace_export(exports: Path, frames: dict[str, bytes]) -> Path:
    """A page laid out the way the workspace writes one: `watch_1_2.html` plus assets."""
    assets = exports / "watch_1_2.assets"
    assets.mkdir(parents=True)
    for name, data in frames.items():
        (assets / name).write_bytes(data)
    images = "".join(
        # Quoted and, as minification leaves some, unquoted attribute values.
        f'<img src="watch_1_2.assets/{name}" alt="Frame">'
        if i % 2 == 0
        else f"<img src=watch_1_2.assets/{name} alt=Frame>"
        for i, name in enumerate(frames)
    )
    page = exports / "watch_1_2.html"
    page.write_text(
        "<html><head><script>link.href = target; const n = 'x.assets/y.jpg';</script></head>"
        f'<body><a href="#top">Top</a><a href="https://www.youtube.com/watch?v=abcdefghijk">'
        f"Video</a>{images}</body></html>",
        encoding="utf-8",
    )
    return page


def test_the_page_lands_at_path_with_a_renamed_assets_folder(tmp_path: Path) -> None:
    source = _workspace_export(
        tmp_path / "ws" / "exports", {"frame_0000.jpg": b"zero", "frame_0001.jpg": b"one"}
    )
    destination = tmp_path / "share" / "snl-hotel-check-in-transcript.html"

    written = export_html(source, destination)

    assert written == destination
    html = destination.read_text(encoding="utf-8")
    assets = tmp_path / "share" / "snl-hotel-check-in-transcript.assets"
    assert assets_dir_for(destination) == assets
    assert (assets / "frame_0000.jpg").read_bytes() == b"zero"
    assert (assets / "frame_0001.jpg").read_bytes() == b"one"
    assert 'src="snl-hotel-check-in-transcript.assets/frame_0000.jpg"' in html
    assert "src=snl-hotel-check-in-transcript.assets/frame_0001.jpg" in html
    assert "watch_1_2.assets" not in html
    assert unresolved_references(destination) == []
    # The workspace export is a source, never a casualty.
    assert source.exists() and (source.parent / "watch_1_2.assets" / "frame_0000.jpg").exists()
    assert "watch_1_2.assets/frame_0000.jpg" in source.read_text(encoding="utf-8")


def test_a_rerun_replaces_the_page_and_rebuilds_its_assets(tmp_path: Path) -> None:
    exports = tmp_path / "ws" / "exports"
    source = _workspace_export(exports, {"frame_0000.jpg": b"zero", "frame_0001.jpg": b"one"})
    destination = tmp_path / "transcript.html"
    export_html(source, destination)

    # The next export dropped a frame and changed the other.
    (exports / "watch_1_2.assets" / "frame_0001.jpg").unlink()
    (exports / "watch_1_2.assets" / "frame_0000.jpg").write_bytes(b"zero again")
    source.write_text(
        '<html><body><img src="watch_1_2.assets/frame_0000.jpg"></body></html>', encoding="utf-8"
    )
    export_html(source, destination)

    assets = tmp_path / "transcript.assets"
    assert sorted(p.name for p in assets.iterdir()) == [ASSETS_MARKER, "frame_0000.jpg"]
    assert (assets / "frame_0000.jpg").read_bytes() == b"zero again"
    assert unresolved_references(destination) == []
    # Nothing staged or retired is left beside the page.
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "transcript.assets",
        "transcript.html",
        "ws",
    ]


def test_a_page_without_assets_clears_the_folder_an_earlier_export_wrote(
    tmp_path: Path,
) -> None:
    exports = tmp_path / "ws" / "exports"
    source = _workspace_export(exports, {"frame_0009.jpg": b"old"})
    destination = tmp_path / "page.html"
    export_html(source, destination)
    assert (tmp_path / "page.assets" / "frame_0009.jpg").exists()

    source.write_text("<html><body><p>No frames.</p></body></html>", encoding="utf-8")
    export_html(source, destination)

    assert not (tmp_path / "page.assets").exists()
    assert destination.read_text(encoding="utf-8") == source.read_text(encoding="utf-8")


@pytest.mark.parametrize("frames", [{"frame_0000.jpg": b"zero"}, {}], ids=["assets", "none"])
def test_a_folder_the_export_did_not_write_is_left_alone(
    tmp_path: Path, frames: dict[str, bytes]
) -> None:
    """
    `<stem>.assets/` beside PATH may be the user's own folder. Without the marker an
    earlier export leaves, it is not ours to replace, whether or not the page has assets,
    and nothing is written at all.
    """
    source = _workspace_export(tmp_path / "ws" / "exports", frames)
    destination = tmp_path / "share" / "talk.html"
    theirs = tmp_path / "share" / "talk.assets"
    theirs.mkdir(parents=True)
    (theirs / "notes.txt").write_text("mine")
    (theirs / "frame_0000.jpg").write_bytes(b"my own photo")

    with pytest.raises(HtmlExportError, match="was not written by deep-transcribe"):
        export_html(source, destination)

    assert (theirs / "notes.txt").read_text() == "mine"
    assert (theirs / "frame_0000.jpg").read_bytes() == b"my own photo"
    assert sorted(p.name for p in theirs.iterdir()) == ["frame_0000.jpg", "notes.txt"]
    assert sorted(p.name for p in theirs.parent.iterdir()) == ["talk.assets"]


def test_the_marker_is_a_plain_file_the_page_never_references(tmp_path: Path) -> None:
    source = _workspace_export(tmp_path / "ws" / "exports", {"frame_0000.jpg": b"zero"})
    destination = tmp_path / "talk.html"

    export_html(source, destination)

    marker = tmp_path / "talk.assets" / ASSETS_MARKER
    assert not ASSETS_MARKER.startswith(".")
    assert json.loads(marker.read_text(encoding="utf-8"))["page"] == "talk.html"
    assert ASSETS_MARKER not in destination.read_text(encoding="utf-8")


def test_text_that_only_looks_like_a_reference_reaches_nothing_outside(tmp_path: Path) -> None:
    exports = tmp_path / "ws" / "exports"
    source = _workspace_export(exports, {"frame_0000.jpg": b"zero"})
    (tmp_path / "secret.txt").write_text("private")
    source.write_text(
        source.read_text(encoding="utf-8") + "<p>see watch_1_2.assets/../../../secret.txt</p>",
        encoding="utf-8",
    )

    export_html(source, tmp_path / "out" / "page.html")

    assert sorted(p.name for p in (tmp_path / "out" / "page.assets").iterdir()) == [
        ASSETS_MARKER,
        "frame_0000.jpg",
    ]
    # Visible text keeps its words: only attribute values are references.
    assert "<p>see watch_1_2.assets/../../../secret.txt</p>" in (
        tmp_path / "out" / "page.html"
    ).read_text(encoding="utf-8")


def test_unresolved_references_skips_urls_and_fragments(tmp_path: Path) -> None:
    page = tmp_path / "page.html"
    (tmp_path / "page.assets").mkdir()
    (tmp_path / "page.assets" / "a b.jpg").write_bytes(b"x")
    page.write_text(
        '<a href="#s1">s</a><a href="https://example.com/x">x</a><img src="data:image/png;base64,AA">'
        '<img src="//cdn.example.com/y.png"><img src="page.assets/a%20b.jpg">'
        '<img src="page.assets/missing.jpg"><script>el.src = "nope.js";</script>',
        encoding="utf-8",
    )

    assert unresolved_references(page) == ["page.assets/missing.jpg"]


@pytest.mark.parametrize("name", ["watch_1_2.html", "page.pdf"])
def test_refuses_to_overwrite_the_workspace_export_or_write_a_non_html_name(
    tmp_path: Path, name: str
) -> None:
    source = _workspace_export(tmp_path / "exports", {"frame_0000.jpg": b"zero"})

    with pytest.raises(HtmlExportError):
        export_html(source, tmp_path / "exports" / name)

    assert (tmp_path / "exports" / "watch_1_2.assets" / "frame_0000.jpg").exists()


def test_a_real_export_with_frames_copies_cleanly(tmp_path: Path) -> None:
    """The page `format_results` writes, frames relocated and minified, copies intact."""
    from kash.exec import kash_runtime
    from kash.model import Format, Item, ItemType
    from kash.workspaces import current_ws
    from sidematter_format import Sidematter
    from strif import atomic_output_file

    from deep_transcribe.transcribe_commands import format_results

    with kash_runtime(tmp_path / "workspace"):
        ws = current_ws()
        frames_item = Item(type=ItemType.doc, format=Format.md_html, title="Transcript with frames")
        frames_assets = Sidematter(ws.assign_store_path(frames_item)).assets_dir
        frames_item.body = f'<p>Hello.</p><img src="{frames_assets.name}/frame.jpg" alt="Frame">'
        ws.save(frames_item)
        with atomic_output_file(frames_assets / "frame.jpg", make_parents=True) as tmp:
            tmp.write_bytes(b"frame")
        result_item = frames_item.derived_copy(type=ItemType.doc)
        ws.save(result_item)
        _, workspace_html = format_results(result_item, ws.base_dir)

    destination = tmp_path / "named" / "transcript-with-frames.html"
    export_html(workspace_html, destination)

    assert (tmp_path / "named" / "transcript-with-frames.assets" / "frame.jpg").read_bytes() == (
        b"frame"
    )
    assert unresolved_references(destination) == []
    assert unresolved_references(workspace_html) == []


class _Images(HTMLParser):
    """The decoded `src` of every image, the way a browser reads the attribute."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.sources: list[str] = []

    @override
    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "img":
            self.sources.extend(value or "" for name, value in attrs if name == "src")


def _image_sources(page: Path) -> list[str]:
    images = _Images()
    images.feed(page.read_text(encoding="utf-8"))
    return images.sources


@pytest.mark.parametrize(
    "stem",
    ["talk #3", 'Q&A "live"', "a\\1b", "two  spaces & more", "calf\u00e9 <b>"],
)
def test_an_unusual_page_name_gives_working_references(tmp_path: Path, stem: str) -> None:
    """
    The new folder name is URL-encoded and then HTML-escaped where it is inserted, so a
    `#` is not a fragment, a quote does not end the attribute, and a backslash is not a
    regex group reference.
    """
    exports = tmp_path / "ws" / "exports"
    source = _workspace_export(exports, {"frame_0000.jpg": b"zero", "frame_0001.jpg": b"one"})
    source.write_text(
        source.read_text(encoding="utf-8").replace(
            "</head>",
            '<script type="application/json" id="dt-transcript-index">'
            '{"frames":[{"uid":"f0","src":"watch_1_2.assets/frame_0000.jpg"}]}</script></head>',
        ),
        encoding="utf-8",
    )
    destination = tmp_path / "share" / f"{stem}.html"

    export_html(source, destination)

    assets = tmp_path / "share" / f"{stem}.assets"
    sources = _image_sources(destination)
    assert len(sources) == 2
    for src in sources:
        # What a browser would load, relative to the page.
        assert (destination.parent / unquote(src)).is_file(), src
        assert unquote(src).startswith(f"{stem}.assets/")
    assert sorted(p.name for p in assets.iterdir()) == [
        ASSETS_MARKER,
        "frame_0000.jpg",
        "frame_0001.jpg",
    ]
    assert unresolved_references(destination) == []
    html = destination.read_text(encoding="utf-8")
    index = html[html.index('{"frames"') : html.index("</script>", html.index('{"frames"'))]
    frame_src = json.loads(index)["frames"][0]["src"]
    assert (destination.parent / unquote(frame_src)).read_bytes() == b"zero"


def test_a_reference_that_does_not_resolve_after_export_is_an_error(tmp_path: Path) -> None:
    source = _workspace_export(tmp_path / "ws" / "exports", {"frame_0000.jpg": b"zero"})
    source.write_text(
        source.read_text(encoding="utf-8").replace(
            "</body>", '<img src="watch_1_2.assets/frame_0404.jpg"></body>'
        ),
        encoding="utf-8",
    )

    with pytest.raises(HtmlExportError, match="do not resolve: watch_1_2.assets/frame_0404.jpg"):
        export_html(source, tmp_path / "page.html")


@pytest.mark.parametrize("href", ["www.example.com/x", "/about", "notes.html"])
def test_a_broken_link_outside_the_assets_only_warns(
    tmp_path: Path, href: str, caplog: pytest.LogCaptureFixture
) -> None:
    source = _workspace_export(tmp_path / "ws" / "exports", {"frame_0000.jpg": b"zero"})
    source.write_text(
        source.read_text(encoding="utf-8").replace("</body>", f'<a href="{href}">x</a></body>'),
        encoding="utf-8",
    )

    destination = export_html(source, tmp_path / "page.html")

    assert (tmp_path / "page.assets" / "frame_0000.jpg").read_bytes() == b"zero"
    assert destination.exists()
    assert "relative links" in caplog.text and "do not resolve" in caplog.text


@pytest.mark.parametrize("umask", [0o022, 0o027, 0o002])
def test_the_assets_folder_gets_the_umask_permissions(tmp_path: Path, umask: int) -> None:
    source = _workspace_export(tmp_path / "ws" / "exports", {"frame_0000.jpg": b"zero"})
    previous = os.umask(umask)
    try:
        export_html(source, tmp_path / "page.html")
    finally:
        os.umask(previous)

    mode = stat.S_IMODE((tmp_path / "page.assets").stat().st_mode)
    assert mode == 0o777 & ~umask, oct(mode)


def _case_insensitive(directory: Path) -> bool:
    probe = directory / "CaseProbe"
    probe.touch()
    try:
        return (directory / "caseprobe").exists()
    finally:
        probe.unlink()


def test_a_case_variant_of_the_workspace_export_is_refused(tmp_path: Path) -> None:
    exports = tmp_path / "exports"
    source = _workspace_export(exports, {"frame_0000.jpg": b"zero"})
    if not _case_insensitive(exports):
        pytest.skip("this filesystem is case-sensitive")
    before = source.read_text(encoding="utf-8")

    with pytest.raises(HtmlExportError, match="workspace export itself"):
        export_html(source, exports / "WATCH_1_2.html")
    # Another suffix gives another page, but the same assets folder under another case.
    with pytest.raises(HtmlExportError, match="workspace's assets"):
        export_html(source, exports / "Watch_1_2.htm")

    assert source.read_text(encoding="utf-8") == before
    assert (exports / "watch_1_2.assets" / "frame_0000.jpg").read_bytes() == b"zero"
    assert not (exports / "Watch_1_2.htm").exists()


def test_a_hard_link_to_the_workspace_export_is_refused(tmp_path: Path) -> None:
    source = _workspace_export(tmp_path / "exports", {"frame_0000.jpg": b"zero"})
    linked = tmp_path / "linked.html"
    os.link(source, linked)

    with pytest.raises(HtmlExportError, match="workspace export itself"):
        export_html(source, linked)


def _two_folder_page(exports: Path, first: bytes, second: bytes) -> Path:
    for folder, data in (("a.assets", first), ("b.assets", second)):
        (exports / folder).mkdir(parents=True)
        (exports / folder / "f.jpg").write_bytes(data)
    page = exports / "watch_1.html"
    page.write_text('<img src="a.assets/f.jpg"><img src="b.assets/f.jpg">', encoding="utf-8")
    return page


def test_different_assets_with_one_name_collide(tmp_path: Path) -> None:
    source = _two_folder_page(tmp_path / "exports", b"one", b"two")

    with pytest.raises(HtmlExportError, match="Two different assets"):
        export_html(source, tmp_path / "page.html")

    assert not (tmp_path / "page.assets").exists()
    assert not (tmp_path / "page.html").exists()


def test_identical_assets_with_one_name_share_the_copy(tmp_path: Path) -> None:
    source = _two_folder_page(tmp_path / "exports", b"same", b"same")
    destination = tmp_path / "page.html"

    export_html(source, destination)

    assert _image_sources(destination) == ["page.assets/f.jpg", "page.assets/f.jpg"]
    assert unresolved_references(destination) == []


def test_only_attribute_references_to_copied_files_are_rewritten(tmp_path: Path) -> None:
    """
    Prose, comments, and ordinary scripts that mention an asset path keep their words; only
    `src`, `href`, `srcset`, and `poster` values naming a copied file move to the new folder.
    """
    exports = tmp_path / "ws" / "exports"
    source = _workspace_export(exports, {"frame_0000.jpg": b"zero", "frame_0001.jpg": b"one"})
    source.write_text(
        source.read_text(encoding="utf-8").replace(
            "</body>",
            "<p>Frames live in watch_1_2.assets/frame_0000.jpg and notes.assets/x.jpg.</p>"
            "<!-- watch_1_2.assets/frame_0001.jpg -->"
            '<img srcset="watch_1_2.assets/frame_0000.jpg 1x, watch_1_2.assets/frame_0001.jpg 2x">'
            '<video poster="watch_1_2.assets/frame_0001.jpg"></video>'
            '<a href="watch_1_2.assets/frame_0000.jpg">full size</a></body>',
        ),
        encoding="utf-8",
    )

    export_html(source, tmp_path / "page.html")

    html = (tmp_path / "page.html").read_text(encoding="utf-8")
    assert "<p>Frames live in watch_1_2.assets/frame_0000.jpg and notes.assets/x.jpg.</p>" in html
    assert "<!-- watch_1_2.assets/frame_0001.jpg -->" in html
    assert "const n = 'x.assets/y.jpg';" in html
    assert 'srcset="page.assets/frame_0000.jpg 1x, page.assets/frame_0001.jpg 2x"' in html
    assert 'poster="page.assets/frame_0001.jpg"' in html
    assert '<a href="page.assets/frame_0000.jpg">' in html
    assert unresolved_references(tmp_path / "page.html") == []


@pytest.mark.parametrize(
    "reference",
    [
        "watch_1_2.assets/..\\..\\secret.txt",
        "watch_1_2.assets/C:/secret.txt",
        "watch_1_2.assets/../../secret.txt",
        "watch_1_2.assets/%2e%2e/%2e%2e/secret.txt",
    ],
)
def test_a_reference_that_leaves_its_folder_copies_nothing(tmp_path: Path, reference: str) -> None:
    exports = tmp_path / "ws" / "exports"
    source = _workspace_export(exports, {"frame_0000.jpg": b"zero"})
    (tmp_path / "ws" / "secret.txt").write_text("private")
    source.write_text(
        source.read_text(encoding="utf-8").replace("</body>", f'<img src="{reference}"></body>'),
        encoding="utf-8",
    )

    with pytest.raises(HtmlExportError, match="do not resolve"):
        export_html(source, tmp_path / "out" / "page.html")

    copied = sorted(p.name for p in (tmp_path / "out").rglob("*"))
    assert "secret.txt" not in copied
