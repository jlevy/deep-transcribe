"""
`--html PATH` writes the workspace's page under a chosen name, with its images in a
sibling `<stem>.assets/` folder. A copy whose references point at the old folder name
loads with every frame broken, so the references are checked on disk, not as strings.
"""

from pathlib import Path

import pytest

from deep_transcribe.html_export import (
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
    assert sorted(p.name for p in assets.iterdir()) == ["frame_0000.jpg"]
    assert (assets / "frame_0000.jpg").read_bytes() == b"zero again"
    assert unresolved_references(destination) == []
    # Nothing staged or retired is left beside the page.
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "transcript.assets",
        "transcript.html",
        "ws",
    ]


def test_a_page_without_assets_clears_a_stale_folder(tmp_path: Path) -> None:
    source = tmp_path / "exports" / "watch_1.html"
    source.parent.mkdir()
    source.write_text("<html><body><p>No frames.</p></body></html>", encoding="utf-8")
    destination = tmp_path / "page.html"
    stale = tmp_path / "page.assets"
    stale.mkdir()
    (stale / "frame_0009.jpg").write_bytes(b"old")

    export_html(source, destination)

    assert not stale.exists()
    assert destination.read_text(encoding="utf-8") == source.read_text(encoding="utf-8")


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
        "frame_0000.jpg"
    ]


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
