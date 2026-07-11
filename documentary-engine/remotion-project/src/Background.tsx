import React from "react";
import { useCurrentFrame, interpolate } from "remotion";

export type BackgroundStyle = "gradient" | "solid" | "parallax";

interface BackgroundProps {
  style: BackgroundStyle;
}

// ---------------------------------------------------------------------------
// Muted zen palette
// ---------------------------------------------------------------------------
const COLORS = {
  warmGray: "#b0a8a0",
  softBlue: "#8ba7b8",
  dustyPurple: "#9b8fa8",
  paleBlue: "#c5d5de",
  cream: "#e8e0d8",
  deepSlate: "#4a5260",
};

// ---------------------------------------------------------------------------
// Gradient background — slow animated stop offset
// ---------------------------------------------------------------------------
const GradientBackground: React.FC = () => {
  const frame = useCurrentFrame();

  // Slow oscillation of the gradient angle, period ~600 frames
  const angle = interpolate(frame, [0, 600], [135, 225], {
    extrapolateRight: "clamp",
  });

  // Subtle stop shift — the gradient "breathes" gently
  const stopShift = interpolate(
    Math.sin((frame / 300) * Math.PI),
    [-1, 1],
    [0.0, 0.15]
  );

  const id = "bgGrad";
  const rad = (angle * Math.PI) / 180;
  const x2 = 0.5 + 0.5 * Math.cos(rad);
  const y2 = 0.5 + 0.5 * Math.sin(rad);

  return (
    <svg
      width="1920"
      height="1080"
      viewBox="0 0 1920 1080"
      style={{ position: "absolute", top: 0, left: 0 }}
    >
      <defs>
        <linearGradient id={id} x1="0" y1="0" x2={x2} y2={y2}>
          <stop offset={stopShift} stopColor={COLORS.deepSlate} />
          <stop offset={0.5 + stopShift} stopColor={COLORS.dustyPurple} />
          <stop offset={1} stopColor={COLORS.softBlue} />
        </linearGradient>
      </defs>
      <rect width="1920" height="1080" fill={`url(#${id})`} />
    </svg>
  );
};

// ---------------------------------------------------------------------------
// Solid background
// ---------------------------------------------------------------------------
const SolidBackground: React.FC = () => (
  <svg
    width="1920"
    height="1080"
    viewBox="0 0 1920 1080"
    style={{ position: "absolute", top: 0, left: 0 }}
  >
    <rect width="1920" height="1080" fill={COLORS.warmGray} />
  </svg>
);

// ---------------------------------------------------------------------------
// Parallax background — two soft blobs at different drift speeds
// ---------------------------------------------------------------------------
const ParallaxBackground: React.FC = () => {
  const frame = useCurrentFrame();

  // Layer 1 — slow drift, large blob
  const x1 = interpolate(frame, [0, 1200], [600, 900], {
    extrapolateRight: "clamp",
  });
  const y1 = interpolate(
    Math.sin((frame / 400) * Math.PI),
    [-1, 1],
    [300, 500]
  );

  // Layer 2 — faster drift, smaller blob
  const x2 = interpolate(frame, [0, 600], [1100, 800], {
    extrapolateRight: "clamp",
  });
  const y2 = interpolate(
    Math.sin((frame / 250) * Math.PI),
    [-1, 1],
    [600, 750]
  );

  return (
    <svg
      width="1920"
      height="1080"
      viewBox="0 0 1920 1080"
      style={{ position: "absolute", top: 0, left: 0 }}
    >
      <defs>
        <filter id="blur1">
          <feGaussianBlur stdDeviation="80" />
        </filter>
        <filter id="blur2">
          <feGaussianBlur stdDeviation="60" />
        </filter>
      </defs>
      {/* Base fill */}
      <rect width="1920" height="1080" fill={COLORS.deepSlate} />
      {/* Large slow blob */}
      <ellipse
        cx={x1}
        cy={y1}
        rx={380}
        ry={280}
        fill={COLORS.dustyPurple}
        opacity={0.45}
        filter="url(#blur1)"
      />
      {/* Smaller faster blob */}
      <ellipse
        cx={x2}
        cy={y2}
        rx={220}
        ry={180}
        fill={COLORS.softBlue}
        opacity={0.35}
        filter="url(#blur2)"
      />
    </svg>
  );
};

// ---------------------------------------------------------------------------
// Main export
// ---------------------------------------------------------------------------
export const Background: React.FC<BackgroundProps> = ({ style }) => {
  switch (style) {
    case "gradient":
      return <GradientBackground />;
    case "solid":
      return <SolidBackground />;
    case "parallax":
      return <ParallaxBackground />;
    default:
      return <GradientBackground />;
  }
};
