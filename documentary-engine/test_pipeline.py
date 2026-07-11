#!/usr/bin/env python3
"""
Interactive pipeline tester.

Runs each stage one at a time, printing output and asking for confirmation
before proceeding to the next stage.
"""

import json
from pathlib import Path

from research.engine import ResearchEngine
from script.engine import ScriptEngine
from voice.engine import TTSEngine
from timestamps.engine import WhisperEngine
from scene_planner.engine import ScenePlannerEngine
from prompt_generator.engine import PromptGeneratorEngine
from image_gen.engine import ImageGenEngine
from caption_generator.engine import CaptionGeneratorEngine
from renderer.engine import RendererEngine

TOPIC = "Taoism by Alan Watts"
OUTPUT_DIR = Path("projects/test-pipeline/output")


def confirm(stage_name: str) -> None:
    answer = input(f"\nContinue to {stage_name}? [y/n]: ").strip().lower()
    if answer != "y":
        print("Stopped.")
        raise SystemExit(0)


def print_stage(label: str, data: dict) -> None:
    print(f"\n{'='*60}")
    print(label)
    print(f"{'='*60}")
    print(json.dumps(data, indent=2))


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print("\nDocumentary Engine — Interactive Test")
    print(f"Topic: {TOPIC}")
    print(f"Output: {OUTPUT_DIR}\n")

    # Stage 1: Research
    print("Stage 1: Research")
    research_engine = ResearchEngine()
    research = research_engine.run(TOPIC)
    print_stage("Research Output", research)

    confirm("script stage")

    # Stage 2: Script
    print("Stage 2: Script")
    script_engine = ScriptEngine()
    script = script_engine.run(research)
    print_stage("Script Output", script)

    confirm("voice stage")

    # Stage 3: Voice
    print("Stage 3: Voice")
    voice_path = str(OUTPUT_DIR / "voice.mp3")
    voice_engine = TTSEngine()
    voice = voice_engine.run(script, voice_path)
    print_stage("Voice Output", voice)

    confirm("timestamps stage")

    # Stage 4: Timestamps
    print("Stage 4: Timestamps")
    whisper_engine = WhisperEngine()
    timestamps = whisper_engine.run(voice_path)
    # Truncate word list for readability in console
    display = {**timestamps, "words": timestamps["words"][:10]}
    display["_truncated"] = f"Showing 10 of {len(timestamps['words'])} words"
    print_stage("Timestamps Output (truncated)", display)

    confirm("scene planning stage")

    # Stage 5: Scene Planning
    print("Stage 5: Scene Planning")
    scene_planner = ScenePlannerEngine()
    scene_map = scene_planner.run(script, timestamps)
    print_stage("Scene Map Output", scene_map)

    confirm("prompt generation stage")

    # Stage 6: Prompt Generation
    print("Stage 6: Prompt Generation")
    prompt_generator = PromptGeneratorEngine()
    prompts = prompt_generator.run(scene_map)
    print_stage("Prompts Output", prompts)

    confirm("image generation stage")

    # Stage 7: Image Generation
    print("Stage 7: Image Generation")
    image_gen_engine = ImageGenEngine()
    images = image_gen_engine.run(prompts, str(OUTPUT_DIR))
    print("\nGenerated image paths:")
    for image in images["images"]:
        print(f"  - {image['scene_name']}: {image['image_path']}")

    confirm("caption generation stage")

    # Stage 8: Caption Generation
    print("Stage 8: Caption Generation")
    caption_generator = CaptionGeneratorEngine()
    captions = caption_generator.run(timestamps, str(OUTPUT_DIR))
    print(f"\nSubtitle path: {captions['subtitle_path']}")
    print(f"Number of captions: {captions['total_segments']}")

    confirm("render stage")

    # Stage 9: Render
    print("Stage 9: Render")
    video_path = str(OUTPUT_DIR / "final.mp4")
    renderer = RendererEngine()
    render = renderer.run(scene_map, images, captions, voice_path, video_path)
    print_stage("Render Output", render)

    print(f"\n{'='*60}")
    print("Interactive test complete!")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
