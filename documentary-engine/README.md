# Documentary Engine

A modular pipeline for generating philosophical documentaries with AI.

## Quick Start

```bash
# 1. Install dependencies (Python 3.10–3.14 supported)
pip install -r requirements.txt

# 2. Install ffmpeg (required for rendering — see "Rendering" section below)

# 3. Set your LLM API key(s) — Gemini is tried first, Groq is the fallback.
#    Set at least one; both is recommended for automatic failover.
export GEMINI_API_KEY="your-key-here"  # free at https://aistudio.google.com/apikey
export GROQ_API_KEY="your-key-here"    # free at https://console.groq.com/keys

# 4. Run the pipeline
python main.py --topic "Taoism by Alan Watts" --project taoism-alan-watts

# Output saved to: projects/taoism-alan-watts/output/
```

## Architecture

Each stage is a Python module with a single `run()` method:

- **research/**: Topic research
- **script/**: Narration writing
- **voice/**: Text-to-speech
- **timestamps/**: Word-level timing (Whisper)
- **scene_planner/**: Map narrative to visuals
- **prompt_generator/**: Generate visual prompts
- **image_gen/**: AI still-image generation (Pollinations.ai, no API key)
- **caption_generator/**: Phrase-based ASS subtitle generation
- **renderer/**: Render final video (pure ffmpeg — Ken Burns + captions)

All communication via JSON contracts (see `core/types.py`).

## Pipeline Flow

```
Topic → Research → Script → Voice → Timestamps → Scenes → Prompts → Images → Captions → Video
        ↓          ↓        ↓        ↓           ↓        ↓         ↓        ↓
      01_research  02_script  voice.mp3  04_timestamps  05_scene_map  06_prompts  07_images  08_captions  final.mp4
```

## Automatic vs. Manual mode

Voice generation and Whisper timestamps always run first, so scene timing
is finalized before any visuals are created — this applies in both modes.

```bash
# Automatic (default): fully hands-off, AI images + Ken Burns
python main.py --topic "Taoism by Alan Watts" --project my-project

# Manual: pipeline pauses after prompt generation so you can create your
# own short looping scene animations
python main.py --topic "Taoism by Alan Watts" --project my-project --mode manual
```

**Automatic mode** ignores any manually-placed files entirely — every run
generates fresh AI images via Pollinations.ai and animates them with Ken
Burns, with no chance of silently picking up leftover manual assets from a
previous experiment.

**Manual mode**:
1. Runs Research → Script → Voice → Timestamps → Scenes → Prompts as normal.
2. `PromptGeneratorEngine` produces **animation-oriented** prompts instead
   of static-image prompts — each one describes a short, seamlessly-looping
   clip sized to that scene's exact duration (e.g. *"Short looping
   animation clip, 37.2 seconds, designed to loop seamlessly..."*).
3. The pipeline **pauses** and prints instructions, plus writes
   `output/scene_videos/DURATIONS.txt` (each scene's name + target duration).
4. You create a short looping animation per scene (using the prompts as a
   creative brief, in whatever tool you like) and save it as
   `output/scene_videos/<scene_name>.mp4` (matching the prompt/scene names).
5. Finish the pipeline:
   ```bash
   python resume_render.py --project my-project --mode manual
   ```
   This runs Caption Generation + Render only — image generation is
   skipped entirely, and every scene's visual comes directly from your
   uploaded clip (looped/trimmed to fit, same as the existing manual-video
   renderer support). No AI images are ever created in manual mode.

The rest of the workflow (research, script, voice, timestamps, scene
planning, captions, audio overlay) is identical in both modes — only the
*source* of each scene's visual changes.

## LLM provider fallback (Gemini → Groq)

`ResearchEngine` and `ScriptEngine` use a shared `LLMClient`
(`core/llm_client.py`) that tries **Gemini first**, and automatically
falls back to **Groq** if Gemini hits a rate/quota limit, fails, or isn't
configured at all:

- Set only `GEMINI_API_KEY` → uses Gemini exclusively
- Set only `GROQ_API_KEY` → uses Groq exclusively
- Set both → Gemini first, Groq as automatic failover once Gemini's quota
  is hit (you'll see `→ Gemini quota/rate limit reached ...; falling back
  to Groq...` in the console when this happens)
- Set neither → raises a clear error at startup

Default models: `gemini-2.5-flash` and `llama-3.3-70b-versatile`,
both overridable via constructor arguments if you want to swap them.

## Implementation Status

- [x] ResearchEngine (Gemini → Groq fallback)
- [x] ScriptEngine (Gemini → Groq fallback)
- [x] TTSEngine (edge-tts, en-US-AndrewNeural)
- [x] WhisperEngine (faster-whisper, local)
- [x] ScenePlannerEngine
- [x] PromptGeneratorEngine
- [x] ImageGenEngine (Pollinations.ai)
- [x] CaptionGeneratorEngine (ASS subtitles)
- [x] RendererEngine (pure ffmpeg, Ken Burns)

---

## Rendering (ffmpeg + AI images + Ken Burns)

The renderer is pure ffmpeg — no Node.js, no browser, no Remotion. It turns
AI-generated still images into a documentary-style video with subtle camera
motion, narration audio, and burned-in captions.

### Prerequisite: install ffmpeg

```bash
# Linux (Debian/Ubuntu)
sudo apt install ffmpeg

# macOS
brew install ffmpeg
```

`ffmpeg` and `ffprobe` must both be on your `PATH`. The renderer checks for
both at startup and raises a clear error if either is missing.

### Image generation — Pollinations.ai (with manual override)

`ImageGenEngine` needs one still image per scene. For each scene, it first
checks whether you've already dropped a **manually-created image** into
`output/images/`, and only falls back to AI generation if none is found.

**To supply your own images:** name each file after the matching scene's
`beat_name` from `05_scene_map.json` (same as `06_prompts.json`'s
`scene_name`), e.g.:

```
projects/<project>/output/images/hook_1.png
projects/<project>/output/images/setup_1.jpg
projects/<project>/output/images/development_1.png
...
```

Supported extensions: `.png`, `.jpg`, `.jpeg`, `.webp` (checked in that
order). Any scene without a matching file falls back to auto-generation via
[Pollinations.ai](https://pollinations.ai)'s free, public image endpoint:

### Manual scene videos (skip images entirely for a scene)

If you'd rather hand-produce a full short video clip for a scene instead of
an animated still image, drop it into `output/scene_videos/`, named after
the same `beat_name` (one-to-one, same convention as manual images):

```
projects/<project>/output/scene_videos/hook_1.mp4
projects/<project>/output/scene_videos/development_2.mov
...
```

Supported extensions: `.mp4`, `.mov`, `.webm`, `.mkv`. For any scene with a
manual video:
- `ImageGenEngine` **skips image resolution entirely** for that scene (no
  Pollinations call, no manual-image lookup needed).
- `RendererEngine` uses your video directly instead of a Ken Burns clip. It
  is automatically looped (if shorter) or trimmed (if longer) to exactly
  match the scene's target duration, then scaled/cropped to 1920×1080 —
  no need to match the duration or resolution exactly yourself.

**To see how long each scene should be** before creating your clips, run:

```bash
python scene_video_durations.py --project taoism-alan-watts
```

This prints each scene's target duration and action, and writes the same
list to `output/scene_videos/DURATIONS.txt` for reference while you work.

```
GET https://image.pollinations.ai/prompt/{url_encoded_prompt}
    ?width=1024&height=576&model=flux&nologo=true&seed=<scene index>
```

- **No API key, authentication, or environment variables required.**
- Each request has a 30 second timeout and retries once (2 attempts total)
  on timeout, connection error, or non-200 response, waiting 2 seconds
  between attempts.
- Auto-generated images are saved to `output/images/<scene_name>.png`.
- The engine sleeps 1 second after each successful auto-generation to stay
  polite to the free public endpoint (manual images skip this entirely,
  since no network call is made for them).

### Captions — ASS subtitles

`CaptionGeneratorEngine` groups Whisper's word-level timestamps into
readable **phrase-based** captions (2–8 words, capped at ~3 seconds each —
never one word per subtitle) and writes a styled Advanced SubStation Alpha
(`.ass`) file to `output/subtitles/subtitles.ass`:

- Rounded font, white text, black outline, soft shadow
- Fade in/fade out per caption
- Bottom-center alignment with generous margins
- Readable on both light and dark backgrounds

Styling lives entirely in the `.ass` file (via ASS style directives), not
hardcoded into ffmpeg command-line flags.

### Rendering pipeline — Ken Burns via ffmpeg

For every scene, `RendererEngine`:

1. Scales its AI-generated image up and crops it to a large canvas
   (preserving aspect ratio, no distortion).
2. Applies a **Ken Burns** camera movement via ffmpeg's `zoompan` filter,
   alternating between five subtle, documentary-style movements per scene:
   `zoom_in → zoom_out → pan_left → pan_right → diagonal_drift` (repeating).
3. Renders the scene to its own clip in `output/scene_clips/`.

After all scene clips are rendered:

4. Concatenates them (ffmpeg `concat` demuxer) into `output/video_silent.mp4`.
5. Overlays the narration audio and burns in the `.ass` captions (ffmpeg
   `ass` filter) in a single pass, producing `output/final.mp4`.

Intermediate files (`scene_clips/`, `concat_list.txt`, `video_silent.mp4`)
are deleted after a successful render. To keep them for debugging:

```bash
KEEP_INTERMEDIATE_FILES=1 python main.py --topic "..." --project "..."
```

Every ffmpeg invocation's full stdout/stderr is captured to
`output/ffmpeg_render.log`; failures raise a clear `RuntimeError` pointing
to that log rather than dumping raw ffmpeg output to the console.

### Output

`RenderOutput` (`09_render.json`) reports the real measured duration
(via `ffprobe`) and real file size of `final.mp4`, with
`"renderer": "ffmpeg-kenburns"`.

---

## Note on `remotion-project/`

An earlier version of this pipeline rendered video with
[Remotion](https://www.remotion.dev/) (a Node.js/React animation
framework) driving an SVG stickman. That folder still exists on disk for
reference but is **no longer used anywhere in the pipeline** — rendering
is now entirely ffmpeg-based, with no Node.js/React dependency.
