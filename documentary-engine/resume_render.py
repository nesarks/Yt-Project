#!/usr/bin/env python3
"""
Resume the documentary pipeline from an existing project's saved outputs.

Skips Research, Script, Voice, Timestamps, Scene Planning, and Prompt
Generation (all already on disk) and runs the remaining stages:
Image Generation → Caption Generation → Render.

Usage:
    python resume_render.py --project taoism-alan-watts
    python resume_render.py --project taoism-alan-watts --mode manual
    python resume_render.py --project taoism-alan-watts --mode automatic

Modes:
    flexible  (default) — per scene, prefers a manual scene video or image
              if present in output/images/ or output/scene_videos/, else
              generates via Pollinations.ai. Good for ad-hoc testing.
    automatic — ignores any manual files entirely; always generates fresh
              images via Pollinations.ai and renders Ken Burns clips.
    manual    — skips image generation entirely; REQUIRES a manual scene
              video for every scene (see scene_video_durations.py and
              06_prompts.json for what to create). Use this to finish a
              pipeline run that was started with `main.py --mode manual`.
"""

import argparse
import json
import re
import sys
from pathlib import Path

from image_gen.engine import ImageGenEngine
from caption_generator.engine import CaptionGeneratorEngine
from renderer.engine import RendererEngine

PROJECT_NAME_RE = re.compile(r"^[A-Za-z0-9_-]+$")
VALID_MODES = ("flexible", "automatic", "manual")

REQUIRED_FILES = ("04_timestamps.json", "05_scene_map.json", "06_prompts.json")


def load_json(path: Path) -> dict:
    if not path.exists():
        print(f"❌ Required file not found: {path}")
        print("   Run the full pipeline first with main.py to generate it.")
        sys.exit(1)
    with open(path, "r") as f:
        return json.load(f)


def save_json(data: dict, path: Path) -> None:
    with open(path, "w") as f:
        json.dump(data, f, indent=2)
    print(f"✓ Saved {path.name}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Resume documentary render from existing project outputs"
    )
    parser.add_argument("--project", required=True, help="Project name")
    parser.add_argument(
        "--mode",
        default="flexible",
        choices=VALID_MODES,
        help="flexible (default): manual override if present, else generate. "
        "automatic: always generate, ignore manual files. "
        "manual: require manual scene videos, skip image generation.",
    )
    args = parser.parse_args()

    if not PROJECT_NAME_RE.match(args.project):
        print(
            f"❌ Invalid --project '{args.project}': only letters, numbers, "
            "hyphens, and underscores are allowed."
        )
        sys.exit(1)

    output_dir = Path(f"projects/{args.project}/output")
    if not output_dir.exists():
        print(f"❌ Output directory not found: {output_dir}")
        sys.exit(1)

    for filename in REQUIRED_FILES:
        if not (output_dir / filename).exists():
            print(f"❌ Missing required file: {output_dir / filename}")
            print("   Run the full pipeline first with main.py to generate it.")
            sys.exit(1)

    voice_path = output_dir / "voice.mp3"
    if not voice_path.exists():
        print(f"❌ Missing narration audio: {voice_path}")
        sys.exit(1)

    print(f"\n{'='*60}")
    print(f"Resuming: {args.project} (mode: {args.mode})")
    print(f"{'='*60}\n")

    timestamps = load_json(output_dir / "04_timestamps.json")
    scene_map = load_json(output_dir / "05_scene_map.json")
    prompts = load_json(output_dir / "06_prompts.json")

    # Stage 7: Image Generation (skipped entirely in manual mode)
    print("🎨 Stage 7: Resolving images...")
    image_gen = ImageGenEngine()
    images = image_gen.run(prompts, str(output_dir), mode=args.mode)
    save_json(images, output_dir / "07_images.json")

    # Stage 8: Caption Generation
    print("💬 Stage 8: Generating captions...")
    caption_gen = CaptionGeneratorEngine()
    captions = caption_gen.run(timestamps, str(output_dir))
    save_json(captions, output_dir / "08_captions.json")

    # Stage 9: Render
    print("🎬 Stage 9: Rendering video...")
    renderer = RendererEngine()
    video_output_path = str(output_dir / "final.mp4")
    render = renderer.run(
        scene_map, images, captions, str(voice_path), video_output_path, mode=args.mode
    )
    save_json(render, output_dir / "09_render.json")

    print(f"\n{'='*60}")
    print("✅ Resume complete!")
    print(f"Video saved to: {video_output_path}")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
