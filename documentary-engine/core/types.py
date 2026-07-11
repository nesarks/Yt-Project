from pydantic import BaseModel, Field
from typing import List, Dict

# ============================================================================
# RESEARCH STAGE
# ============================================================================

class ResearchOutput(BaseModel):
    """Output from research engine.

    This is the contract that Research Engine must fulfill.
    Everything downstream depends on this structure.
    """
    topic: str = Field(..., description="The original topic")
    sources: List[str] = Field(..., description="URLs or text sources researched")
    key_concepts: List[str] = Field(..., description="Main ideas extracted")
    summary: str = Field(..., description="2-3 paragraph overview")

    class Config:
        json_schema_extra = {
            "example": {
                "topic": "Taoism by Alan Watts",
                "sources": ["Watts lecture 1", "Watts lecture 2"],
                "key_concepts": ["Wu Wei", "Non-action", "Flow"],
                "summary": "Alan Watts explains..."
            }
        }


# ============================================================================
# KNOWLEDGE STAGE
# ============================================================================

class KnowledgeOutput(BaseModel):
    """Output from knowledge engine.

    Synthesizes research into structured knowledge pack.
    """
    topic: str
    core_thesis: str
    supporting_ideas: List[str]
    metaphors_and_examples: List[Dict[str, str]]
    narrative_arc: Dict[str, str]

    class Config:
        json_schema_extra = {
            "example": {
                "topic": "Taoism",
                "core_thesis": "Wu Wei is effortless action",
                "supporting_ideas": ["Non-resistance", "Flow"],
                "metaphors_and_examples": [
                    {"metaphor": "water", "meaning": "adaptability"}
                ],
                "narrative_arc": {
                    "hook": "What if effort prevents success?",
                    "setup": "Western approach to life...",
                    "development": "Wu Wei explained...",
                    "reframe": "You're part of the Tao...",
                    "close": "Invitation to experiment..."
                }
            }
        }


# ============================================================================
# SCRIPT STAGE
# ============================================================================

class ScriptParagraph(BaseModel):
    """Single paragraph in the script."""
    text: str
    stage: str  # "hook", "setup", "development", "reframe", "close"
    pause_after: bool = False
    estimated_duration_seconds: float = 0.0


class ScriptOutput(BaseModel):
    """Output from script engine.

    A complete narration script ready for TTS.
    """
    title: str
    paragraphs: List[ScriptParagraph]
    total_word_count: int
    estimated_duration_seconds: float
    full_text: str  # The complete script as one string

    class Config:
        json_schema_extra = {
            "example": {
                "title": "Taoism & the Art of Effortless Living",
                "paragraphs": [
                    {
                        "text": "Here's a question: What if everything...",
                        "stage": "hook",
                        "pause_after": True,
                        "estimated_duration_seconds": 10.5
                    }
                ],
                "total_word_count": 1500,
                "estimated_duration_seconds": 720,
                "full_text": "Here's a question..."
            }
        }


# ============================================================================
# VOICE STAGE
# ============================================================================

class VoiceOutput(BaseModel):
    """Output from TTS engine.

    Metadata about the generated voice. The actual .mp3 is saved to disk.
    """
    audio_file_path: str
    duration_seconds: float
    word_count: int
    sample_rate: int
    provider: str  # "edge-tts", "elevenlabs", etc.

    class Config:
        json_schema_extra = {
            "example": {
                "audio_file_path": "projects/taoism-alan-watts/output/voice.mp3",
                "duration_seconds": 720.5,
                "word_count": 1500,
                "sample_rate": 24000,
                "provider": "edge-tts"
            }
        }


# ============================================================================
# TIMESTAMPS STAGE
# ============================================================================

class TimestampEntry(BaseModel):
    """Single word with timing info."""
    word: str
    start: float
    end: float
    confidence: float = 1.0


class TimestampsOutput(BaseModel):
    """Output from Whisper timestamp extraction.

    Word-level timing that syncs animation to speech.
    """
    words: List[TimestampEntry]
    total_duration: float
    source_audio_file: str
    whisper_model: str = "base"

    class Config:
        json_schema_extra = {
            "example": {
                "words": [
                    {"word": "Here's", "start": 0.0, "end": 0.5, "confidence": 0.95},
                    {"word": "a", "start": 0.5, "end": 0.7, "confidence": 0.98}
                ],
                "total_duration": 720.5,
                "source_audio_file": "projects/taoism-alan-watts/output/voice.mp3",
                "whisper_model": "base"
            }
        }


# ============================================================================
# SCENE PLANNER STAGE
# ============================================================================

class SceneEntry(BaseModel):
    """Single scene/beat in the video."""
    beat_name: str
    start_time: float
    end_time: float
    duration: float
    action: str  # What the stickman is doing
    background_style: str  # "gradient", "solid", "parallax"
    notes: str = ""


class SceneMapOutput(BaseModel):
    """Output from scene planner.

    Maps script beats to visual actions and timing.
    This tells Remotion what to render when.
    """
    title: str
    total_scenes: int
    scenes: List[SceneEntry]
    total_duration: float

    class Config:
        json_schema_extra = {
            "example": {
                "title": "Taoism & the Art of Effortless Living",
                "total_scenes": 8,
                "scenes": [
                    {
                        "beat_name": "Hook - Opening Question",
                        "start_time": 0.0,
                        "end_time": 28.0,
                        "duration": 28.0,
                        "action": "stickman sits still, listening",
                        "background_style": "gradient",
                        "notes": "Dark to light gradient, contemplative mood"
                    }
                ],
                "total_duration": 720.5
            }
        }


# ============================================================================
# PROMPT GENERATOR STAGE
# ============================================================================

class ImagePrompt(BaseModel):
    """Prompt for image generation (future: DALL-E, Midjourney, etc.)"""
    scene_name: str
    prompt: str
    style: str
    dimensions: str


class PromptGeneratorOutput(BaseModel):
    """Output from prompt generator.

    If adding AI image generation later, these prompts drive it.
    For now, this can be informational.
    """
    title: str
    total_prompts: int
    prompts: List[ImagePrompt]

    class Config:
        json_schema_extra = {
            "example": {
                "title": "Taoism visual prompts",
                "total_prompts": 5,
                "prompts": [
                    {
                        "scene_name": "Hook - Opening Question",
                        "prompt": "Minimalist stickman figure sitting in meditation...",
                        "style": "clean line art, zen aesthetic",
                        "dimensions": "1920x1080"
                    }
                ]
            }
        }


# ============================================================================
# IMAGE GENERATION STAGE
# ============================================================================

class GeneratedImage(BaseModel):
    """Single AI-generated still image for a scene."""
    scene_name: str
    image_path: str
    prompt_used: str
    width: int
    height: int


class ImageGenOutput(BaseModel):
    """Output from image generation engine.

    One still image is generated per scene via Pollinations.ai (no API key
    required). These images are the raw visual material the ffmpeg renderer
    animates with Ken Burns camera movement.
    """
    title: str
    total_images: int
    images: List[GeneratedImage]

    class Config:
        json_schema_extra = {
            "example": {
                "title": "Taoism & the Art of Effortless Living",
                "total_images": 8,
                "images": [
                    {
                        "scene_name": "hook_1",
                        "image_path": "projects/taoism-alan-watts/output/images/hook_1.png",
                        "prompt_used": "Minimalist line-art stickman: sits still, listening...",
                        "width": 1024,
                        "height": 576
                    }
                ]
            }
        }


# ============================================================================
# CAPTION GENERATION STAGE
# ============================================================================

class CaptionSegment(BaseModel):
    """Single phrase-based caption with timing."""
    start: float
    end: float
    text: str


class CaptionOutput(BaseModel):
    """Output from caption generator.

    Groups Whisper word-level timestamps into readable phrase-based
    captions and writes a styled .ass subtitle file ready to be burned
    into the final video via ffmpeg's `ass` filter.
    """
    subtitle_path: str
    total_segments: int
    captions: List[CaptionSegment]

    class Config:
        json_schema_extra = {
            "example": {
                "subtitle_path": "projects/taoism-alan-watts/output/subtitles/subtitles.ass",
                "total_segments": 42,
                "captions": [
                    {"start": 0.0, "end": 2.4, "text": "Here's a question worth asking."}
                ]
            }
        }


# ============================================================================
# RENDERER STAGE
# ============================================================================

class RenderOutput(BaseModel):
    """Output from renderer.

    Metadata about the final render. The actual .mp4 is saved to disk.
    """
    video_file_path: str
    duration_seconds: float
    resolution: str
    fps: int
    file_size_mb: float
    renderer: str  # "remotion"

    class Config:
        json_schema_extra = {
            "example": {
                "video_file_path": "projects/taoism-alan-watts/output/video_raw.mp4",
                "duration_seconds": 720.5,
                "resolution": "1920x1080",
                "fps": 30,
                "file_size_mb": 250.5,
                "renderer": "remotion"
            }
        }


# ============================================================================
# PIPELINE CONFIGURATION
# ============================================================================

class PipelineConfig(BaseModel):
    """Configuration for an entire documentary project."""
    project_name: str
    topic: str
    output_dir: str
    tts_provider: str = "edge-tts"  # or "elevenlabs"
    whisper_model: str = "base"
    target_duration_minutes: float = 10.0
    # "automatic": AI-generated images animated with Ken Burns (no manual assets).
    # "manual": pipeline pauses after prompt generation so you can create/upload
    # short looping scene animations; render then uses those exclusively.
    mode: str = "automatic"

    class Config:
        json_schema_extra = {
            "example": {
                "project_name": "taoism-alan-watts",
                "topic": "Taoism and the philosophy of Alan Watts",
                "output_dir": "projects/taoism-alan-watts/output",
                "tts_provider": "edge-tts",
                "whisper_model": "base",
                "target_duration_minutes": 10.0
            }
        }
