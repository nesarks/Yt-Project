import React from "react";
import { useCurrentFrame, interpolate } from "remotion";

// ---------------------------------------------------------------------------
// Pose type and definitions
// ---------------------------------------------------------------------------

export type Pose = "idle" | "sit" | "walk" | "gesture" | "look_up" | "stand";

interface LimbAngles {
  /** Upper body tilt from vertical, degrees */
  bodyTilt: number;
  /** Left arm angle from horizontal, degrees (positive = up) */
  leftArmAngle: number;
  /** Right arm angle from horizontal, degrees (positive = up) */
  rightArmAngle: number;
  /** Left leg angle from vertical, degrees (positive = outward) */
  leftLegAngle: number;
  /** Right leg angle from vertical, degrees (positive = outward) */
  rightLegAngle: number;
  /** Vertical offset of the whole figure (positive = up) */
  baseY: number;
}

const POSES: Record<Pose, LimbAngles> = {
  idle: {
    bodyTilt: 0,
    leftArmAngle: -20,
    rightArmAngle: -20,
    leftLegAngle: 8,
    rightLegAngle: -8,
    baseY: 0,
  },
  sit: {
    bodyTilt: 5,
    leftArmAngle: -30,
    rightArmAngle: -30,
    leftLegAngle: 70,
    rightLegAngle: -70,
    baseY: 30,
  },
  walk: {
    bodyTilt: 8,
    leftArmAngle: 30,
    rightArmAngle: -30,
    leftLegAngle: -30,
    rightLegAngle: 30,
    baseY: 0,
  },
  gesture: {
    bodyTilt: 3,
    leftArmAngle: 60,
    rightArmAngle: -10,
    leftLegAngle: 10,
    rightLegAngle: -10,
    baseY: 0,
  },
  look_up: {
    bodyTilt: -8,
    leftArmAngle: -25,
    rightArmAngle: -25,
    leftLegAngle: 8,
    rightLegAngle: -8,
    baseY: 0,
  },
  stand: {
    bodyTilt: 0,
    leftArmAngle: -5,
    rightArmAngle: -5,
    leftLegAngle: 5,
    rightLegAngle: -5,
    baseY: 0,
  },
};

// ---------------------------------------------------------------------------
// Action string → pose mapping
// ---------------------------------------------------------------------------

export function actionToPose(action: string): Pose {
  const lower = action.toLowerCase();
  if (lower.includes("sit")) return "sit";
  if (lower.includes("look up") || lower.includes("look_up")) return "look_up";
  if (lower.includes("walk")) return "walk";
  if (lower.includes("gesture")) return "gesture";
  if (lower.includes("stand")) return "stand";
  return "idle";
}

// ---------------------------------------------------------------------------
// Geometry helpers
// ---------------------------------------------------------------------------

function toRad(deg: number): number {
  return (deg * Math.PI) / 180;
}

/** Endpoint of a line given origin, length, and angle from upward vertical */
function limbEnd(
  ox: number,
  oy: number,
  length: number,
  angleFromVertical: number
): [number, number] {
  const rad = toRad(angleFromVertical);
  return [ox + length * Math.sin(rad), oy + length * Math.cos(rad)];
}

// ---------------------------------------------------------------------------
// Stickman component
// ---------------------------------------------------------------------------

interface StickmanProps {
  pose: Pose;
}

export const Stickman: React.FC<StickmanProps> = ({ pose }) => {
  const frame = useCurrentFrame();

  // Gentle breathing bob — ~3px vertical, period 90 frames
  const bob = interpolate(
    Math.sin((frame / 90) * 2 * Math.PI),
    [-1, 1],
    [-3, 3]
  );

  const p = POSES[pose] ?? POSES.idle;

  // Figure dimensions
  const cx = 120;           // horizontal center
  const headR = 18;
  const headCy = 60 + p.baseY + bob;
  const neckY = headCy + headR;
  const hipY = neckY + 60;  // body length
  const limbLen = 50;

  // Body tilt pivot at neck, applied to hips + limbs via rotation
  const bodyAngle = p.bodyTilt;

  // Hip position after body tilt
  const [hipX, hipYCalc] = limbEnd(cx, neckY, 60, bodyAngle);

  // Arms — attach at shoulder (1/4 down body)
  const shoulderY = neckY + 15;
  const [shoulderX] = limbEnd(cx, neckY, 15, bodyAngle);

  const [leftArmX, leftArmY] = limbEnd(
    shoulderX, shoulderY, limbLen, -p.leftArmAngle - 90
  );
  const [rightArmX, rightArmY] = limbEnd(
    shoulderX, shoulderY, limbLen, -p.rightArmAngle + 90
  );

  // Legs — attach at hips
  const [leftLegX, leftLegY] = limbEnd(hipX, hipYCalc, limbLen, p.leftLegAngle);
  const [rightLegX, rightLegY] = limbEnd(
    hipX, hipYCalc, limbLen, p.rightLegAngle
  );

  const stroke = "#2c2c2c";
  const strokeW = 3;
  const lineCap: React.SVGProps<SVGLineElement>["strokeLinecap"] = "round";

  return (
    <svg
      width={240}
      height={240}
      viewBox="0 0 240 240"
      style={{ overflow: "visible" }}
    >
      {/* Head */}
      <circle
        cx={cx}
        cy={headCy}
        r={headR}
        stroke={stroke}
        strokeWidth={strokeW}
        fill="none"
      />
      {/* Body */}
      <line
        x1={cx} y1={neckY}
        x2={hipX} y2={hipYCalc}
        stroke={stroke} strokeWidth={strokeW} strokeLinecap={lineCap}
      />
      {/* Left arm */}
      <line
        x1={shoulderX} y1={shoulderY}
        x2={leftArmX} y2={leftArmY}
        stroke={stroke} strokeWidth={strokeW} strokeLinecap={lineCap}
      />
      {/* Right arm */}
      <line
        x1={shoulderX} y1={shoulderY}
        x2={rightArmX} y2={rightArmY}
        stroke={stroke} strokeWidth={strokeW} strokeLinecap={lineCap}
      />
      {/* Left leg */}
      <line
        x1={hipX} y1={hipYCalc}
        x2={leftLegX} y2={leftLegY}
        stroke={stroke} strokeWidth={strokeW} strokeLinecap={lineCap}
      />
      {/* Right leg */}
      <line
        x1={hipX} y1={hipYCalc}
        x2={rightLegX} y2={rightLegY}
        stroke={stroke} strokeWidth={strokeW} strokeLinecap={lineCap}
      />
    </svg>
  );
};
