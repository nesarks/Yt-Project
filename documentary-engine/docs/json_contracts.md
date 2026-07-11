# JSON Contracts

This document describes the JSON schema for each pipeline stage.

(Auto-generated from core/types.py — see there for authoritative definitions and examples)

## research.json

From `ResearchOutput`

```json
{
  "topic": "string",
  "sources": ["string"],
  "key_concepts": ["string"],
  "summary": "string"
}
```

## script.json

From `ScriptOutput`

```json
{
  "title": "string",
  "paragraphs": [
    {
      "text": "string",
      "stage": "hook|setup|development|reframe|close",
      "pause_after": boolean,
      "estimated_duration_seconds": number
    }
  ],
  "total_word_count": number,
  "estimated_duration_seconds": number,
  "full_text": "string"
}
```

## voice.json

From `VoiceOutput`

```json
{
  "audio_file_path": "string",
  "duration_seconds": number,
  "word_count": number,
  "sample_rate": number,
  "provider": "edge-tts|elevenlabs"
}
```

## timestamps.json

From `TimestampsOutput`

```json
{
  "words": [
    {
      "word": "string",
      "start": number,
      "end": number,
      "confidence": number
    }
  ],
  "total_duration": number,
  "source_audio_file": "string",
  "whisper_model": "base|small|medium|large"
}
```

## scene_map.json

From `SceneMapOutput`

```json
{
  "title": "string",
  "total_scenes": number,
  "scenes": [
    {
      "beat_name": "string",
      "start_time": number,
      "end_time": number,
      "duration": number,
      "action": "string",
      "background_style": "gradient|solid|parallax",
      "notes": "string"
    }
  ],
  "total_duration": number
}
```

(See core/types.py for complete definitions)
