import React from "react";
import { AbsoluteFill, Audio, staticFile, useCurrentFrame, useVideoConfig, spring } from "remotion";
import { Scene3D, SceneItem } from "./Scene3D";

export interface WordTiming {
  word: string;
  start: number;
  end: number;
}

export interface CaptionChunk {
  text: string;
  start: number;
  end: number;
  words?: WordTiming[];
}

export interface ShortProps {
  durationSec: number;
  audioUrl: string;
  hookHeadline: string;
  brandTag: string;
  scenes: SceneItem[];
  captions: CaptionChunk[];
}

const ENV_GRADIENTS: Record<string, string> = {
  store: "radial-gradient(circle at 50% 35%, #1e293b 0%, #0f172a 55%, #020617 100%)",
  apartment: "radial-gradient(circle at 50% 35%, #272038 0%, #111827 58%, #030712 100%)",
  city_night: "radial-gradient(circle at 50% 30%, #172554 0%, #0b1120 60%, #020617 100%)",
};

export const MoneyTrapShort3D: React.FC<ShortProps> = ({
  audioUrl,
  hookHeadline,
  scenes,
  captions,
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const t = frame / fps;

  const safeScenes = scenes && scenes.length > 0 ? scenes : [{ visual: "puppet_hook", env: "city_night", items: [] }];
  const framesPerScene = Math.max(1, durationInFrames / safeScenes.length);
  const sceneIdx = Math.min(safeScenes.length - 1, Math.floor(frame / framesPerScene));
  const localFrame = Math.floor(frame - sceneIdx * framesPerScene);
  const curScene = safeScenes[sceneIdx];

  const activeCap = captions.find((c) => t >= c.start && t <= c.end + 0.16);
  const capSpring = activeCap
    ? spring({ frame: Math.max(0, Math.floor((t - activeCap.start) * fps)), fps, config: { damping: 14, stiffness: 220 } })
    : 0;

  const bg = ENV_GRADIENTS[curScene.env || "city_night"] || ENV_GRADIENTS.city_night;
  const hasItems = Array.isArray(curScene.items) && curScene.items.length >= 2;

  return (
    <AbsoluteFill style={{ background: bg, fontFamily: "DejaVu Sans, Arial, sans-serif", overflow: "hidden" }}>
      {audioUrl ? <Audio src={audioUrl.startsWith("http") ? audioUrl : staticFile(audioUrl)} /> : null}

      {/* Full-Screen Live Three.js 3D Stage */}
      <Scene3D scene={curScene} localFrame={localFrame} />

      {/* Opening 2.5s High-Impact Hook Pill */}
      {t <= 2.5 && hookHeadline ? (
        <div
          style={{
            position: "absolute",
            top: 150,
            left: 70,
            right: 70,
            display: "flex",
            justifyContent: "center",
          }}
        >
          <div
            style={{
              backgroundColor: "#dc2626",
              color: "#ffffff",
              padding: "18px 34px",
              borderRadius: 18,
              fontSize: 44,
              fontWeight: 900,
              textAlign: "center",
              letterSpacing: 1,
              boxShadow: "0 14px 36px rgba(220, 38, 38, 0.45)",
              border: "4px solid #faf7f0",
            }}
          >
            {hookHeadline.toUpperCase()}
          </div>
        </div>
      ) : null}

      {/* Glassmorphic Dynamic Price Breakdown Overlay for Receipt / Bars Scenes */}
      {hasItems ? (
        <div
          style={{
            position: "absolute",
            top: 290,
            left: 110,
            right: 110,
            background: "rgba(15, 23, 42, 0.78)",
            border: "2px solid rgba(248, 250, 252, 0.22)",
            borderRadius: 24,
            padding: "24px 34px",
            boxShadow: "0 20px 50px rgba(0,0,0,0.45)",
          }}
        >
          {curScene.items!.slice(0, 3).map((row, idx) => (
            <div
              key={idx}
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                padding: "12px 16px",
                marginBottom: idx < 2 ? 10 : 0,
                borderRadius: 12,
                background: idx === 1 ? "rgba(220, 38, 38, 0.25)" : "transparent",
                border: idx === 1 ? "2px solid #ef4444" : "none",
                color: idx === 1 ? "#fca5a5" : "#f8fafc",
                fontSize: 38,
                fontWeight: 800,
              }}
            >
              <span>{String(row[0] || "").toUpperCase()}</span>
              <span style={{ color: idx === 1 ? "#ef4444" : "#f59e0b" }}>{String(row[1] || "")}</span>
            </div>
          ))}
        </div>
      ) : null}

      {/* Signature Torn-Paper RED Karaoke Captions */}
      {activeCap ? (
        <div
          style={{
            position: "absolute",
            bottom: 430,
            left: 50,
            right: 50,
            display: "flex",
            justifyContent: "center",
            transform: `translateY(${(1 - capSpring) * 18}px) scale(${0.92 + capSpring * 0.08})`,
          }}
        >
          <div
            style={{
              backgroundColor: "#faf7f0",
              padding: "22px 42px",
              borderRadius: 12,
              boxShadow: "0 14px 32px rgba(0,0,0,0.55)",
              display: "flex",
              flexWrap: "wrap",
              justifyContent: "center",
              gap: 18,
              maxWidth: 960,
            }}
          >
            {(activeCap.words || activeCap.text.split(" ").map((w) => ({ word: w, start: activeCap.start, end: activeCap.end }))).map(
              (w, idx) => {
                const isActive = t >= w.start && t <= w.end + 0.14;
                return (
                  <span
                    key={idx}
                    style={{
                      fontSize: 64,
                      fontWeight: 900,
                      color: isActive ? "#dc2626" : "#1c1917",
                      letterSpacing: 1,
                    }}
                  >
                    {w.word.toUpperCase()}
                  </span>
                );
              }
            )}
          </div>
        </div>
      ) : null}

      {/* Sleek Top Progress Bar */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          height: 10,
          width: `${(frame / durationInFrames) * 100}%`,
          backgroundColor: "#f59e0b",
        }}
      />
    </AbsoluteFill>
  );
};
