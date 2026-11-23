import React from "react";
import { AbsoluteFill, Audio, staticFile, useCurrentFrame, useVideoConfig, spring, interpolate } from "remotion";
import { CharacterKind, DynamicEnvironmentBackdrop, PoseKind, StoryCharacter, StoryProp } from "./ModernPuppets";

export interface WordTiming {
  word: string;
  start: number;
  end: number;
  emphasis?: boolean;
}

export interface CaptionChunk {
  text: string;
  start: number;
  end: number;
  words?: WordTiming[];
  ends_sentence?: boolean;
}

export interface DirectedScene {
  scene_number?: number;
  narration?: string;
  environment?: string;
  character?: CharacterKind;
  secondary_character?: CharacterKind;
  pose?: PoseKind;
  prop?: string;
  banner_text?: string;
  is_cta?: boolean;
  startSec?: number;
  endSec?: number;
}

export interface ShortProps {
  durationSec: number;
  audioUrl: string;
  hookHeadline: string;
  brandTag: string;
  scenes: DirectedScene[];
  captions: CaptionChunk[];
}

export const MoneyTrapShort3D: React.FC<ShortProps> = ({
  audioUrl,
  hookHeadline,
  brandTag,
  scenes,
  captions,
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const t = frame / fps;

  const safeScenes: DirectedScene[] =
    scenes && scenes.length > 0
      ? scenes
      : [{ environment: "stage_spotlight", character: "eccentric_hero", pose: "point", prop: "none", startSec: 0, endSec: durationInFrames / fps }];

  let sceneIdx = safeScenes.findIndex((s, i) => {
    const start = s.startSec ?? (i * (durationInFrames / fps)) / safeScenes.length;
    const end = s.endSec ?? ((i + 1) * (durationInFrames / fps)) / safeScenes.length;
    return i === safeScenes.length - 1 ? t >= start : t >= start && t < end;
  });
  if (sceneIdx < 0) sceneIdx = safeScenes.length - 1;

  const cur = safeScenes[sceneIdx];
  const sceneStart = cur.startSec ?? 0;
  const sceneEnd = cur.endSec ?? durationInFrames / fps;
  const localT = Math.max(0, t - sceneStart);
  const localFrame = Math.floor(localT * fps);
  const sceneDur = Math.max(0.5, sceneEnd - sceneStart);
  const prog = Math.min(1, localT / sceneDur);

  const fade = interpolate(localFrame, [0, 7], [0.3, 1], { extrapolateRight: "clamp" });
  const pop = spring({ frame: localFrame, fps, config: { damping: 13, stiffness: 165 } });
  const activeCap = captions.find((c) => t >= c.start && t <= c.end + 0.14);

  const env = cur.environment || "stage_spotlight";
  const mainChar = (cur.character || "everyday_person") as CharacterKind;
  const secChar = (cur.secondary_character || "none") as CharacterKind;
  const pose = (cur.pose || "idle") as PoseKind;
  const prop = cur.prop || "none";
  const hasTwo = secChar !== "none";
  const isCta = Boolean(cur.is_cta);

  const walkShift = pose === "walk" ? interpolate(prog, [0, 1], [-120, 120]) : 0;
  const fallDrop = pose === "falling" ? interpolate(prog, [0, 1], [-180, 180]) : 0;

  return (
    <AbsoluteFill style={{ backgroundColor: "#1a1722", overflow: "hidden" }}>
      {audioUrl ? <Audio src={audioUrl.startsWith("http") ? audioUrl : staticFile(audioUrl)} /> : null}

      <svg viewBox="0 0 1080 1920" width={1080} height={1920} style={{ opacity: fade }}>
        <DynamicEnvironmentBackdrop environment={env} t={t} />

        {/* Optional Comedic Sign / Banner */}
        {cur.banner_text && !isCta ? (
          <g transform={`translate(540, 920) scale(${0.9 + pop * 0.1})`}>
            <rect x={-260} y={-44} width={520} height={88} rx={16} fill="#26212c" stroke="#e8cf95" strokeWidth={4} />
            <text x={0} y={14} textAnchor="middle" fill="#f3d284" fontSize={40} fontWeight="bold" letterSpacing={3} fontFamily="Georgia, serif">
              {cur.banner_text.toUpperCase()}
            </text>
          </g>
        ) : null}

        {/* Exact Sentence-Matched Prop */}
        {prop !== "none" ? (
          <StoryProp
            prop={prop}
            t={t}
            x={hasTwo ? 540 : 760}
            y={1210}
            scale={1.55 * (0.85 + pop * 0.15)}
          />
        ) : null}

        {/* Main & Optional Secondary Paper-Cutout Characters */}
        <StoryCharacter
          kind={mainChar}
          x={(hasTwo ? 310 : prop !== "none" ? 390 : 540) + walkShift}
          y={1460 + fallDrop}
          scale={(sceneIdx === 0 ? 2.15 : 1.65) * (0.94 + pop * 0.06)}
          facing="right"
          pose={pose}
          t={t}
        />

        {hasTwo ? (
          <StoryCharacter
            kind={secChar}
            x={770}
            y={1465}
            scale={1.55 * (0.94 + pop * 0.06)}
            facing="left"
            pose={pose === "shock" ? "laugh" : "idle"}
            t={t}
            phase={1.3}
          />
        ) : null}

        {/* Final Scene Subscribe + YES/NO Comment Plaque */}
        {isCta ? (
          <g transform={`translate(540, 950) scale(${0.9 + pop * 0.1})`}>
            <rect x={-310} y={-68} width={620} height={106} rx={53} fill="#b83b32" stroke="#e8cf95" strokeWidth={5} />
            <text x={0} y={2} textAnchor="middle" fill="#faf6ed" fontSize={38} fontWeight="bold" letterSpacing={2.5} fontFamily="Georgia, serif">
              SUBSCRIBE • {brandTag || "@PanchamDocs"}
            </text>
            <rect x={-250} y={66} width={235} height={74} rx={16} fill="#2f6f5e" stroke="#e8cf95" strokeWidth={3.5} />
            <text x={-132} y={114} textAnchor="middle" fill="#faf6ed" fontSize={32} fontWeight="bold">COMMENT YES</text>
            <rect x={15} y={66} width={235} height={74} rx={16} fill="#312d3c" stroke="#e8cf95" strokeWidth={3.5} />
            <text x={132} y={114} textAnchor="middle" fill="#faf6ed" fontSize={32} fontWeight="bold">OR NO</text>
          </g>
        ) : null}

        <rect x={0} y={0} width={1080} height={1920} fill="none" stroke="#120f17" strokeWidth={38} opacity={0.45} />
      </svg>

      {/* Editorial Serif Captions (No White Box) */}
      {activeCap ? (
        <div style={{ position: "absolute", top: 520, left: 60, right: 60, display: "flex", flexDirection: "column", alignItems: "center", gap: 14 }}>
          <div
            style={{
              display: "flex",
              flexWrap: "wrap",
              justifyContent: "center",
              gap: 18,
              maxWidth: 940,
              fontFamily: "Georgia, 'DejaVu Serif', serif",
              textShadow: "0 4px 18px rgba(0, 0, 0, 0.92), 0 2px 4px rgba(0, 0, 0, 0.95)",
            }}
          >
            {(activeCap.words && activeCap.words.length > 0
              ? activeCap.words
              : activeCap.text.split(" ").map((w) => ({ word: w, start: activeCap.start, end: activeCap.end }))
            ).map((w, idx) => {
              const isActive = t >= w.start && t <= w.end + 0.14;
              return (
                <span
                  key={idx}
                  style={{
                    fontSize: isActive ? 66 : 60,
                    fontWeight: 700,
                    letterSpacing: 1.8,
                    color: isActive ? "#6ee7d8" : "#f7f2e7",
                  }}
                >
                  {w.word.toUpperCase()}
                </span>
              );
            })}
          </div>
          <div style={{ fontFamily: "Georgia, 'DejaVu Serif', serif", fontSize: 24, color: "rgba(232, 207, 149, 0.48)", letterSpacing: 1.5 }}>
            {brandTag || "@PanchamDocs"}
          </div>
        </div>
      ) : null}

      {t <= 2.3 && hookHeadline ? (
        <div style={{ position: "absolute", top: 110, left: 70, right: 70, display: "flex", justifyContent: "center" }}>
          <div
            style={{
              backgroundColor: "rgba(35, 31, 43, 0.88)",
              color: "#f3d284",
              padding: "14px 28px",
              borderRadius: 12,
              fontSize: 34,
              fontWeight: 700,
              fontFamily: "Georgia, 'DejaVu Serif', serif",
              textAlign: "center",
              letterSpacing: 1.5,
              border: "2.5px solid #d4a44a",
              boxShadow: "0 10px 28px rgba(0, 0, 0, 0.55)",
            }}
          >
            {hookHeadline.toUpperCase()}
          </div>
        </div>
      ) : null}

      <div style={{ position: "absolute", top: 0, left: 0, height: 8, width: `${(frame / durationInFrames) * 100}%`, backgroundColor: "#d4a44a" }} />
    </AbsoluteFill>
  );
};
