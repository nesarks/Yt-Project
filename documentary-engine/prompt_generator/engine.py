from core.types import ImagePrompt, PromptGeneratorOutput

STYLE_AUTOMATIC = "minimalist zen line art"
STYLE_MANUAL = "minimalist zen line art, seamless loop animation"
DIMENSIONS = "1920x1080"


class PromptGeneratorEngine:
    """
    Takes scene map.
    Generates visual prompts for each scene.
    Returns structured prompts.

    In "automatic" mode, prompts describe a single still image (fed to
    ImageGenEngine for AI generation).

    In "manual" mode, prompts describe a short, seamlessly-looping
    animation clip instead — sized to the scene's exact duration — meant
    to guide a human (or an external animation tool) creating a hand-made
    clip for that scene, which is then uploaded to scene_videos/ and used
    directly by RendererEngine.
    """

    def __init__(self, mode: str = "automatic"):
        self.mode = mode

    def _build_prompt_automatic(self, action: str, background_style: str) -> str:
        return (
            f"Minimalist line-art stickman: {action}. "
            f"Background: {background_style}, soft muted tones, zen aesthetic, "
            f"16:9, no text, no watermark."
        )

    def _build_prompt_manual(
        self, action: str, background_style: str, duration: float
    ) -> str:
        return (
            f"Short looping animation clip, {duration:.1f} seconds, designed to "
            f"loop seamlessly with no visible seam or jump between its last frame "
            f"and its first: minimalist line-art stickman {action}, smooth "
            f"continuous motion throughout the loop. "
            f"Background: {background_style}, soft muted tones, zen aesthetic, "
            f"gentle continuous movement (no hard cuts, no static freeze-frames). "
            f"16:9 widescreen, no text, no watermark. "
            f"This clip plays underneath {duration:.1f} seconds of narration audio, "
            f"so pacing should feel calm and unhurried across the full loop length."
        )

    def run(self, scene_map: dict) -> dict:
        """
        Args:
            scene_map: dict matching SceneMapOutput schema

        Returns:
            dict matching PromptGeneratorOutput schema
        """
        print(f"  → Generating visual prompts from scene map (mode: {self.mode})...")

        scenes = scene_map.get("scenes", [])
        if not scenes:
            raise ValueError("Scene map contains no scenes for prompt generation.")

        title = scene_map.get("title", "Documentary visual prompts")
        prompts = []
        style = STYLE_MANUAL if self.mode == "manual" else STYLE_AUTOMATIC

        for scene in scenes:
            beat_name = scene.get("beat_name", "scene")
            action = scene.get("action", "stickman idle")
            background_style = scene.get("background_style", "gradient")
            duration = float(scene.get("duration", 0.0))

            if self.mode == "manual":
                prompt_text = self._build_prompt_manual(action, background_style, duration)
            else:
                prompt_text = self._build_prompt_automatic(action, background_style)

            prompts.append(
                ImagePrompt(
                    scene_name=beat_name,
                    prompt=prompt_text,
                    style=style,
                    dimensions=DIMENSIONS,
                )
            )

        try:
            validated = PromptGeneratorOutput(
                title=title,
                total_prompts=len(prompts),
                prompts=prompts,
            )
        except Exception as exc:
            raise RuntimeError(
                f"Prompt generator output failed schema validation: {exc}"
            ) from exc

        return validated.model_dump()
