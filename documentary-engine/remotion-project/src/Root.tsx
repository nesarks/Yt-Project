import React from "react";
import { Composition } from "remotion";
import {
  DocumentaryVideo,
  DocumentaryVideoProps,
  SceneMap,
} from "./DocumentaryVideo";

const FPS = 30;
const DEFAULT_DURATION_SECONDS = 60;

const DEFAULT_SCENE_MAP: SceneMap = {
  title: "Preview",
  total_scenes: 1,
  scenes: [
    {
      beat_name: "preview_1",
      start_time: 0,
      end_time: DEFAULT_DURATION_SECONDS,
      duration: DEFAULT_DURATION_SECONDS,
      action: "stickman idle, occasional gesture",
      background_style: "gradient",
      notes: "",
    },
  ],
  total_duration: DEFAULT_DURATION_SECONDS,
};

const defaultProps: DocumentaryVideoProps = {
  sceneMap: DEFAULT_SCENE_MAP,
  audioPath: "",
};

export const RemotionRoot: React.FC = () => (
  <Composition
    id="DocumentaryVideo"
    component={DocumentaryVideo}
    fps={FPS}
    width={1920}
    height={1080}
    defaultProps={defaultProps}
    calculateMetadata={async ({ props }) => {
      const totalDuration =
        (props as DocumentaryVideoProps).sceneMap?.total_duration ??
        DEFAULT_DURATION_SECONDS;
      return {
        durationInFrames: Math.max(1, Math.round(totalDuration * FPS)),
        props: props as DocumentaryVideoProps,
      };
    }}
  />
);
