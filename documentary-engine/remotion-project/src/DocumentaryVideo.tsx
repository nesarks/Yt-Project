import React from "react";
import { AbsoluteFill, Audio, Series, getInputProps, staticFile } from "remotion";
import { Background, BackgroundStyle } from "./Background";
import { Stickman, actionToPose } from "./Stickman";

// ---------------------------------------------------------------------------
// Types matching the Python SceneMapOutput / SceneEntry schema
// ---------------------------------------------------------------------------

export interface SceneEntry {
  beat_name: string;
  start_time: number;
  end_time: number;
  duration: number;
  action: string;
  background_style: string;
  notes: string;
}

export interface SceneMap {
  title: string;
  total_scenes: number;
  scenes: SceneEntry[];
  total_duration: number;
}

export interface DocumentaryVideoProps {
  sceneMap: SceneMap;
  audioPath: string;
}

const FPS = 30;

const DEFAULT_SCENE_MAP: SceneMap = {
  title: "",
  total_scenes: 0,
  scenes: [],
  total_duration: 30,
};

// ---------------------------------------------------------------------------
// Input validation helpers
// ---------------------------------------------------------------------------

/**
 * Basic runtime shape guard for scene map data coming from an external JSON
 * props file. Malformed/tampered input falls back to a safe empty default
 * instead of being trusted blindly.
 */
function isValidSceneEntry(value: unknown): value is SceneEntry {
  if (typeof value !== "object" || value === null) return false;
  const s = value as Record<string, unknown>;
  return (
    typeof s.beat_name === "string" &&
    typeof s.start_time === "number" &&
    typeof s.end_time === "number" &&
    typeof s.duration === "number" &&
    typeof s.action === "string" &&
    typeof s.background_style === "string"
  );
}

function sanitizeSceneMap(input: unknown): SceneMap {
  if (typeof input !== "object" || input === null) return DEFAULT_SCENE_MAP;
  const candidate = input as Partial<SceneMap>;

  if (!Array.isArray(candidate.scenes)) return DEFAULT_SCENE_MAP;

  const validScenes = candidate.scenes.filter(isValidSceneEntry);
  if (validScenes.length !== candidate.scenes.length) {
    console.warn(
      `[DocumentaryVideo] Dropped ${
        candidate.scenes.length - validScenes.length
      } malformed scene entr(y/ies) from sceneMap props.`
    );
  }

  const totalDuration =
    typeof candidate.total_duration === "number"
      ? candidate.total_duration
      : validScenes.reduce((sum, s) => sum + s.duration, 0) || 30;

  return {
    title: typeof candidate.title === "string" ? candidate.title : "",
    total_scenes: validScenes.length,
    scenes: validScenes,
    total_duration: totalDuration,
  };
}

/**
 * Restrict audioPath to a bare filename so it can only ever resolve inside
 * the Remotion public/ folder via staticFile() — strips any path separators
 * or ".." traversal sequences that a tampered props file might contain.
 */
function sanitizeAudioPath(input: unknown): string {
  if (typeof input !== "string" || input.length === 0) return "";
  const basename = input.split(/[\\/]/).pop() ?? "";
  if (basename === "" || basename === "." || basename === "..") return "";
  return basename;
}

// ---------------------------------------------------------------------------
// Main composition
// ---------------------------------------------------------------------------

export const DocumentaryVideo: React.FC<DocumentaryVideoProps> = ({
  sceneMap,
  audioPath,
}) => {
  const safeSceneMap = sanitizeSceneMap(sceneMap);
  const safeAudioPath = sanitizeAudioPath(audioPath);

  return (
    <AbsoluteFill style={{ backgroundColor: "#2c2c2c" }}>
      {/* Narration audio — served from remotion-project/public/ via staticFile */}
      {safeAudioPath ? (
        <Audio src={staticFile(safeAudioPath)} startFrom={0} />
      ) : null}

      {/* Scene sequence */}
      <Series>
        {safeSceneMap.scenes.map((scene) => {
          const durationInFrames = Math.max(
            1,
            Math.round(scene.duration * FPS)
          );
          const pose = actionToPose(scene.action);
          const bgStyle = (scene.background_style as BackgroundStyle) ?? "gradient";

          return (
            <Series.Sequence
              key={scene.beat_name}
              durationInFrames={durationInFrames}
            >
              <AbsoluteFill>
                {/* Background layer */}
                <Background style={bgStyle} />

                {/* Stickman centered at bottom third */}
                <AbsoluteFill
                  style={{
                    display: "flex",
                    alignItems: "flex-end",
                    justifyContent: "center",
                    paddingBottom: 200,
                  }}
                >
                  <Stickman pose={pose} />
                </AbsoluteFill>
              </AbsoluteFill>
            </Series.Sequence>
          );
        })}
      </Series>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------------------
// Default export reading from Remotion input props (used by Root.tsx)
// ---------------------------------------------------------------------------

export const DocumentaryVideoWithProps: React.FC = () => {
  const props = getInputProps() as Partial<DocumentaryVideoProps>;
  const sceneMap = sanitizeSceneMap(props.sceneMap);
  const audioPath = sanitizeAudioPath(props.audioPath);

  return <DocumentaryVideo sceneMap={sceneMap} audioPath={audioPath} />;
};
