#!/usr/bin/env python3
"""
Documentary Engine Main Pipeline

Orchestrates all stages:
Research → Script → Voice → Timestamps → Scenes → Prompts → Images → Captions → Render

Rendering is pure ffmpeg: AI-generated still images animated with Ken Burns
camera movement, narration audio, and burned-in phrase-based captions.

Usage:
    python main.py --topic "Taoism by Alan Watts" --project taoism-alan-watts
"""

import json
import os
import re
import sys
from pathlib import Path
from typing import Dict, Any
import yaml
from dotenv import load_dotenv

from core.types import PipelineConfig
from research.engine import ResearchEngine
from script.engine import ScriptEngine
from voice.engine import TTSEngine
from timestamps.engine import WhisperEngine
from scene_planner.engine import ScenePlannerEngine
from prompt_generator.engine import PromptGeneratorEngine
from image_gen.engine import ImageGenEngine
from caption_generator.engine import CaptionGeneratorEngine
from renderer.engine import RendererEngine
from shared.scene_video_reference import write_scene_video_reference

# Only letters, numbers, hyphens, and underscores — prevents path traversal
# via `--project ../../tmp/evil` escaping the projects/ directory.
PROJECT_NAME_RE = re.compile(r"^[A-Za-z0-9_-]+$")
VALID_MODES = ("automatic", "manual")


class DocumentaryPipeline:
    """The complete documentary generation pipeline."""

    def __init__(self, config: PipelineConfig):
        self.config = config
        self.output_dir = Path(config.output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # Initialize engines
        self.research_engine = ResearchEngine()
        self.script_engine = ScriptEngine()
        self.voice_engine = TTSEngine(provider=config.tts_provider)
        self.whisper_engine = WhisperEngine(model=config.whisper_model)
        self.scene_planner = ScenePlannerEngine()
        self.prompt_generator = PromptGeneratorEngine(mode=config.mode)
        self.image_gen_engine = ImageGenEngine()
        self.caption_generator = CaptionGeneratorEngine()
        self.renderer = RendererEngine()

    def _save_json(self, data: Dict[str, Any], filename: str) -> None:
        """Save output to JSON file."""
        path = self.output_dir / filename
        with open(path, "w") as f:
            json.dump(data, f, indent=2)
        print(f"✓ Saved {filename}")

    def _load_json(self, filename: str) -> Dict[str, Any]:
        """Load JSON from previous stage."""
        path = self.output_dir / filename
        with open(path, "r") as f:
            return json.load(f)

    def _pause_for_manual_animations(self, scene_map: Dict[str, Any]) -> None:
        """Stop the pipeline after prompt generation for manual mode.

        Voice, timestamps, and scene timing are already finalized at this
        point — the user creates short looping animations per scene using
        06_prompts.json (descriptive, loop-oriented prompts) matched to the
        durations below, uploads them to scene_videos/, then finishes the
        pipeline with resume_render.py --mode manual.
        """
        durations_path = write_scene_video_reference(scene_map, self.output_dir)
        scene_videos_dir = durations_path.parent

        print(f"\n{'='*60}")
        print("⏸  Manual mode: pipeline paused after prompt generation.")
        print(f"{'='*60}\n")
        print("Next steps:")
        print(f"  1. Read prompts in {self.output_dir}/06_prompts.json")
        print(f"     (each describes a short, seamlessly-looping animation)")
        print(f"  2. Create one short looping animation clip per scene, matching")
        print(f"     the durations in {durations_path}")
        print(f"  3. Save each clip as {scene_videos_dir}/<scene_name>.mp4")
        print(f"     (or .mov/.webm/.mkv) — same names as in 06_prompts.json")
        print(f"  4. Finish the pipeline with:")
        print(f"     python resume_render.py --project {self.config.project_name} --mode manual")
        print()

    def run(self) -> None:
        """Execute the complete pipeline."""
        try:
            print(f"\n{'='*60}")
            print(f"Documentary Engine: {self.config.project_name}")
            print(f"Topic: {self.config.topic}")
            print(f"{'='*60}\n")

            # Stage 1: Research
            print("🔍 Stage 1: Researching...")
            research = self.research_engine.run(self.config.topic)
            self._save_json(research, "01_research.json")

            # Stage 2: Script (would need knowledge engine first in full version)
            print("✍️  Stage 2: Writing script...")
            script = self.script_engine.run(research)
            self._save_json(script, "02_script.json")

            # Stage 3: Voice
            print("🎙️  Stage 3: Generating voice...")
            voice_output_path = str(self.output_dir / "voice.mp3")
            voice = self.voice_engine.run(script, voice_output_path)
            self._save_json(voice, "03_voice.json")

            # Stage 4: Timestamps
            print("⏱️  Stage 4: Extracting timestamps...")
            timestamps = self.whisper_engine.run(voice_output_path)
            self._save_json(timestamps, "04_timestamps.json")

            # Stage 5: Scene Planning
            print("🎬 Stage 5: Planning scenes...")
            scene_map = self.scene_planner.run(script, timestamps)
            self._save_json(scene_map, "05_scene_map.json")

            # Stage 6: Prompt Generation
            print("🖼️  Stage 6: Generating visual prompts...")
            prompts = self.prompt_generator.run(scene_map)
            self._save_json(prompts, "06_prompts.json")

            if self.config.mode == "manual":
                self._pause_for_manual_animations(scene_map)
                return

            # Stage 7: Image Generation
            print("🎨 Stage 7: Generating AI images (Pollinations.ai)...")
            images = self.image_gen_engine.run(prompts, str(self.output_dir), mode="automatic")
            self._save_json(images, "07_images.json")

            # Stage 8: Caption Generation
            print("💬 Stage 8: Generating captions...")
            captions = self.caption_generator.run(timestamps, str(self.output_dir))
            self._save_json(captions, "08_captions.json")

            # Stage 9: Render
            print("🎬 Stage 9: Rendering video (ffmpeg + Ken Burns)...")
            video_output_path = str(self.output_dir / "final.mp4")
            render = self.renderer.run(
                scene_map,
                images,
                captions,
                voice_output_path,
                video_output_path,
                mode="automatic",
            )
            self._save_json(render, "09_render.json")

            print(f"\n{'='*60}")
            print("✅ Pipeline complete!")
            print(f"Video saved to: {video_output_path}")
            print(f"{'='*60}\n")

        except Exception as e:
            print(f"\n❌ Pipeline failed at stage: {e}")
            sys.exit(1)


def main():
    """CLI entry point."""
    import argparse

    load_dotenv()

    parser = argparse.ArgumentParser(description="Documentary Engine")
    parser.add_argument("--topic", required=True, help="Documentary topic")
    parser.add_argument("--project", required=True, help="Project name")
    parser.add_argument("--tts", default="edge-tts", help="TTS provider")
    parser.add_argument("--duration", type=float, default=10.0, help="Target duration in minutes")
    parser.add_argument(
        "--mode",
        default="automatic",
        choices=VALID_MODES,
        help=(
            "automatic: AI-generated images + Ken Burns, fully hands-off. "
            "manual: pipeline pauses after prompt generation so you can "
            "create/upload short looping scene animations yourself."
        ),
    )

    args = parser.parse_args()

    if not PROJECT_NAME_RE.match(args.project):
        print(
            f"❌ Invalid --project '{args.project}': only letters, numbers, "
            "hyphens, and underscores are allowed."
        )
        sys.exit(1)

    config = PipelineConfig(
        project_name=args.project,
        topic=args.topic,
        output_dir=f"projects/{args.project}/output",
        tts_provider=args.tts,
        target_duration_minutes=args.duration,
        mode=args.mode,
    )

    pipeline = DocumentaryPipeline(config)
    pipeline.run()


if __name__ == "__main__":
    main()
