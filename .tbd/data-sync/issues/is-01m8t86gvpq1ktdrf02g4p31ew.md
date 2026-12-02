---
type: is
id: is-01m8t86gvpq1ktdrf02g4p31ew
title: Handle attached cover art during local MP4 acquisition
kind: bug
status: open
priority: 3
version: 1
labels: []
dependencies: []
created_at: 2026-12-02T02:09:07.444Z
updated_at: 2026-12-02T02:09:07.444Z
---
Pre-existing Kash LocalFileMedia issue found during product review. A local MP4 with AAC and an attached MJPEG picture fails its ffmpeg conversion before Deep Transcribe can inspect the stream. Kash maps the picture and tries to encode it as h264; FFmpeg 7.1.1 rejects the resulting attached picture in the MP4 container. Reproduce with a one-second AAC MP4, add a color JPEG with -disposition:v attached_pic, and pass the resulting file to LocalFileMedia. Plain AAC-only MP4, ordinary H.264/AAC video, and post-acquisition V:0 checks passed. Investigate excluding attached pictures during local acquisition in Kash.
