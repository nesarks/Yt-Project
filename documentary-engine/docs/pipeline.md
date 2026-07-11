# Pipeline Overview

## Stages

The documentary engine runs seven sequential stages. Each stage reads JSON from the previous stage (or config) and writes JSON to the project output directory.

| Stage | Engine | Input | Output File |
|-------|--------|-------|-------------|
| 1 | ResearchEngine | topic | `01_research.json` |
| 2 | ScriptEngine | research | `02_script.json` |
| 3 | TTSEngine | script | `03_voice.json`, `voice.mp3` |
| 4 | WhisperEngine | voice.mp3 | `04_timestamps.json` |
| 5 | ScenePlannerEngine | script + timestamps | `05_scene_map.json` |
| 6 | PromptGeneratorEngine | scene map | `06_prompts.json` |
| 7 | RendererEngine | scene map + audio | `07_render.json`, `video_raw.mp4` |

## Running the Pipeline

```bash
python main.py --topic "Your topic" --project your-project-name
```

Optional flags:

- `--tts edge-tts` — TTS provider (default: edge-tts)
- `--duration 10.0` — Target duration in minutes (default: 10.0)

## Project Layout

Each project lives under `projects/<project-name>/`:

```
projects/taoism-alan-watts/
├── config.yaml
├── input/
└── output/
    ├── 01_research.json
    ├── 02_script.json
    ├── ...
    ├── voice.mp3
    └── video_raw.mp4
```

## Implementing an Engine

1. Open the engine module (e.g. `research/engine.py`)
2. Implement `run()` to return a dict matching the Pydantic model in `core/types.py`
3. Validate output with the model before returning
4. Run the pipeline — it will fail at the next unimplemented stage
