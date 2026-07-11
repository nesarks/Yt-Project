import os
import shutil
import subprocess
from pathlib import Path
from typing import Dict, List, Optional

from core.types import RenderOutput
from shared.constants import DEFAULT_FPS, DEFAULT_RESOLUTION

WIDTH, HEIGHT = (int(v) for v in DEFAULT_RESOLUTION.split("x"))
FPS = DEFAULT_FPS
UPSCALE_WIDTH = WIDTH * 2
UPSCALE_HEIGHT = HEIGHT * 2

# Ken Burns movement styles, cycled per scene for visual variety.
KEN_BURNS_STYLES = ["zoom_in", "zoom_out", "pan_left", "pan_right", "diagonal_drift"]

# Extensions checked when looking for a manually-provided scene video clip.
# If present, it's used directly (time-stretched to fit exactly, no loop
# seam) instead of generating a Ken Burns clip from a still image.
MANUAL_VIDEO_EXTENSIONS = (".mp4", ".mov", ".webm", ".mkv")

KEEP_INTERMEDIATE_ENV_VAR = "KEEP_INTERMEDIATE_FILES"


class RendererEngine:
    """
    Takes scene map, generated images, captions, and narration audio.
    Renders a documentary video via ffmpeg: still images animated with
    subtle Ken Burns camera movement, narration audio, and burned-in
    phrase-based captions.

    For any scene with a manually-provided video clip at
    <output_dir>/scene_videos/<scene_name>.{mp4,mov,webm,mkv}, that video
    is used directly — time-stretched (sped up or slowed down) to exactly
    match the scene's target duration, with a single continuous
    playthrough and no loop seam — instead of animating a still image.
    This lets you hand-produce individual scene clips and skip image
    generation entirely for them.

    This engine ONLY renders. It does not decide captions, generate
    images, or determine scene timing — those are the responsibility of
    upstream engines (PromptGeneratorEngine, ImageGenEngine,
    CaptionGeneratorEngine, ScenePlannerEngine).
    """

    # ------------------------------------------------------------------
    # Preflight
    # ------------------------------------------------------------------

    def _check_ffmpeg_installed(self) -> None:
        if shutil.which("ffmpeg") is None:
            raise RuntimeError(
                "ffmpeg is not installed or not on PATH. Install it via your "
                "system package manager, e.g. `sudo apt install ffmpeg` "
                "(Linux) or `brew install ffmpeg` (macOS), then try again."
            )
        if shutil.which("ffprobe") is None:
            raise RuntimeError(
                "ffprobe is not installed or not on PATH (it is normally "
                "bundled with ffmpeg). Install the full ffmpeg package and "
                "try again."
            )

    # ------------------------------------------------------------------
    # ffmpeg process helper
    # ------------------------------------------------------------------

    def _run_ffmpeg(self, cmd: List[str], log_path: Path, step: str) -> None:
        """Run an ffmpeg/ffprobe command, logging full output and raising a
        clear RuntimeError on failure instead of dumping internal tool
        output straight to the console."""
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, check=False)
        except FileNotFoundError as exc:
            raise RuntimeError(
                "ffmpeg is not installed or not on PATH. Install it and try again."
            ) from exc

        try:
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(f"\n=== {step} ===\n")
                f.write("$ " + " ".join(cmd) + "\n")
                f.write(result.stdout)
                f.write(result.stderr)
        except OSError:
            pass  # best-effort logging only; don't fail the render over this

        if result.returncode != 0:
            raise RuntimeError(
                f"ffmpeg failed during '{step}' (exit code {result.returncode}). "
                f"See {log_path} for full output."
            )

    # ------------------------------------------------------------------
    # Ken Burns filter graph construction
    # ------------------------------------------------------------------

    def _ken_burns_filter(self, style: str, total_frames: int) -> str:
        """Build a zoompan filter expression for a given movement style.

        All movements are deliberately subtle and documentary-like, not
        dramatic — small zoom deltas and centered/gentle pans only.
        """
        d = max(total_frames, 1)
        d_minus_1 = max(d - 1, 1)

        if style == "zoom_in":
            return (
                "zoompan=z='min(zoom+0.0015,1.3)':"
                "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                f"d={d}:s={WIDTH}x{HEIGHT}:fps={FPS}"
            )
        if style == "zoom_out":
            return (
                "zoompan=z='if(eq(on,0),1.3,max(zoom-0.0015,1.0))':"
                "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                f"d={d}:s={WIDTH}x{HEIGHT}:fps={FPS}"
            )
        if style == "pan_left":
            return (
                "zoompan=z='1.15':"
                f"x='(iw-iw/zoom)*(1-on/{d_minus_1})':y='ih/2-(ih/zoom/2)':"
                f"d={d}:s={WIDTH}x{HEIGHT}:fps={FPS}"
            )
        if style == "pan_right":
            return (
                "zoompan=z='1.15':"
                f"x='(iw-iw/zoom)*(on/{d_minus_1})':y='ih/2-(ih/zoom/2)':"
                f"d={d}:s={WIDTH}x{HEIGHT}:fps={FPS}"
            )
        # diagonal_drift — gentle zoom + diagonal pan, most subtle of the set
        return (
            "zoompan=z='min(zoom+0.0006,1.12)':"
            f"x='(iw-iw/zoom)*(on/{d_minus_1})':"
            f"y='(ih-ih/zoom)*(on/{d_minus_1})':"
            f"d={d}:s={WIDTH}x{HEIGHT}:fps={FPS}"
        )

    # ------------------------------------------------------------------
    # Manual scene video support
    # ------------------------------------------------------------------

    def _find_manual_video(self, scene_videos_dir: Path, scene_name: str) -> Optional[Path]:
        """Look for a user-provided video clip matching this scene's name."""
        for ext in MANUAL_VIDEO_EXTENSIONS:
            candidate = scene_videos_dir / f"{scene_name}{ext}"
            if candidate.exists():
                return candidate
        return None

    def _render_scene_clip_from_video(
        self,
        video_path: Path,
        duration_seconds: float,
        clip_path: Path,
        log_path: Path,
    ) -> None:
        """Normalize a manually-provided scene video to the standard clip
        format (resolution, fps, codec) so it concatenates cleanly with
        Ken Burns clips from other scenes.

        Instead of looping the clip (which creates a visible seam every
        time it repeats), the clip's playback speed is time-stretched via
        ffmpeg's `setpts` filter so a single continuous playthrough exactly
        fills the scene's target duration — no loop point, no jump cut.
        """
        source_duration = self._probe_duration(video_path)
        if source_duration <= 0:
            raise RuntimeError(
                f"Could not determine duration of manual video {video_path} "
                "— the file may be corrupt or unreadable by ffprobe."
            )

        pts_multiplier = duration_seconds / source_duration
        if pts_multiplier > 3.0:
            print(
                f"  ⚠ {video_path.name} is being slowed down "
                f"{pts_multiplier:.1f}x ({source_duration:.1f}s → "
                f"{duration_seconds:.1f}s) — motion may look unnaturally slow."
            )

        vf = (
            f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,"
            f"crop={WIDTH}:{HEIGHT},"
            f"setpts=PTS*{pts_multiplier:.6f},"
            "format=yuv420p"
        )
        cmd = [
            "ffmpeg", "-y",
            "-i", str(video_path),
            "-vf", vf,
            "-t", str(duration_seconds),
            "-r", str(FPS),
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-an",
            str(clip_path),
        ]
        self._run_ffmpeg(cmd, log_path, f"time-stretch manual scene video {clip_path.name}")

    # ------------------------------------------------------------------
    # Per-scene clip rendering
    # ------------------------------------------------------------------

    def _render_scene_clip(
        self,
        image_path: str,
        duration_seconds: float,
        style: str,
        clip_path: Path,
        log_path: Path,
    ) -> None:
        total_frames = max(round(duration_seconds * FPS), 1)
        zoompan_expr = self._ken_burns_filter(style, total_frames)

        # Upscale + crop to a larger canvas first so the zoompan crop window
        # always has headroom, regardless of the source image's exact
        # dimensions or aspect ratio.
        vf = (
            f"scale={UPSCALE_WIDTH}:{UPSCALE_HEIGHT}:force_original_aspect_ratio=increase,"
            f"crop={UPSCALE_WIDTH}:{UPSCALE_HEIGHT},"
            f"{zoompan_expr},"
            "format=yuv420p"
        )
        cmd = [
            "ffmpeg", "-y",
            "-i", image_path,
            "-vf", vf,
            "-frames:v", str(total_frames),
            "-r", str(FPS),
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-an",
            str(clip_path),
        ]
        self._run_ffmpeg(cmd, log_path, f"render scene clip {clip_path.name}")

    # ------------------------------------------------------------------
    # Concatenation
    # ------------------------------------------------------------------

    def _write_concat_list(self, clip_paths: List[Path], list_path: Path) -> None:
        try:
            with open(list_path, "w", encoding="utf-8") as f:
                for clip_path in clip_paths:
                    f.write(f"file '{clip_path.resolve()}'\n")
        except OSError as exc:
            raise RuntimeError(f"Failed to write concat list {list_path}: {exc}") from exc

    def _concat_clips(self, list_path: Path, silent_video_path: Path, log_path: Path) -> None:
        cmd = [
            "ffmpeg", "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", str(list_path),
            "-c", "copy",
            str(silent_video_path),
        ]
        self._run_ffmpeg(cmd, log_path, "concatenate scene clips")

    # ------------------------------------------------------------------
    # Audio + subtitle overlay
    # ------------------------------------------------------------------

    def _mux_audio_and_captions(
        self,
        silent_video_path: Path,
        audio_path: str,
        subtitle_path: str,
        final_path: Path,
        log_path: Path,
    ) -> None:
        # The ass filter path is parsed by ffmpeg's filtergraph syntax, where
        # ':' and '\' are special characters — escape defensively.
        escaped_subtitle_path = subtitle_path.replace("\\", "/").replace(":", "\\:")
        filter_complex = f"[0:v]ass='{escaped_subtitle_path}'[v]"
        cmd = [
            "ffmpeg", "-y",
            "-i", str(silent_video_path),
            "-i", audio_path,
            "-filter_complex", filter_complex,
            "-map", "[v]",
            "-map", "1:a:0",
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-shortest",
            str(final_path),
        ]
        self._run_ffmpeg(cmd, log_path, "overlay audio and burn subtitles")

    # ------------------------------------------------------------------
    # Metadata helpers
    # ------------------------------------------------------------------

    def _probe_duration(self, path: Path) -> float:
        cmd = [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "csv=p=0",
            str(path),
        ]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, check=False)
            return round(float(result.stdout.strip()), 2)
        except (OSError, ValueError):
            return 0.0

    def _file_size_mb(self, path: Path) -> float:
        if not path.exists():
            return 0.0
        return round(path.stat().st_size / (1024 * 1024), 2)

    def _cleanup_intermediate_files(self, paths: List[Path]) -> None:
        if os.getenv(KEEP_INTERMEDIATE_ENV_VAR) == "1":
            print(f"  → {KEEP_INTERMEDIATE_ENV_VAR}=1 set, keeping intermediate files.")
            return
        for path in paths:
            try:
                if path.is_dir():
                    shutil.rmtree(path, ignore_errors=True)
                elif path.exists():
                    path.unlink()
            except OSError:
                pass  # best-effort cleanup only

    # ------------------------------------------------------------------
    # Main entry point
    # ------------------------------------------------------------------

    def run(
        self,
        scene_map: dict,
        images: dict,
        captions: dict,
        audio_path: str,
        output_path: str,
        mode: str = "flexible",
    ) -> dict:
        """
        Args:
            scene_map: dict matching SceneMapOutput schema
            images: dict matching ImageGenOutput schema
            captions: dict matching CaptionOutput schema
            audio_path: path to voice.mp3
            output_path: where to save the final .mp4 (e.g. .../final.mp4)
            mode: "flexible" (default) prefers a manual scene video per scene
                  if present, else falls back to a Ken Burns clip from an
                  image — used by resume_render.py / test_pipeline.py.
                  "automatic" ignores scene_videos/ entirely and always
                  renders Ken Burns from images (every scene must have one).
                  "manual" ignores the images dict entirely and REQUIRES a
                  manual video for every scene — no Ken Burns fallback.

        Returns:
            dict matching RenderOutput schema
        """
        print(f"  → Preparing ffmpeg render (mode: {mode})...")
        self._check_ffmpeg_installed()

        scenes = scene_map.get("scenes", [])
        if not scenes:
            raise ValueError("Scene map contains no scenes to render.")

        image_by_scene: Dict[str, dict] = {
            img["scene_name"]: img for img in images.get("images", [])
        }

        subtitle_path = captions.get("subtitle_path", "")
        if not subtitle_path:
            raise ValueError("Caption output is missing a subtitle_path.")

        output = Path(output_path)
        output_dir = output.parent
        output_dir.mkdir(parents=True, exist_ok=True)

        scene_clips_dir = output_dir / "scene_clips"
        scene_clips_dir.mkdir(parents=True, exist_ok=True)
        scene_videos_dir = output_dir / "scene_videos"

        log_path = output_dir / "ffmpeg_render.log"
        try:
            log_path.write_text("")  # fresh log per render run
        except OSError:
            pass

        allow_manual = mode != "automatic"
        require_manual = mode == "manual"

        # --- Render one clip per scene: manual video takes priority (unless
        # mode="automatic"), otherwise a Ken Burns clip animates a still image ---
        clip_paths: List[Path] = []
        for index, scene in enumerate(scenes):
            beat_name = scene.get("beat_name", f"scene_{index}")
            duration = float(scene.get("duration", 0.0))
            clip_path = scene_clips_dir / f"{beat_name}.mp4"

            manual_video = (
                self._find_manual_video(scene_videos_dir, beat_name)
                if allow_manual
                else None
            )
            if manual_video is not None:
                print(
                    f"  → Rendering scene {index + 1}/{len(scenes)}: "
                    f"{beat_name} (manual video: {manual_video.name})..."
                )
                self._render_scene_clip_from_video(
                    manual_video, duration, clip_path, log_path
                )
                clip_paths.append(clip_path)
                continue

            if require_manual:
                raise RuntimeError(
                    f"Manual mode requires a scene video for '{beat_name}' but "
                    f"none was found. Add one at "
                    f"{scene_videos_dir}/{beat_name}.mp4 (or .mov/.webm/.mkv)."
                )

            image_entry = image_by_scene.get(beat_name)
            if image_entry is None:
                raise RuntimeError(
                    f"No manual video or generated image found for scene "
                    f"'{beat_name}' — provide one at "
                    f"{scene_videos_dir}/{beat_name}.mp4 or ensure "
                    "ImageGenEngine output matches the scene map."
                )

            style = KEN_BURNS_STYLES[index % len(KEN_BURNS_STYLES)]
            print(
                f"  → Rendering scene {index + 1}/{len(scenes)}: "
                f"{beat_name} ({style})..."
            )
            self._render_scene_clip(
                image_entry["image_path"], duration, style, clip_path, log_path
            )
            clip_paths.append(clip_path)

        # --- Concatenate all scene clips into a silent video ---
        concat_list_path = output_dir / "concat_list.txt"
        self._write_concat_list(clip_paths, concat_list_path)

        silent_video_path = output_dir / "video_silent.mp4"
        print("  → Concatenating scene clips...")
        self._concat_clips(concat_list_path, silent_video_path, log_path)

        # --- Overlay narration audio + burn in captions ---
        print("  → Overlaying narration audio and burning in captions...")
        self._mux_audio_and_captions(
            silent_video_path, audio_path, subtitle_path, output, log_path
        )

        if not output.exists():
            raise RuntimeError(
                f"ffmpeg reported success but the final video was not found "
                f"at {output}. See {log_path} for details."
            )

        duration_seconds = self._probe_duration(output) or scene_map.get("total_duration", 0.0)
        file_size_mb = self._file_size_mb(output)

        self._cleanup_intermediate_files(
            clip_paths + [concat_list_path, silent_video_path, scene_clips_dir]
        )

        renderer_label = "ffmpeg-manual-video" if require_manual else "ffmpeg-kenburns"
        try:
            validated = RenderOutput(
                video_file_path=str(output),
                duration_seconds=duration_seconds,
                resolution=DEFAULT_RESOLUTION,
                fps=FPS,
                file_size_mb=file_size_mb,
                renderer=renderer_label,
            )
        except Exception as exc:
            raise RuntimeError(f"Render output failed schema validation: {exc}") from exc

        return validated.model_dump()
