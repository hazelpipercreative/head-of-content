#!/usr/bin/env python3
"""
Build an input file for analyze_videos.py from videos already on disk.

No scraper and no paid API are involved: point this at a folder of video
files and it writes the JSON that analyze_videos.py --platform local reads.

Captions are optional. For a video named clip.mp4, a sibling clip.txt is
read as its caption, so the analysis knows what the post actually said.
"""

import argparse
import json
from pathlib import Path

VIDEO_SUFFIXES = {".mp4", ".m4v", ".mov", ".webm", ".mpeg", ".mpg", ".avi", ".wmv", ".3gp"}


def find_videos(folder: Path, recursive: bool = False) -> list[Path]:
    """Return every video file in folder, sorted by name."""
    walker = folder.rglob("*") if recursive else folder.glob("*")
    return sorted(p for p in walker if p.is_file() and p.suffix.lower() in VIDEO_SUFFIXES)


def read_caption(video: Path) -> str:
    """Read a sidecar .txt caption next to the video, if one exists."""
    sidecar = video.with_suffix(".txt")
    if sidecar.is_file():
        return sidecar.read_text(encoding="utf-8", errors="replace").strip()
    return ""


def build_entries(videos: list[Path], source: str) -> list[dict]:
    """Turn video paths into records analyze_videos.py can read."""
    entries = []
    for video in videos:
        entries.append({
            "id": video.stem,
            "videoPath": str(video.resolve()),
            "caption": read_caption(video),
            "username": source,
            "url": str(video.resolve()),
        })
    return entries


def main():
    parser = argparse.ArgumentParser(
        description="Build analyze_videos.py input from local video files")
    parser.add_argument("folder", help="Folder holding the video files")
    parser.add_argument("--output", "-o", required=True, help="Output JSON file")
    parser.add_argument("--source", "-s", default="local",
                        help="Label for where these came from, e.g. a handle or client name")
    parser.add_argument("--recursive", "-r", action="store_true",
                        help="Also search subfolders")

    args = parser.parse_args()

    folder = Path(args.folder).expanduser()
    if not folder.is_dir():
        raise SystemExit(f"Not a folder: {folder}")

    videos = find_videos(folder, args.recursive)
    if not videos:
        raise SystemExit(f"No video files found in {folder}")

    entries = build_entries(videos, args.source)

    output = Path(args.output).expanduser()
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w") as f:
        json.dump(entries, f, indent=2)

    captioned = sum(1 for e in entries if e["caption"])
    print(f"Found {len(entries)} videos in {folder}")
    verb = "has" if captioned == 1 else "have"
    print(f"  {captioned} {verb} a caption from a sidecar .txt file")
    print(f"Wrote {output}")
    print()
    print("Next:")
    print(f"  python3 .claude/skills/video-content-analyzer/scripts/analyze_videos.py \\")
    print(f"    --input {output} --output video-analysis.json --platform local -n {len(entries)}")


if __name__ == "__main__":
    main()
