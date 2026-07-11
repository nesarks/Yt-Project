import struct
import time
from pathlib import Path
from typing import List, Optional, Tuple
from urllib.parse import quote

import requests

from core.types import GeneratedImage, ImageGenOutput

POLLINATIONS_BASE_URL = "https://image.pollinations.ai/prompt"
IMAGE_WIDTH = 1024
IMAGE_HEIGHT = 576
IMAGE_MODEL = "flux"
REQUEST_TIMEOUT_SECONDS = 30
MAX_ATTEMPTS = 2
RETRY_WAIT_SECONDS = 2
POST_SUCCESS_SLEEP_SECONDS = 1

# Extensions checked (in order) when looking for a manually-provided image.
MANUAL_IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp")
# Extensions checked when looking for a manually-provided scene VIDEO —
# if one exists, RendererEngine uses it directly instead of a still image,
# so this engine skips resolving/generating an image for that scene entirely.
MANUAL_VIDEO_EXTENSIONS = (".mp4", ".mov", ".webm", ".mkv")


class ImageGenEngine:
    """
    Takes prompt generator output.
    Generates one still image per scene.
    Saves images to disk.
    Returns metadata.

    For every scene, this engine first checks whether a manually-provided
    scene VIDEO exists at <output_dir>/scene_videos/<scene_name>.{mp4,...}.
    If so, no image is resolved for that scene at all — RendererEngine will
    use the manual video directly instead of a Ken Burns-animated image.

    Otherwise, it checks whether a manually-provided image already exists
    at <output_dir>/images/<scene_name>.{png,jpg,...}. If found, that image
    is used as-is and no API call is made for that scene. Otherwise, the
    image is generated via Pollinations.ai.

    No API key, authentication, or environment variables required —
    Pollinations.ai's image endpoint is free and public.
    """

    def _find_manual_image(self, images_dir: Path, scene_name: str) -> Optional[Path]:
        """Look for a user-provided image matching this scene's name."""
        for ext in MANUAL_IMAGE_EXTENSIONS:
            candidate = images_dir / f"{scene_name}{ext}"
            if candidate.exists():
                return candidate
        return None

    def _has_manual_video(self, scene_videos_dir: Path, scene_name: str) -> bool:
        """Check whether a manually-provided scene video exists.

        Scenes with a manual video don't need an image at all — the
        renderer will use the video directly — so image resolution is
        skipped entirely for them.
        """
        return any(
            (scene_videos_dir / f"{scene_name}{ext}").exists()
            for ext in MANUAL_VIDEO_EXTENSIONS
        )

    def _read_image_dimensions(self, path: Path) -> Tuple[int, int]:
        """Best-effort PNG/JPEG dimension reader, no extra dependencies.

        Falls back to the standard generated-image dimensions if the file
        format isn't recognized or parsing fails — this is purely
        informational metadata and doesn't affect rendering.
        """
        try:
            with open(path, "rb") as f:
                header = f.read(32)

            if header[:8] == b"\x89PNG\r\n\x1a\n":
                width, height = struct.unpack(">II", header[16:24])
                return width, height

            if header[:2] == b"\xff\xd8":
                # JPEG: scan markers for the first SOF segment.
                with open(path, "rb") as f:
                    f.seek(2)
                    while True:
                        marker = f.read(2)
                        if len(marker) < 2 or marker[0] != 0xFF:
                            break
                        if marker[1] in (0xC0, 0xC1, 0xC2, 0xC3):
                            f.seek(3, 1)  # skip length + precision byte
                            height, width = struct.unpack(">HH", f.read(4))
                            return width, height
                        length_bytes = f.read(2)
                        if len(length_bytes) < 2:
                            break
                        segment_length = struct.unpack(">H", length_bytes)[0]
                        f.seek(segment_length - 2, 1)
        except (OSError, struct.error):
            pass

        return IMAGE_WIDTH, IMAGE_HEIGHT

    def _build_url(self, prompt: str, seed: int) -> str:
        """Build the Pollinations.ai request URL for a single prompt."""
        encoded_prompt = quote(prompt)
        return (
            f"{POLLINATIONS_BASE_URL}/{encoded_prompt}"
            f"?width={IMAGE_WIDTH}&height={IMAGE_HEIGHT}"
            f"&model={IMAGE_MODEL}&nologo=true&seed={seed}"
        )

    def _fetch_image_bytes(self, url: str, scene_name: str) -> bytes:
        """Fetch raw PNG bytes with a small retry policy."""
        last_error = "unknown error"

        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                response = requests.get(url, timeout=REQUEST_TIMEOUT_SECONDS)
            except requests.exceptions.Timeout:
                last_error = "request timed out"
            except requests.exceptions.ConnectionError as exc:
                last_error = f"connection error: {exc}"
            else:
                if response.status_code == 200:
                    return response.content
                last_error = f"HTTP {response.status_code}"

            if attempt < MAX_ATTEMPTS:
                print(
                    f"  → Retrying image for '{scene_name}' after error: {last_error}"
                )
                time.sleep(RETRY_WAIT_SECONDS)

        raise RuntimeError(
            f"Failed to generate image for scene '{scene_name}' after "
            f"{MAX_ATTEMPTS} attempts: {last_error}"
        )

    def _save_image(self, image_bytes: bytes, image_path: Path) -> None:
        try:
            with open(image_path, "wb") as f:
                f.write(image_bytes)
        except OSError as exc:
            raise RuntimeError(f"Failed to save image to {image_path}: {exc}") from exc

    def run(self, prompts: dict, output_dir: str, mode: str = "flexible") -> dict:
        """
        Args:
            prompts: dict matching PromptGeneratorOutput schema
            output_dir: project output directory
                        (images are read/saved at <output_dir>/images/)
            mode: "flexible" (default) checks manual scene_videos/images first,
                  else generates via Pollinations.ai — this is what
                  resume_render.py and test_pipeline.py use.
                  "automatic" ignores any manual files entirely and always
                  generates fresh via Pollinations.ai for every scene — used
                  by the main pipeline's automatic mode, where manual assets
                  must never silently be picked up.
                  "manual" skips image resolution for every scene
                  unconditionally (the manual pipeline mode uses hand-made
                  scene videos exclusively — no images are needed at all).

        Returns:
            dict matching ImageGenOutput schema
        """
        if mode == "manual":
            title = prompts.get("title", "Untitled")
            print("  → Manual mode: skipping image generation entirely.")
            return ImageGenOutput(title=title, total_images=0, images=[]).model_dump()

        check_manual = mode != "automatic"
        print(
            "  → Resolving images "
            f"({'manual override, else ' if check_manual else ''}Pollinations.ai)..."
        )

        prompt_list = prompts.get("prompts", [])
        if not prompt_list:
            raise ValueError(
                "Prompt generator output contains no prompts for image generation."
            )

        title = prompts.get("title", "Untitled")
        images_dir = Path(output_dir) / "images"
        images_dir.mkdir(parents=True, exist_ok=True)
        scene_videos_dir = Path(output_dir) / "scene_videos"

        total = len(prompt_list)
        images: List[GeneratedImage] = []

        for index, prompt_entry in enumerate(prompt_list):
            scene_name = prompt_entry.get("scene_name", f"scene_{index}")
            prompt_text = prompt_entry.get("prompt", "")

            if check_manual and self._has_manual_video(scene_videos_dir, scene_name):
                print(
                    f"  → Skipping image {index + 1}/{total}: {scene_name} "
                    "(manual scene video provided)"
                )
                continue

            manual_path = (
                self._find_manual_image(images_dir, scene_name)
                if check_manual
                else None
            )

            if manual_path is not None:
                print(
                    f"  → Using manual image {index + 1}/{total}: "
                    f"{scene_name} ({manual_path.name})"
                )
                width, height = self._read_image_dimensions(manual_path)
                images.append(
                    GeneratedImage(
                        scene_name=scene_name,
                        image_path=str(manual_path),
                        prompt_used=f"[manual] {prompt_text}",
                        width=width,
                        height=height,
                    )
                )
                continue

            print(f"  → Generating image {index + 1}/{total}: {scene_name}...")

            url = self._build_url(prompt_text, seed=index)
            image_bytes = self._fetch_image_bytes(url, scene_name)

            image_path = images_dir / f"{scene_name}.png"
            self._save_image(image_bytes, image_path)

            images.append(
                GeneratedImage(
                    scene_name=scene_name,
                    image_path=str(image_path),
                    prompt_used=prompt_text,
                    width=IMAGE_WIDTH,
                    height=IMAGE_HEIGHT,
                )
            )

            time.sleep(POST_SUCCESS_SLEEP_SECONDS)

        try:
            validated = ImageGenOutput(
                title=title,
                total_images=len(images),
                images=images,
            )
        except Exception as exc:
            raise RuntimeError(
                f"Image generation output failed schema validation: {exc}"
            ) from exc

        return validated.model_dump()
