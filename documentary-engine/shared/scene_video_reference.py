"""Shared helper for writing the manual scene-video duration reference.

Used by both main.py (when pausing for manual mode) and the standalone
scene_video_durations.py tool, so the format stays in one place.
"""

from pathlib import Path


def write_scene_video_reference(scene_map: dict, output_dir: Path) -> Path:
    """Write scene_videos/DURATIONS.txt and return its path.

    Also creates the scene_videos/ directory if it doesn't exist yet.
    """
    scenes = scene_map.get("scenes", [])
    scene_videos_dir = Path(output_dir) / "scene_videos"
    scene_videos_dir.mkdir(parents=True, exist_ok=True)

    lines = [
        f"Save each clip as: {scene_videos_dir}/<scene_name>.mp4",
        "(clips are looped if shorter, trimmed if longer — exact match not required)",
        "",
    ]
    for scene in scenes:
        beat_name = scene.get("beat_name", "unknown")
        duration = scene.get("duration", 0.0)
        action = scene.get("action", "")
        lines.append(f"{beat_name:<20} {duration:>6.2f}s   {action}")

    total_duration = scene_map.get("total_duration", 0.0)
    lines.append("")
    lines.append(f"Total video duration: {total_duration:.2f}s")

    durations_path = scene_videos_dir / "DURATIONS.txt"
    with open(durations_path, "w") as f:
        f.write("\n".join(lines) + "\n")

    return durations_path
