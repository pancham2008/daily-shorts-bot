import React from "react";
import { interpolate } from "remotion";

export type PuppetRole = "consumer" | "clever_shopper" | "fee_collector" | "executive" | "barista";
export type PuppetPose =
  | "idle"
  | "walk"
  | "point"
  | "shock"
  | "suspicious"
  | "hold_coffee"
  | "hold_phone"
  | "hold_card"
  | "falling"
  | "kneel";

export interface PuppetProps {
  x: number;
  y: number;
  scale?: number;
  facing?: "right" | "left";
  role?: PuppetRole;
  pose?: PuppetPose;
  t: number;
  phase?: number;
}

const ROLE_PALETTE: Record<
  PuppetRole,
  { suit: string; shirt: string; accent: string; pants: string; hair: string; skin: string }
> = {
  executive: { suit: "#363145", shirt: "#f3ead8", accent: "#d4a44a", pants: "#262232", hair: "#1c1822", skin: "#d8a47f" },
  fee_collector: { suit: "#4a2a2e", shirt: "#f3ead8", accent: "#e05a47", pants: "#2b1d22", hair: "#1a1416", skin: "#cfa07e" },
  consumer: { suit: "#4a6369", shirt: "#f5efe0", accent: "#c98b4b", pants: "#323a45", hair: "#2a201b", skin: "#e0b08d" },
  clever_shopper: { suit: "#2f6458", shirt: "#f6f0e2", accent: "#6ee7d8", pants: "#263638", hair: "#1f1916", skin: "#d9a782" },
  barista: { suit: "#5c4338", shirt: "#f4ebd9", accent: "#e0b254", pants: "#2f2a29", hair: "#231a15", skin: "#cfa07e" },
};

const PinJoint: React.FC<{ cx: number; cy: number; r?: number }> = ({ cx, cy, r = 6 }) => (
  <g>
    <circle cx={cx} cy={cy} r={r} fill="#d6b478" stroke="#2c241d" strokeWidth={2.5} />
    <circle cx={cx} cy={cy} r={r * 0.36} fill="#3a2f24" />
  </g>
);

export const ModernHumanPuppet: React.FC<PuppetProps> = ({
  x,
  y,
  scale = 1,
  facing = "right",
  role = "consumer",
  pose = "idle",
  t,
  phase = 0,
}) => {
  const pal = ROLE_PALETTE[role] || ROLE_PALETTE.consumer;
  const dir = facing === "left" ? -1 : 1;

  // Marionette 2.0: Secondary motion (delayed follow-through) + natural eye blink every ~3.4s
  const breathe = Math.sin(t * 2.4 + phase) * 3;
  const followLag = Math.sin((t - 0.14) * 3.0 + phase) * 5;
  const blinkCycle = (t + phase * 0.7) % 3.4;
  const isBlinking = blinkCycle > 3.24 && pose !== "shock";

  let leftArmRot = -18 + Math.sin(t * 2.1 + phase) * 6;
  let rightArmRot = 22 + Math.cos(t * 2.1 + phase) * 6;
  let leftLegRot = 0;
  let rightLegRot = 0;
  let bodyRot = Math.sin(t * 1.3 + phase) * 1.8;
  let headRot = Math.sin((t - 0.1) * 1.9 + phase) * 3.5;
  let bobY = breathe;

  if (pose === "walk") {
    const stride = Math.sin(t * 6.5 + phase);
    leftLegRot = stride * 24;
    rightLegRot = -stride * 24;
    leftArmRot = -stride * 22 + followLag * 0.4;
    rightArmRot = stride * 22 - followLag * 0.4;
    bobY = Math.abs(Math.cos(t * 6.5 + phase)) * -8;
  } else if (pose === "point") {
    rightArmRot = -74 + Math.sin(t * 4) * 5;
    leftArmRot = 18 + followLag * 0.5;
  } else if (pose === "shock") {
    leftArmRot = -138 + Math.sin(t * 7) * 8;
    rightArmRot = 138 - Math.sin(t * 7) * 8;
    headRot = -6 + Math.sin(t * 9) * 3;
    bobY = Math.sin(t * 8) * 4;
  } else if (pose === "suspicious") {
    rightArmRot = -42 + Math.sin(t * 2.2) * 3;
    leftArmRot = 28;
    headRot = 7;
  } else if (pose === "hold_coffee" || pose === "hold_phone" || pose === "hold_card") {
    rightArmRot = -56 + Math.sin(t * 2.2) * 4;
    leftArmRot = 22 + followLag * 0.4;
  } else if (pose === "falling") {
    leftArmRot = -152 + Math.sin(t * 6 + phase) * 14;
    rightArmRot = 152 - Math.sin(t * 6 + phase) * 14;
    leftLegRot = 18;
    rightLegRot = -18;
    bodyRot = Math.sin(t * 2.5 + phase) * 10;
  } else if (pose === "kneel") {
    leftLegRot = -55;
    rightLegRot = 42;
    leftArmRot = -40;
    rightArmRot = -60;
    bobY = 38;
  }

  return (
    <g transform={`translate(${x}, ${y + bobY}) scale(${dir * scale}, ${scale}) rotate(${bodyRot})`}>
      <ellipse cx={0} cy={-40} rx={90} ry={178} fill="#f4d084" opacity={0.11} />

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

      {/* Back Arm */}
      <g transform={`translate(-40, -68) rotate(${leftArmRot})`}>
        <rect x={-11} y={0} width={22} height={74} rx={10} fill={pal.suit} stroke="#1f1a17" strokeWidth={3} />
        <circle cx={0} cy={78} r={11} fill={pal.skin} stroke="#1f1a17" strokeWidth={2.5} />
        <PinJoint cx={0} cy={38} r={5} />
      </g>

      {/* Torso + Secondary-Motion Tie */}
      <path d="M -44 -76 L 44 -76 L 36 46 L -36 46 Z" fill={pal.suit} stroke="#1f1a17" strokeWidth={3.5} strokeLinejoin="round" />
      <polygon points="-16,-76 16,-76 0,-28" fill={pal.shirt} stroke="#1f1a17" strokeWidth={2.5} />
      <g transform={`translate(0, -68) rotate(${followLag * 0.8})`}>
        <polygon points="-5,0 5,0 8,46 0,56 -8,46" fill={pal.accent} stroke="#1f1a17" strokeWidth={2} />
      </g>
      <line x1={-34} y1={34} x2={34} y2={34} stroke="#d4a44a" strokeWidth={2.5} strokeDasharray="4 6" />
      <PinJoint cx={-38} cy={-64} r={6} />
      <PinJoint cx={38} cy={-64} r={6} />
      <PinJoint cx={-18} cy={42} r={5.5} />
      <PinJoint cx={18} cy={42} r={5.5} />

      {/* Head with Blink + Expressive Eyebrows */}
      <rect x={-11} y={-96} width={22} height={24} rx={6} fill={pal.skin} stroke="#1f1a17" strokeWidth={2.5} />
      <g transform={`translate(0, -128) rotate(${headRot})`}>
        <ellipse cx={0} cy={0} rx={32} ry={37} fill={pal.skin} stroke="#1f1a17" strokeWidth={3.5} />
        <path
          d="M -33 -8 C -34 -42, 26 -46, 32 -14 C 14 -24, -10 -24, -18 -2 C -20 10, -28 12, -33 -8 Z"
          fill={pal.hair}
          stroke="#1f1a17"
          strokeWidth={2.5}
        />
        {/* Animated Eye (blinks naturally!) */}
        {isBlinking ? (
          <line x1={7} y1={-4} x2={18} y2={-4} stroke="#1f1a17" strokeWidth={3} strokeLinecap="round" />
        ) : (
          <>
            <ellipse cx={12} cy={-4} rx={5.8} ry={pose === "shock" ? 5.2 : 3.8} fill="#faf6ed" stroke="#1f1a17" strokeWidth={2} />
            <circle cx={13.8} cy={-4} r={2.3} fill="#1f1a17" />
          </>
        )}
        {/* Expressive Eyebrow */}
        {pose === "shock" ? (
          <path d="M 4 -16 Q 13 -23 22 -15" fill="none" stroke="#1f1a17" strokeWidth={2.8} strokeLinecap="round" />
        ) : pose === "suspicious" || role === "fee_collector" ? (
          <path d="M 5 -11 L 21 -16" fill="none" stroke="#1f1a17" strokeWidth={2.8} strokeLinecap="round" />
        ) : (
          <path d="M 5 -13 Q 13 -17 20 -12" fill="none" stroke="#1f1a17" strokeWidth={2.5} strokeLinecap="round" />
        )}
        {/* Mouth */}
        {pose === "shock" || pose === "falling" ? (
          <ellipse cx={15} cy={17} rx={6} ry={7.5} fill="#3a1c1c" stroke="#1f1a17" strokeWidth={2} />
        ) : pose === "suspicious" ? (
          <line x1={8} y1={17} x2={21} y2={15} stroke="#1f1a17" strokeWidth={2.6} strokeLinecap="round" />
        ) : (
          <path d="M 8 16 Q 16 20 22 15" fill="none" stroke="#1f1a17" strokeWidth={2.5} strokeLinecap="round" />
        )}
      </g>

      {/* Front Arm + Modern Prop */}
      <g transform={`translate(40, -68) rotate(${rightArmRot})`}>
        <rect x={-11} y={0} width={22} height={74} rx={10} fill={pal.suit} stroke="#1f1a17" strokeWidth={3} />
        <circle cx={0} cy={78} r={11} fill={pal.skin} stroke="#1f1a17" strokeWidth={2.5} />
        <PinJoint cx={0} cy={38} r={5} />

        {pose === "hold_coffee" ? (
          <g transform="translate(8, 72) rotate(55)">
            <polygon points="-16,-24 16,-24 12,24 -12,24" fill="#f3ead8" stroke="#1f1a17" strokeWidth={3} />
            <rect x={-18} y={-30} width={36} height={8} rx={3} fill="#d4a44a" stroke="#1f1a17" strokeWidth={2.5} />
            <rect x={-14} y={-6} width={28} height={14} fill="#8b5a2b" stroke="#1f1a17" strokeWidth={2} />
            <text x={0} y={5} textAnchor="middle" fill="#faf6ed" fontSize={12} fontWeight="bold">$</text>
          </g>
        ) : null}

        {pose === "hold_phone" ? (
          <g transform="translate(10, 74) rotate(55)">
            <rect x={-15} y={-28} width={30} height={52} rx={6} fill="#1e293b" stroke="#d4a44a" strokeWidth={3} />
            <rect x={-11} y={-22} width={22} height={38} rx={2} fill="#6ee7d8" opacity={0.85} />
          </g>
        ) : null}

        {pose === "hold_card" ? (
          <g transform="translate(12, 76) rotate(50)">
            <rect x={-24} y={-15} width={48} height={30} rx={5} fill="#d4a44a" stroke="#1f1a17" strokeWidth={2.5} />
            <rect x={-18} y={-4} width={12} height={9} rx={2} fill="#f8f4e8" stroke="#1f1a17" strokeWidth={1.5} />
          </g>
        ) : null}
      </g>
    </g>
  );
};

export const FallingGoldCoins: React.FC<{ t: number }> = ({ t }) => (
  <g>
    {[0, 1, 2, 3, 4, 5].map((i) => {
      const cycle = (t * 0.55 + i * 0.19) % 1;
      const cx = 170 + i * 148 + Math.sin(t * 3 + i) * 20;
      const cy = 220 + cycle * 1380;
      const rot = t * 180 + i * 50;
      return (
        <g key={i} transform={`translate(${cx}, ${cy}) rotate(${rot})`} opacity={0.85}>
          <circle cx={0} cy={0} r={22} fill="#e5b853" stroke="#2c241d" strokeWidth={3} />
          <text x={0} y={8} textAnchor="middle" fill="#2c241d" fontSize={24} fontWeight="bold" fontFamily="Georgia, serif">
            $
          </text>
        </g>
      );
    })}
  </g>
);

export const GoldenBankGate: React.FC<{ openProgress: number; label?: string }> = ({
  openProgress,
  label = "CORPORATE VAULT",
}) => {
  const leafWidth = interpolate(openProgress, [0, 1], [190, 26], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <g transform="translate(540, 1290)">
      <rect x={-195} y={-230} width={390} height={350} fill="#fae098" opacity={0.25 + openProgress * 0.65} />
      <path d="M -225 120 L -225 -225 Q -225 -290 -150 -290 L 150 -290 Q 225 -290 225 -225 L 225 120" fill="none" stroke="#d8a848" strokeWidth={22} />
      <path d="M -225 120 L -225 -225 Q -225 -290 -150 -290 L 150 -290 Q 225 -290 225 -225 L 225 120" fill="none" stroke="#2c241d" strokeWidth={4} />
      <circle cx={0} cy={-290} r={44} fill="#d8a848" stroke="#2c241d" strokeWidth={4} />
      <circle cx={0} cy={-290} r={32} fill="#b84a39" stroke="#f5e6c4" strokeWidth={2.5} strokeDasharray="5 4" />
      <text x={0} y={-276} textAnchor="middle" fill="#faf6ed" fontSize={40} fontWeight="bold" fontFamily="Georgia, serif">$</text>
      <g transform="translate(-195, -230)">
        <rect x={0} y={0} width={leafWidth} height={350} fill="#d2a44c" stroke="#2c241d" strokeWidth={4} />
        {leafWidth > 70 ? (
          <>
            <rect x={18} y={24} width={leafWidth - 36} height={135} fill="none" stroke="#6b5020" strokeWidth={3} strokeDasharray="6 6" />
            <rect x={18} y={185} width={leafWidth - 36} height={135} fill="none" stroke="#6b5020" strokeWidth={3} strokeDasharray="6 6" />
          </>
        ) : null}
      </g>
      <g transform={`translate(${195 - leafWidth}, -230)`}>
        <rect x={0} y={0} width={leafWidth} height={350} fill="#d2a44c" stroke="#2c241d" strokeWidth={4} />
        {leafWidth > 70 ? (
          <>
            <rect x={18} y={24} width={leafWidth - 36} height={135} fill="none" stroke="#6b5020" strokeWidth={3} strokeDasharray="6 6" />
            <rect x={18} y={185} width={leafWidth - 36} height={135} fill="none" stroke="#6b5020" strokeWidth={3} strokeDasharray="6 6" />
          </>
        ) : null}
      </g>
      <rect x={-165} y={-270} width={330} height={34} rx={8} fill="#26212c" stroke="#d8a848" strokeWidth={2.5} />
      <text x={0} y={-247} textAnchor="middle" fill="#f3e7ce" fontSize={18} fontWeight="bold" letterSpacing={2.5}>{label}</text>
    </g>
  );
};

export const ModernCityBackdrop: React.FC<{
  t: number;
  setting?: string;
  glowIntensity?: number;
}> = ({ t, setting = "bank_street", glowIntensity = 0.85 }) => {
  const stars = [
    { x: 165, y: 210, len: 210 },
    { x: 310, y: 155, len: 155 },
    { x: 465, y: 245, len: 245 },
    { x: 635, y: 175, len: 175 },
    { x: 790, y: 230, len: 230 },
    { x: 925, y: 145, len: 145 },
  ];

  // Multi-layer parallax drift
  const farParallax = Math.sin(t * 0.45) * 14;
  const nearParallax = Math.sin(t * 0.45) * 28;
  const buildings =
    setting === "cafe"
      ? [
          { x: 40, w: 190, h: 420 },
          { x: 245, w: 230, h: 350 },
          { x: 520, w: 260, h: 380 },
          { x: 800, w: 230, h: 460 },
        ]
      : [
          { x: 25, w: 165, h: 520 },
          { x: 205, w: 150, h: 640 },
          { x: 375, w: 170, h: 490 },
          { x: 565, w: 160, h: 590 },
          { x: 745, w: 145, h: 670 },
          { x: 905, w: 155, h: 510 },
        ];

  const carX = ((t * 130) % 1380) - 180;

  return (
    <g>
      <defs>
        <radialGradient id="warmSunburst" cx="50%" cy="62%" r="60%">
          <stop offset="0%" stopColor="#fbe3a4" stopOpacity={glowIntensity} />
          <stop offset="42%" stopColor="#a6814c" stopOpacity={glowIntensity * 0.45} />
          <stop offset="100%" stopColor="#1d1a24" stopOpacity={0} />
        </radialGradient>
      </defs>

      <rect x={0} y={0} width={1080} height={1920} fill="#231f2b" />
      <rect x={0} y={0} width={1080} height={1920} fill="url(#warmSunburst)" />

      {[280, 420, 560, 710, 860, 1020].map((r, i) => (
        <circle key={i} cx={540} cy={1240} r={r} fill="none" stroke="#e8cf95" strokeWidth={2} strokeDasharray="6 14" opacity={0.28 - i * 0.03} />
      ))}

      {Array.from({ length: 12 }, (_, i) => {
        const ang = (-165 + i * 15) * (Math.PI / 180);
        return (
          <line key={i} x1={540} y1={1240} x2={540 + Math.cos(ang) * 1150} y2={1240 + Math.sin(ang) * 1150} stroke="#f4d892" strokeWidth={1.8} strokeDasharray="4 10" opacity={0.22} />
        );
      })}

      {stars.map((st, idx) => {
        const sway = Math.sin(t * 1.4 + idx) * 7;
        return (
          <g key={idx}>
            <line x1={st.x} y1={0} x2={st.x + sway} y2={st.len} stroke="#d4b475" strokeWidth={1.5} opacity={0.45} />
            <circle cx={st.x + sway} cy={st.len} r={16} fill="#e5b853" stroke="#2c241d" strokeWidth={2.5} />
            <text x={st.x + sway} y={st.len + 6} textAnchor="middle" fill="#2c241d" fontSize={18} fontWeight="bold" fontFamily="Georgia, serif">$</text>
          </g>
        );
      })}

      <g transform="translate(880, 130)">
        <path d="M 0 -34 A 34 34 0 1 0 32 16 A 26 26 0 1 1 0 -34 Z" fill="#f2d282" opacity={0.9} />
      </g>

      {/* Parallax Skyline */}
      <g opacity={0.86} transform={`translate(${farParallax}, 0)`}>
        {buildings.map((b, i) => {
          const topY = 1610 - b.h;
          const rows = Math.floor((b.h - 80) / 56);
          return (
            <g key={i}>
              <rect x={b.x} y={topY} width={b.w} height={b.h} fill={i % 2 === 0 ? "#312d3c" : "#3a3546"} stroke="#18151d" strokeWidth={3.5} />
              <line x1={b.x + 8} y1={topY + 12} x2={b.x + b.w - 8} y2={topY + 12} stroke="#d4a44a" strokeWidth={2} strokeDasharray="4 6" opacity={0.65} />
              {Array.from({ length: Math.min(rows, 7) }, (_, r) =>
                [0, 1, 2].map((c) => {
                  const lit = (i + r + c) % 3 !== 0;
                  return (
                    <rect key={`${r}-${c}`} x={b.x + 22 + c * ((b.w - 44) / 3)} y={topY + 34 + r * 52} width={24} height={30} rx={3} fill={lit ? "#f0cf85" : "#221e2a"} opacity={lit ? 0.55 : 0.7} />
                  );
                })
              )}
            </g>
          );
        })}
      </g>

      <rect x={0} y={1560} width={1080} height={110} fill="#25222d" stroke="#18151d" strokeWidth={3} />
      <line x1={0} y1={1615} x2={1080} y2={1615} stroke="#d4a44a" strokeWidth={4} strokeDasharray="34 26" opacity={0.65} />

      <g transform={`translate(${carX}, 1542)`}>
        <path d="M 10 38 L 28 12 L 96 12 L 118 38 L 136 42 L 136 62 L 0 62 L 0 42 Z" fill="#4f6369" stroke="#1a171e" strokeWidth={3} />
        <rect x={36} y={19} width={28} height={17} rx={3} fill="#f4d892" opacity={0.75} />
        <rect x={70} y={19} width={26} height={17} rx={3} fill="#f4d892" opacity={0.75} />
        <circle cx={30} cy={62} r={14} fill="#1f1b24" stroke="#d4a44a" strokeWidth={3} />
        <circle cx={106} cy={62} r={14} fill="#1f1b24" stroke="#d4a44a" strokeWidth={3} />
      </g>

      {/* Near Parallax Scalloped Clouds */}
      <g transform={`translate(${nearParallax}, 1690)`}>
        {[60, 230, 410, 590, 770, 960].map((cx, i) => (
          <g key={i} transform={`translate(${cx}, ${i % 2 === 0 ? 45 : 70})`}>
            <circle cx={0} cy={0} r={115} fill="#36323e" stroke="#1b1821" strokeWidth={4} />
            <circle cx={0} cy={0} r={96} fill="none" stroke="#d4b475" strokeWidth={2.2} strokeDasharray="4 8" opacity={0.55} />
            <path d="M -40 5 Q -20 -26 0 5 Q 20 -26 40 5" fill="none" stroke="#625b6e" strokeWidth={4} strokeLinecap="round" />
          </g>
        ))}
        <rect x={-120} y={70} width={1320} height={220} fill="#2b2833" />
      </g>
    </g>
  );
};
