#!/usr/bin/env python3
"""
Print/save each scene's target duration for manual scene-video production.

Reads an existing project's 05_scene_map.json and reports how long each
scene's video clip should be if you're creating it by hand. Also creates
the scene_videos/ folder (if missing) and writes a DURATIONS.txt reference
file into it.

Save your manual clips as:
    projects/<project>/output/scene_videos/<scene_name>.mp4
(or .mov / .webm / .mkv), matching the scene names shown below — same
one-to-one naming convention as the manual images/ folder.

Manual videos don't need to match the duration exactly: RendererEngine
loops shorter clips or trims longer ones to fit automatically. Matching
it closely just avoids visible looping or lost footage.

Usage:
    python scene_video_durations.py --project taoism-alan-watts

Note: if you're running the pipeline with --mode manual, main.py already
writes this reference automatically when it pauses after prompt
generation — you only need to run this manually to regenerate it.
"""

import argparse
import json
import re
import sys
from pathlib import Path

from shared.scene_video_reference import write_scene_video_reference

PROJECT_NAME_RE = re.compile(r"^[A-Za-z0-9_-]+$")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Show target scene durations for manual scene-video production"
    )
    parser.add_argument("--project", required=True, help="Project name")
    args = parser.parse_args()

    if not PROJECT_NAME_RE.match(args.project):
        print(
            f"❌ Invalid --project '{args.project}': only letters, numbers, "
            "hyphens, and underscores are allowed."
        )
        sys.exit(1)

    output_dir = Path(f"projects/{args.project}/output")
    scene_map_path = output_dir / "05_scene_map.json"
    if not scene_map_path.exists():
        print(f"❌ Scene map not found: {scene_map_path}")
        print("   Run the pipeline at least through the scene planning stage first.")
        sys.exit(1)

    with open(scene_map_path, "r") as f:
        scene_map = json.load(f)

    scenes = scene_map.get("scenes", [])
    if not scenes:
        print("❌ Scene map contains no scenes.")
        sys.exit(1)

    print(f"\n{'='*60}")
    print(f"Scene video durations — {args.project}")
    print(f"{'='*60}\n")

    for scene in scenes:
        beat_name = scene.get("beat_name", "unknown")
        duration = scene.get("duration", 0.0)
        action = scene.get("action", "")
        print(f"{beat_name:<20} {duration:>6.2f}s   {action}")

    total_duration = scene_map.get("total_duration", 0.0)
    print(f"\nTotal video duration: {total_duration:.2f}s")

    durations_path = write_scene_video_reference(scene_map, output_dir)
    scene_videos_dir = durations_path.parent

    print(f"\n✓ Reference saved to {durations_path}")
    print(f"✓ Drop your manual clips into {scene_videos_dir}/\n")


if __name__ == "__main__":
    main()
