# pyright: reportPrivateUsage=false

import subprocess
from pathlib import Path

import pytest
from kash.exec import kash_runtime
from kash.model import Format, Item, ItemType
from kash.utils.common.url import Url
from kash.workspaces import current_ws

from deep_transcribe import transcribe_commands

pytestmark = pytest.mark.filterwarnings("ignore::pytest.PytestUnknownMarkWarning")


def _recording(path: Path, *, video: bool) -> None:
    video_args = ["-f", "lavfi", "-i", "color=c=blue:s=160x90:r=10"] if video else []
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            *video_args,
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=1000:sample_rate=16000",
            "-t",
            "1",
            "-c:a",
            "aac",
            *(["-c:v", "libx264"] if video else []),
            str(path),
        ],
        check=True,
    )


def _transcript(source_path: Path) -> tuple[Item, Item]:
    ws = current_ws()
    source = Item(type=ItemType.resource, format=Format.url, url=Url(source_path.as_uri()))
    ws.save(source)
    transcript = source.derived_copy(
        type=ItemType.doc,
        format=Format.md_html,
        body=(
            'A paragraph. <span class="citation timestamp-link" data-timestamp="0.2">'
            f'<a href="{source.url}">00:00</a></span>\n'
        ),
    )
    ws.save(transcript)
    return source, transcript


def test_existing_frame_cache_survives_evicted_media(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from kash.kits.media.actions.transcribe import insert_frame_captures as frames
    from kash.utils.file_utils.file_formats_model import MediaType
    from kash.web_content import file_cache_utils

    source_path = tmp_path / "recording.mp4"
    _recording(source_path, video=True)
    with kash_runtime(tmp_path / "workspace"):
        source, transcript = _transcript(source_path)
        # Populate the original Kash action's cache, as an earlier version would.
        original = frames.insert_frame_captures(transcript)
        assert original.body and '<img class="frame-capture"' in original.body
        cached_media = file_cache_utils.cache_resource(source)[MediaType.video]
        assert cached_media != source_path
        cached_media.unlink()

        def offline(*_args: object, **_kwargs: object) -> None:
            pytest.fail("A cached frame action must not acquire or probe media")

        monkeypatch.setattr(file_cache_utils, "cache_resource", offline)
        monkeypatch.setattr(frames, "cache_resource", offline)
        monkeypatch.setattr(transcribe_commands, "check_frame_capture_space", offline)
        monkeypatch.setattr(subprocess, "run", offline)
        reused = transcribe_commands._capture_video_frames(transcript)

    assert reused.store_path == original.store_path
    assert reused.body == original.body
    assert not cached_media.exists()


@pytest.mark.parametrize("video", [False, True])
def test_frame_capture_checks_actual_mp4_streams(tmp_path: Path, video: bool) -> None:
    # Pytest can reuse a passing parameter case's tmp_path; Kash retains file stores
    # by absolute path, so each case needs a distinct workspace and source identity.
    source_path = tmp_path / f"recording-{video}.mp4"
    _recording(source_path, video=video)
    workspace = tmp_path / f"workspace-{video}"
    with kash_runtime(workspace):
        _source, transcript = _transcript(source_path)
        captured = transcribe_commands._capture_video_frames(transcript)
        if video:
            assert captured.body and '<img class="frame-capture"' in captured.body
            assert list((workspace / "docs").rglob("*.jpg"))
        else:
            assert captured is transcript
            assert not list(workspace.rglob("*.jpg"))


def test_video_stream_probe_excludes_attached_cover_art(tmp_path: Path) -> None:
    audio_path = tmp_path / "audio.mp4"
    _recording(audio_path, video=False)
    source_path = tmp_path / "audio-with-cover.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(audio_path),
            "-f",
            "lavfi",
            "-i",
            "color=c=blue:s=160x90",
            "-map",
            "0:a",
            "-map",
            "1:v",
            "-c:a",
            "copy",
            "-c:v",
            "mjpeg",
            "-frames:v",
            "1",
            "-disposition:v",
            "attached_pic",
            str(source_path),
        ],
        check=True,
    )
    assert not transcribe_commands._has_video_stream(source_path)


def test_frame_capture_keeps_decoder_errors_visible(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from kash.kits.media.actions.transcribe import insert_frame_captures as frames
    from kash.utils.errors import ContentError

    source_path = tmp_path / "recording.mp4"
    _recording(source_path, video=True)

    def broken_decoder(*_args: object, **_kwargs: object) -> list[Path]:
        raise ContentError("Synthetic video decoder failure")

    monkeypatch.setattr(frames, "capture_frames", broken_decoder)
    with kash_runtime(tmp_path / "workspace"):
        _source, transcript = _transcript(source_path)
        with pytest.raises(ContentError, match="Synthetic video decoder failure"):
            transcribe_commands._capture_video_frames(transcript)


def test_frame_capture_keeps_real_probe_errors_visible(tmp_path: Path) -> None:
    source_path = tmp_path / "broken.mp4"
    source_path.write_bytes(b"not a valid MP4")
    with kash_runtime(tmp_path / "workspace"):
        _source, transcript = _transcript(source_path)
        with pytest.raises(subprocess.CalledProcessError):
            transcribe_commands._capture_video_frames(transcript)
