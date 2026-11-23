import React from "react";

export type CharacterKind =
  | "everyday_person"
  | "eccentric_hero"
  | "judge_boss"
  | "cat_sidekick"
  | "duck_sidekick"
  | "goat_sidekick"
  | "none";

export type PoseKind = "idle" | "walk" | "point" | "shock" | "laugh" | "sneak" | "celebrate" | "falling";

const CHAR_STYLES: Record<string, { top: string; accent: string; pants: string; hair: string; skin: string }> = {
  everyday_person: { top: "#4a6b73", accent: "#e5b853", pants: "#2f3640", hair: "#2b211c", skin: "#e0b08d" },
  eccentric_hero: { top: "#9c4a3b", accent: "#6ee7d8", pants: "#2b2736", hair: "#3d2616", skin: "#d9a682" },
  judge_boss: { top: "#2b2636", accent: "#d4a44a", pants: "#1f1b28", hair: "#5c5666", skin: "#d8a47f" },
};

const PinJoint: React.FC<{ cx: number; cy: number; r?: number }> = ({ cx, cy, r = 5.5 }) => (
  <g>
    <circle cx={cx} cy={cy} r={r} fill="#d6b478" stroke="#261f19" strokeWidth={2.2} />
    <circle cx={cx} cy={cy} r={r * 0.35} fill="#3a2f24" />
  </g>
);

export const StoryProp: React.FC<{ prop: string; t: number; x?: number; y?: number; scale?: number }> = ({
  prop,
  t,
  x = 0,
  y = 0,
  scale = 1,
}) => {
  if (!prop || prop === "none") return null;
  const bob = Math.sin(t * 3.2) * 8;
  return (
    <g transform={`translate(${x}, ${y + bob}) scale(${scale})`}>
      {prop === "coffee_mug" ? (
        <g>
          <rect x={-36} y={-40} width={72} height={82} rx={12} fill="#f3ead8" stroke="#1f1a17" strokeWidth={4} />
          <path d="M 36 -22 Q 66 -22 66 4 Q 66 28 36 28" fill="none" stroke="#f3ead8" strokeWidth={10} />
          <path d="M 36 -22 Q 66 -22 66 4 Q 66 28 36 28" fill="none" stroke="#1f1a17" strokeWidth={3.5} />
          <rect x={-30} y={-8} width={60} height={24} fill="#9c5a2d" stroke="#1f1a17" strokeWidth={2.5} />
          <path d="M -12 -52 Q -4 -74 -12 -92 M 12 -52 Q 20 -74 12 -92" fill="none" stroke="#f4d892" strokeWidth={4} strokeLinecap="round" opacity={0.7} />
        </g>
      ) : prop === "smartphone" ? (
        <g>
          <rect x={-38} y={-68} width={76} height={136} rx={14} fill="#252230" stroke="#d4a44a" strokeWidth={4.5} />
          <rect x={-30} y={-54} width={60} height={106} rx={6} fill="#6ee7d8" opacity={0.88} />
          <circle cx={0} cy={59} r={4} fill="#d4a44a" />
        </g>
      ) : prop === "letter_scroll" ? (
        <g>
          <rect x={-55} y={-42} width={110} height={84} rx={8} fill="#f5ecd8" stroke="#2c241d" strokeWidth={4} />
          <line x1={-36} y1={-16} x2={36} y2={-16} stroke="#5c4f42" strokeWidth={4} />
          <line x1={-36} y1={4} x2={36} y2={4} stroke="#5c4f42" strokeWidth={4} />
          <line x1={-36} y1={24} x2={14} y2={24} stroke="#5c4f42" strokeWidth={4} />
          <circle cx={34} cy={28} r={14} fill="#b83b32" stroke="#2c241d" strokeWidth={2.5} />
        </g>
      ) : prop === "mystery_box" ? (
        <g>
          <rect x={-54} y={-46} width={108} height={92} rx={8} fill="#b67d46" stroke="#1f1a17" strokeWidth={4} />
          <line x1={0} y1={-46} x2={0} y2={46} stroke="#d4a44a" strokeWidth={12} />
          <line x1={-54} y1={0} x2={54} y2={0} stroke="#d4a44a" strokeWidth={12} />
          <text x={0} y={14} textAnchor="middle" fill="#1f1a17" fontSize={44} fontWeight="bold" fontFamily="Georgia, serif">?</text>
        </g>
      ) : prop === "trophy_crown" ? (
        <g>
          <path d="M -56 32 L -46 -32 L -16 0 L 0 -46 L 16 0 L 46 -32 L 56 32 Z" fill="#e5b853" stroke="#1f1a17" strokeWidth={4} strokeLinejoin="round" />
          <rect x={-58} y={28} width={116} height={18} rx={6} fill="#c49234" stroke="#1f1a17" strokeWidth={3.5} />
          <circle cx={0} cy={-46} r={8} fill="#6ee7d8" stroke="#1f1a17" strokeWidth={2.5} />
        </g>
      ) : prop === "alarm_clock" ? (
        <g transform={`rotate(${Math.sin(t * 22) * 5})`}>
          <circle cx={0} cy={0} r={52} fill="#b83b32" stroke="#1f1a17" strokeWidth={4} />
          <circle cx={0} cy={0} r={40} fill="#f5ecd8" stroke="#1f1a17" strokeWidth={3} />
          <line x1={0} y1={0} x2={0} y2={-24} stroke="#1f1a17" strokeWidth={4.5} strokeLinecap="round" />
          <line x1={0} y1={0} x2={20} y2={10} stroke="#b83b32" strokeWidth={4} strokeLinecap="round" />
        </g>
      ) : prop === "floating_cloud" ? (
        <g>
          <circle cx={-34} cy={8} r={30} fill="#f3ead8" stroke="#2c241d" strokeWidth={3.5} />
          <circle cx={0} cy={-10} r={38} fill="#f3ead8" stroke="#2c241d" strokeWidth={3.5} />
          <circle cx={36} cy={8} r={28} fill="#f3ead8" stroke="#2c241d" strokeWidth={3.5} />
          <rect x={-42} y={12} width={84} height={26} fill="#f3ead8" />
        </g>
      ) : prop === "rubber_duck" ? (
        <g>
          <ellipse cx={0} cy={14} rx={48} ry={30} fill="#f2c94c" stroke="#1f1a17" strokeWidth={4} />
          <circle cx={26} cy={-22} r={24} fill="#f2c94c" stroke="#1f1a17" strokeWidth={4} />
          <polygon points="48,-24 72,-18 48,-12" fill="#e67e22" stroke="#1f1a17" strokeWidth={3} />
          <circle cx={34} cy={-28} r={4} fill="#1f1a17" />
        </g>
      ) : prop === "pizza_slice" ? (
        <g>
          <polygon points="0,-58 52,46 -52,46" fill="#f2c94c" stroke="#1f1a17" strokeWidth={4} strokeLinejoin="round" />
          <rect x={-54} y={38} width={108} height={16} rx={6} fill="#c48a47" stroke="#1f1a17" strokeWidth={3.5} />
          <circle cx={-8} cy={0} r={9} fill="#b83b32" />
          <circle cx={14} cy={18} r={9} fill="#b83b32" />
          <circle cx={-16} cy={24} r={8} fill="#b83b32" />
        </g>
      ) : prop === "magnifying_glass" ? (
        <g>
          <line x1={26} y1={26} x2={68} y2={68} stroke="#8b5a2b" strokeWidth={14} strokeLinecap="round" />
          <circle cx={0} cy={0} r={40} fill="#6ee7d8" fillOpacity={0.35} stroke="#d4a44a" strokeWidth={8} />
        </g>
      ) : prop === "megaphone" ? (
        <g>
          <polygon points="-50,-12 46,-46 46,46 -50,12" fill="#b83b32" stroke="#1f1a17" strokeWidth={4} strokeLinejoin="round" />
          <rect x={-32} y={12} width={18} height={36} rx={4} fill="#2c241d" />
        </g>
      ) : null}
    </g>
  );
};

export const StoryCharacter: React.FC<{
  kind: CharacterKind;
  x: number;
  y: number;
  scale?: number;
  facing?: "right" | "left";
  pose?: PoseKind;
  t: number;
  phase?: number;
}> = ({ kind, x, y, scale = 1, facing = "right", pose = "idle", t, phase = 0 }) => {
  if (kind === "none") return null;
  const dir = facing === "left" ? -1 : 1;
  const breathe = Math.sin(t * 2.5 + phase) * 3;
  const blink = ((t + phase * 0.7) % 3.3) > 3.15 && pose !== "shock";

  // Cute Paper-Cutout Animal Sidekicks (Cat, Duck, Goat)
  if (kind === "cat_sidekick" || kind === "duck_sidekick" || kind === "goat_sidekick") {
    const hop = pose === "walk" || pose === "celebrate" ? Math.abs(Math.sin(t * 6 + phase)) * -22 : breathe;
    const rot = pose === "falling" ? Math.sin(t * 5) * 20 : Math.sin(t * 2 + phase) * 3;
    return (
      <g transform={`translate(${x}, ${y + hop}) scale(${dir * scale}, ${scale}) rotate(${rot})`}>
        <ellipse cx={0} cy={0} rx={85} ry={105} fill="#f4d084" opacity={0.12} />
        {kind === "duck_sidekick" ? (
          <g>
            <ellipse cx={0} cy={22} rx={68} ry={44} fill="#f2c94c" stroke="#1f1a17" strokeWidth={4} />
            <circle cx={34} cy={-36} r={34} fill="#f2c94c" stroke="#1f1a17" strokeWidth={4} />
            <polygon points="64,-40 96,-30 64,-22" fill="#e67e22" stroke="#1f1a17" strokeWidth={3.5} />
            <circle cx={44} cy={-44} r={5} fill="#1f1a17" />
            <PinJoint cx={-8} cy={20} r={6} />
          </g>
        ) : kind === "goat_sidekick" ? (
          <g>
            <rect x={-58} y={-20} width={116} height={68} rx={22} fill="#e6dfd1" stroke="#1f1a17" strokeWidth={4} />
            <rect x={-44} y={42} width={18} height={46} rx={6} fill="#3a322c" stroke="#1f1a17" strokeWidth={3} />
            <rect x={26} y={42} width={18} height={46} rx={6} fill="#3a322c" stroke="#1f1a17" strokeWidth={3} />
            <ellipse cx={58} cy={-30} rx={34} ry={28} fill="#e6dfd1" stroke="#1f1a17" strokeWidth={4} />
            {/* Horns + Goatee */}
            <path d="M 42 -54 Q 32 -84 52 -88 M 62 -54 Q 68 -84 84 -82" fill="none" stroke="#8b5a2b" strokeWidth={7} strokeLinecap="round" />
            <polygon points="74,-8 86,16 66,4" fill="#d6cbb8" stroke="#1f1a17" strokeWidth={2.5} />
            <circle cx={68} cy={-34} r={5} fill="#1f1a17" />
            <PinJoint cx={38} cy={-12} r={6} />
          </g>
        ) : (
          <g>
            <ellipse cx={0} cy={22} rx={52} ry={58} fill="#d68c45" stroke="#1f1a17" strokeWidth={4} />
            <circle cx={0} cy={-50} r={38} fill="#d68c45" stroke="#1f1a17" strokeWidth={4} />
            <polygon points="-32,-74 -18,-108 -2,-80" fill="#d68c45" stroke="#1f1a17" strokeWidth={3.5} />
            <polygon points="32,-74 18,-108 2,-80" fill="#d68c45" stroke="#1f1a17" strokeWidth={3.5} />
            <circle cx={-12} cy={-52} r={5} fill="#1f1a17" />
            <circle cx={12} cy={-52} r={5} fill="#1f1a17" />
            <PinJoint cx={0} cy={-12} r={5.5} />
          </g>
        )}
      </g>
    );
  }

  // Articulated Human Paper-Cutout Puppet (FIXED ARM ANGLES — NEVER COVERS FACE!)
  const pal = CHAR_STYLES[kind] || CHAR_STYLES.everyday_person;
  const followLag = Math.sin((t - 0.14) * 3.0 + phase) * 5;

  let leftArmRot = 24 + Math.sin(t * 2.1 + phase) * 6;   // Positive rotates OUTWARD left
  let rightArmRot = -24 + Math.cos(t * 2.1 + phase) * 6; // Negative rotates OUTWARD right
  let leftLegRot = 0;
  let rightLegRot = 0;
  let bodyRot = Math.sin(t * 1.4 + phase) * 2;
  let headRot = Math.sin((t - 0.1) * 1.9 + phase) * 3.5;
  let bobY = breathe;

  if (pose === "walk") {
    const stride = Math.sin(t * 6.5 + phase);
    leftLegRot = stride * 24;
    rightLegRot = -stride * 24;
    leftArmRot = 20 + stride * 24;
    rightArmRot = -20 - stride * 24;
    bobY = Math.abs(Math.cos(t * 6.5 + phase)) * -8;
  } else if (pose === "point") {
    rightArmRot = -84 + Math.sin(t * 4) * 5;
    leftArmRot = 26;
  } else if (pose === "shock" || pose === "celebrate") {
    // Rotate OUTWARD & UP cleanly (left=+135, right=-135) — NEVER crosses over the face!
    leftArmRot = 132 + Math.sin(t * 7) * 8;
    rightArmRot = -132 - Math.sin(t * 7) * 8;
    bobY = Math.sin(t * 8) * 5;
  } else if (pose === "laugh") {
    leftArmRot = 65 + Math.sin(t * 10) * 10;
    rightArmRot = -65 - Math.sin(t * 10) * 10;
    bobY = Math.sin(t * 12) * 6;
  } else if (pose === "sneak") {
    bodyRot = 10;
    leftArmRot = 42;
    rightArmRot = -52;
    leftLegRot = -18;
    rightLegRot = 22;
  } else if (pose === "falling") {
    leftArmRot = 148 + Math.sin(t * 6) * 12;
    rightArmRot = -148 - Math.sin(t * 6) * 12;
    bodyRot = Math.sin(t * 3 + phase) * 12;
  }

  return (
    <g transform={`translate(${x}, ${y + bobY}) scale(${dir * scale}, ${scale}) rotate(${bodyRot})`}>
      <ellipse cx={0} cy={-40} rx={90} ry={178} fill="#f4d084" opacity={0.1} />

      {/* Back Leg */}
      <g transform={`translate(-18, 42) rotate(${leftLegRot})`}>
        <rect x={-13} y={0} width={26} height={88} rx={12} fill={pal.pants} stroke="#1f1a17" strokeWidth={3} />
        <ellipse cx={4} cy={92} rx={20} ry={10} fill="#1f1a17" />
        <PinJoint cx={0} cy={44} r={5} />
      </g>

      {/* Front Leg */}
      <g transform={`translate(18, 42) rotate(${rightLegRot})`}>
        <rect x={-13} y={0} width={26} height={88} rx={12} fill={pal.pants} stroke="#1f1a17" strokeWidth={3} />
        <ellipse cx={6} cy={92} rx={20} ry={10} fill="#1f1a17" />
        <PinJoint cx={0} cy={44} r={5} />
      </g>

      {/* Left Arm (anchored left shoulder, positive rotation swings outward-up!) */}
      <g transform={`translate(-42, -68) rotate(${leftArmRot})`}>
        <rect x={-11} y={0} width={22} height={74} rx={10} fill={pal.top} stroke="#1f1a17" strokeWidth={3} />
        <circle cx={0} cy={78} r={11} fill={pal.skin} stroke="#1f1a17" strokeWidth={2.5} />
        <PinJoint cx={0} cy={38} r={5} />
      </g>

      {/* Torso (Casual/Storybook Tunic or Coat — NOT always a finance suit!) */}
      <path d="M -44 -76 L 44 -76 L 36 46 L -36 46 Z" fill={pal.top} stroke="#1f1a17" strokeWidth={3.5} strokeLinejoin="round" />
      <circle cx={0} cy={-56} r={12} fill={pal.accent} stroke="#1f1a17" strokeWidth={2} />
      <line x1={-34} y1={34} x2={34} y2={34} stroke="#d4a44a" strokeWidth={2.5} strokeDasharray="4 6" />
      <PinJoint cx={-38} cy={-64} r={6} />
      <PinJoint cx={38} cy={-64} r={6} />
      <PinJoint cx={-18} cy={42} r={5.5} />
      <PinJoint cx={18} cy={42} r={5.5} />

      {/* Head */}
      <rect x={-11} y={-96} width={22} height={24} rx={6} fill={pal.skin} stroke="#1f1a17" strokeWidth={2.5} />
      <g transform={`translate(0, -128) rotate(${headRot})`}>
        <ellipse cx={0} cy={0} rx={32} ry={37} fill={pal.skin} stroke="#1f1a17" strokeWidth={3.5} />
        <path d="M -33 -8 C -34 -42, 26 -46, 32 -14 C 14 -24, -10 -24, -18 -2 C -20 10, -28 12, -33 -8 Z" fill={pal.hair} stroke="#1f1a17" strokeWidth={2.5} />
        {blink ? (
          <line x1={7} y1={-4} x2={18} y2={-4} stroke="#1f1a17" strokeWidth={3} strokeLinecap="round" />
        ) : (
          <>
            <ellipse cx={12} cy={-4} rx={5.8} ry={pose === "shock" ? 5.2 : 3.8} fill="#faf6ed" stroke="#1f1a17" strokeWidth={2} />
            <circle cx={13.8} cy={-4} r={2.3} fill="#1f1a17" />
          </>
        )}
        <path d={pose === "shock" ? "M 4 -16 Q 13 -23 22 -15" : "M 5 -13 Q 13 -17 20 -12"} fill="none" stroke="#1f1a17" strokeWidth={2.5} strokeLinecap="round" />
        {pose === "shock" || pose === "falling" ? (
          <ellipse cx={15} cy={17} rx={6} ry={7.5} fill="#3a1c1c" stroke="#1f1a17" strokeWidth={2} />
        ) : pose === "laugh" || pose === "celebrate" ? (
          <path d="M 6 12 Q 16 26 24 12 Z" fill="#3a1c1c" stroke="#1f1a17" strokeWidth={2} />
        ) : (
          <path d="M 8 16 Q 16 20 22 15" fill="none" stroke="#1f1a17" strokeWidth={2.5} strokeLinecap="round" />
        )}
      </g>

      {/* Right Arm (anchored right shoulder, negative rotation swings outward-up!) */}
      <g transform={`translate(42, -68) rotate(${rightArmRot + followLag * 0.3})`}>
        <rect x={-11} y={0} width={22} height={74} rx={10} fill={pal.top} stroke="#1f1a17" strokeWidth={3} />
        <circle cx={0} cy={78} r={11} fill={pal.skin} stroke="#1f1a17" strokeWidth={2.5} />
        <PinJoint cx={0} cy={38} r={5} />
      </g>
    </g>
  );
};

export const DynamicEnvironmentBackdrop: React.FC<{ environment: string; t: number }> = ({ environment, t }) => {
  const parallax = Math.sin(t * 0.5) * 18;
  const stars = [
    { x: 160, y: 195 },
    { x: 330, y: 145 },
    { x: 520, y: 215 },
    { x: 740, y: 165 },
    { x: 910, y: 205 },
  ];

  const bgColors: Record<string, [string, string]> = {
    cozy_room: ["#2c2230", "#d49c6a"],
    city_street: ["#231f2b", "#e8c47a"],
    forest_night: ["#162426", "#7eb89a"],
    ocean_beach: ["#18293b", "#f0c27b"],
    courtroom: ["#2a1f24", "#e0b668"],
    kitchen_diner: ["#2e2226", "#f2b872"],
    outer_space: ["#0f1224", "#7c8ee6"],
    office_desk: ["#222633", "#c7b28a"],
    desert_road: ["#2e1e24", "#eb9e65"],
    stage_spotlight: ["#221c29", "#fae098"],
  };
  const [darkBg, warmGlow] = bgColors[environment] || bgColors.stage_spotlight;

  return (
    <g>
      <defs>
        <radialGradient id="envGlow" cx="50%" cy="62%" r="60%">
          <stop offset="0%" stopColor={warmGlow} stopOpacity={0.78} />
          <stop offset="50%" stopColor={warmGlow} stopOpacity={0.22} />
          <stop offset="100%" stopColor={darkBg} stopOpacity={0} />
        </radialGradient>
      </defs>

      <rect x={0} y={0} width={1080} height={1920} fill={darkBg} />
      <rect x={0} y={0} width={1080} height={1920} fill="url(#envGlow)" />

      {/* Signature Dotted Concentric Arcs */}
      {[290, 440, 600, 770].map((r, i) => (
        <circle key={i} cx={540} cy={1240} r={r} fill="none" stroke="#f0d9a3" strokeWidth={2} strokeDasharray="6 14" opacity={0.22 - i * 0.04} />
      ))}

      {/* Hanging Storybook Stars (NOT $ coins!) */}
      {stars.map((st, idx) => {
        const sway = Math.sin(t * 1.4 + idx) * 6;
        return (
          <g key={idx}>
            <line x1={st.x} y1={0} x2={st.x + sway} y2={st.y} stroke="#d4b475" strokeWidth={1.4} opacity={0.4} />
            <polygon
              points="0,-16 4,-5 16,-5 6,3 10,15 0,7 -10,15 -6,3 -16,-5 -4,-5"
              transform={`translate(${st.x + sway}, ${st.y})`}
              fill="#f2d282"
              stroke="#261f19"
              strokeWidth={2}
            />
          </g>
        );
      })}

      {/* ENVIRONMENT-SPECIFIC PAPER-CUTOUT WORLD (ZERO FORCED BUILDINGS!) */}
      {environment === "forest_night" ? (
        <g transform={`translate(${parallax}, 0)`}>
          {[90, 260, 440, 740, 930].map((tx, i) => (
            <g key={i} transform={`translate(${tx}, ${1560 - (i % 2) * 60})`}>
              <rect x={-18} y={-120} width={36} height={160} fill="#4a3728" stroke="#1a1512" strokeWidth={3} />
              <polygon points="0,-380 115,-100 -115,-100" fill="#234239" stroke="#162923" strokeWidth={4} />
              <polygon points="0,-460 90,-220 -90,-220" fill="#2d574b" stroke="#162923" strokeWidth={4} />
            </g>
          ))}
        </g>
      ) : environment === "ocean_beach" ? (
        <g>
          <circle cx={540} cy={1260} r={175} fill="#f2c472" opacity={0.65} />
          <path d={`M -40 1470 Q ${260 + parallax} 1425 540 1470 T 1120 1470 L 1120 1720 L -40 1720 Z`} fill="#24526b" stroke="#153242" strokeWidth={4} />
          <path d={`M -40 1560 Q ${300 - parallax} 1525 580 1560 T 1120 1560 L 1120 1760 L -40 1760 Z`} fill="#c9a56b" stroke="#6b532f" strokeWidth={4} />
        </g>
      ) : environment === "cozy_room" ? (
        <g>
          {/* Warm Framed Window & Bookshelf */}
          <rect x={140} y={980} width={260} height={320} rx={12} fill="#1a2138" stroke="#d4a44a" strokeWidth={8} />
          <line x1={270} y1={980} x2={270} y2={1300} stroke="#d4a44a" strokeWidth={6} />
          <line x1={140} y1={1140} x2={400} y2={1140} stroke="#d4a44a" strokeWidth={6} />
          <rect x={710} y={1080} width={230} height={380} rx={8} fill="#4f392c" stroke="#211813" strokeWidth={4} />
          <rect x={0} y={1550} width={1080} height={220} fill="#3d2d26" stroke="#1f1714" strokeWidth={4} />
        </g>
      ) : environment === "courtroom" ? (
        <g>
          {/* Classical Wooden Pillars & Judge's Bench */}
          {[140, 940].map((px, i) => (
            <rect key={i} x={px - 42} y={880} width={84} height={740} fill="#5c3e32" stroke="#1f1512" strokeWidth={4} />
          ))}
          <rect x={280} y={1360} width={520} height={260} rx={12} fill="#4d3126" stroke="#d4a44a" strokeWidth={5} />
          <text x={540} y={1445} textAnchor="middle" fill="#e8cf95" fontSize={30} fontWeight="bold" letterSpacing={4} fontFamily="Georgia, serif">
            ORDER IN COURT
          </text>
        </g>
      ) : environment === "kitchen_diner" ? (
        <g>
          <rect x={80} y={1380} width={920} height={260} rx={14} fill="#593b32" stroke="#d4a44a" strokeWidth={5} />
          <rect x={150} y={960} width={780} height={110} rx={14} fill="#b83b32" stroke="#f5ecd8" strokeWidth={4} />
          <text x={540} y={1030} textAnchor="middle" fill="#faf6ed" fontSize={44} fontWeight="bold" letterSpacing={5} fontFamily="Georgia, serif">
            24H DINER
          </text>
        </g>
      ) : environment === "outer_space" ? (
        <g>
          <circle cx={260} cy={1040} r={110} fill="#7e5a8c" stroke="#24182b" strokeWidth={4} />
          <ellipse cx={260} cy={1040} rx={180} ry={34} fill="none" stroke="#e8cf95" strokeWidth={8} transform="rotate(-18 260 1040)" />
          <circle cx={850} cy={1180} r={65} fill="#5d9491" stroke="#1b2e2d" strokeWidth={4} />
        </g>
      ) : environment === "office_desk" ? (
        <g>
          <rect x={160} y={1420} width={760} height={220} rx={10} fill="#4a3c35" stroke="#1f1916" strokeWidth={4} />
          <rect x={430} y={1280} width={220} height={140} rx={10} fill="#2d3345" stroke="#d4a44a" strokeWidth={4} />
        </g>
      ) : environment === "desert_road" ? (
        <g>
          <path d="M -20 1480 L 240 1220 L 490 1480 L 790 1250 L 1100 1480 Z" fill="#6b4436" stroke="#261712" strokeWidth={4} />
          <polygon points="440,1480 640,1480 860,1740 220,1740" fill="#2c2833" stroke="#18151d" strokeWidth={4} />
          <line x1={540} y1={1490} x2={540} y2={1730} stroke="#e8cf95" strokeWidth={8} strokeDasharray="24 20" />
        </g>
      ) : environment === "city_street" ? (
        <g transform={`translate(${parallax}, 0)`}>
          {[60, 270, 620, 840].map((bx, i) => (
            <rect key={i} x={bx} y={1140 - (i % 2) * 90} width={180} height={520} fill="#343040" stroke="#18151d" strokeWidth={3.5} />
          ))}
          <rect x={-60} y={1580} width={1200} height={130} fill="#25222d" stroke="#18151d" strokeWidth={3} />
        </g>
      ) : (
        /* stage_spotlight: Clean dramatic vintage theater curtain/spotlight */
        <g>
          <polygon points="540,420 180,1720 900,1720" fill="#f5d993" opacity={0.14} />
          <ellipse cx={540} cy={1620} rx={360} ry={58} fill="#362e40" stroke="#d4a44a" strokeWidth={4} />
        </g>
      )}

      {/* Layered Scalloped Vintage Clouds at Bottom Edge */}
      <g transform="translate(0, 1715)">
        {[60, 240, 420, 600, 780, 970].map((cx, i) => (
          <g key={i} transform={`translate(${cx}, ${i % 2 === 0 ? 45 : 70})`}>
            <circle cx={0} cy={0} r={112} fill="#332f3b" stroke="#18151f" strokeWidth={4} />
            <circle cx={0} cy={0} r={94} fill="none" stroke="#d4b475" strokeWidth={2} strokeDasharray="4 8" opacity={0.48} />
          </g>
        ))}
        <rect x={0} y={70} width={1080} height={220} fill="#26232e" />
      </g>
    </g>
  );
};
