# Architecture Overview

## Core Principle

**Modular pipeline with JSON contracts.**

Each stage is independent. Stages communicate through validated JSON files.

If you replace ResearchEngine later, nothing else changes.

## Folder Structure

- **core/**: Pydantic types and utilities
- **research/**: Topic research
- **script/**: Script generation
- **voice/**: TTS generation
- **timestamps/**: Whisper processing
- **scene_planner/**: Scene mapping
- **prompt_generator/**: Visual prompts
- **renderer/**: Remotion integration
- **shared/**: Constants and helpers

## JSON Contracts

See `docs/json_contracts.md` for detailed schema for each stage.

## Design Principles

1. **Single Responsibility**: Each engine does one thing
2. **Loose Coupling**: Stages communicate only through JSON
3. **High Cohesion**: Related logic stays together
4. **Testability**: Each stage can be tested independently
5. **Simplicity**: No infrastructure until needed

## Future Evolution

```
v0.1: Local pipeline
v0.2: CLI interface
v0.3: Web dashboard
v0.4: FastAPI backend
v0.5: Database + persistence
v0.6: Background workers
v1.0: Production platform
```
