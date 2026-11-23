import React from "react";
import { AbsoluteFill, Audio, staticFile, useCurrentFrame, useVideoConfig, spring } from "remotion";
import { Scene3D, SceneItem } from "./Scene3D";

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
  apartment: "radial-gradient(circle at 50% 35%, #2e1f47 0%, #111827 58%, #030712 100%)",
  city_night: "radial-gradient(circle at 50% 30%, #1d3566 0%, #0b1120 60%, #020617 100%)",
};

function formatDisplayVal(raw: string): string {
  const s = String(raw || "").trim();
  if (/^[+-]?\d[\d,]*(?:\.\d+)?$/.test(s)) {
    const sign = s.startsWith("+") || s.startsWith("-") ? s[0] : "";
    const digits = sign ? s.slice(1) : s;
    return `${sign}$${digits}`;
  }
  return s;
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

  const safeScenes = scenes && scenes.length > 0 ? scenes : [{ visual: "puppet_hook", env: "city_night", items: [] }];

  // Sentence-synced scene lookup (falls back cleanly to equal duration split)
  let sceneIdx = 0;
  let localFrame = frame;
  const hasSyncedBounds = safeScenes.every(
    (s) => typeof s.startSec === "number" && typeof s.endSec === "number"
  );

  if (hasSyncedBounds) {
    const found = safeScenes.findIndex((s, i) => {
      const start = s.startSec ?? 0;
      const end = s.endSec ?? 9999;
      return i === safeScenes.length - 1 ? t >= start : t >= start && t < end;
    });
    sceneIdx = found >= 0 ? found : safeScenes.length - 1;
    localFrame = Math.max(0, Math.floor((t - (safeScenes[sceneIdx].startSec ?? 0)) * fps));
  } else {
    const framesPerScene = Math.max(1, durationInFrames / safeScenes.length);
    sceneIdx = Math.min(safeScenes.length - 1, Math.floor(frame / framesPerScene));
    localFrame = Math.floor(frame - sceneIdx * framesPerScene);
  }

  const curScene = safeScenes[sceneIdx];
  const activeCap = captions.find((c) => t >= c.start && t <= c.end + 0.14);
  const capSpring = activeCap
    ? spring({ frame: Math.max(0, Math.floor((t - activeCap.start) * fps)), fps, config: { damping: 14, stiffness: 230 } })
    : 0;

  const bg = ENV_GRADIENTS[curScene.env || "city_night"] || ENV_GRADIENTS.city_night;
  const showPriceCard =
    curScene.visual === "dynamic_bars" && Array.isArray(curScene.items) && curScene.items.length >= 2;
  const isCtaFinale = curScene.visual === "cta_finale";
  const ctaSpring = isCtaFinale
    ? spring({ frame: localFrame, fps, config: { damping: 11, stiffness: 160 } })
    : 0;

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
            top: 145,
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
              boxShadow: "0 14px 36px rgba(220, 38, 38, 0.5)",
              border: "4px solid #faf7f0",
            }}
          >
            {hookHeadline.toUpperCase()}
          </div>
        </div>
      ) : null}

      {/* Glassmorphic Dynamic Price Breakdown Overlay ONLY for Proportional Bars */}
      {showPriceCard ? (
        <div
          style={{
            position: "absolute",
            top: 265,
            left: 110,
            right: 110,
            background: "rgba(15, 23, 42, 0.82)",
            border: "2px solid rgba(248, 250, 252, 0.25)",
            borderRadius: 24,
            padding: "22px 32px",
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
                background: idx === 1 ? "rgba(220, 38, 38, 0.28)" : "transparent",
                border: idx === 1 ? "2px solid #ef4444" : "none",
                color: idx === 1 ? "#fca5a5" : "#f8fafc",
                fontSize: 38,
                fontWeight: 800,
              }}
            >
              <span>{String(row[0] || "").toUpperCase()}</span>
              <span style={{ color: idx === 1 ? "#ef4444" : "#fbbf24" }}>
                {formatDisplayVal(String(row[1] || ""))}
              </span>
            </div>
          ))}
        </div>
      ) : null}

      {/* 3D Subscribe + YES/NO Comment CTA Finale Callout */}
      {isCtaFinale ? (
        <div
          style={{
            position: "absolute",
            top: 230,
            left: 80,
            right: 80,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            gap: 20,
            transform: `scale(${0.88 + ctaSpring * 0.12})`,
          }}
        >
          <div
            style={{
              backgroundColor: "#dc2626",
              color: "#ffffff",
              padding: "18px 46px",
              borderRadius: 999,
              fontSize: 44,
              fontWeight: 900,
              letterSpacing: 1.5,
              border: "4px solid #fef08a",
              boxShadow: "0 16px 40px rgba(220, 38, 38, 0.55)",
            }}
          >
            SUBSCRIBE {brandTag ? `• ${brandTag}` : ""}
          </div>
          <div style={{ display: "flex", gap: 22 }}>
            <div
              style={{
                backgroundColor: "#16a34a",
                color: "#ffffff",
                padding: "12px 34px",
                borderRadius: 14,
                fontSize: 34,
                fontWeight: 900,
                border: "3px solid #dcfce7",
              }}
            >
              COMMENT: YES
            </div>
            <div
              style={{
                backgroundColor: "#1e293b",
                color: "#f8fafc",
                padding: "12px 34px",
                borderRadius: 14,
                fontSize: 34,
                fontWeight: 900,
                border: "3px solid #94a3b8",
              }}
            >
              OR NO
            </div>
          </div>
        </div>
      ) : null}

      {/* Signature Torn-Paper RED Karaoke Captions */}
      {activeCap ? (
        <div
          style={{
            position: "absolute",
            bottom: 420,
            left: 50,
            right: 50,
            display: "flex",
            justifyContent: "center",
            transform: `translateY(${(1 - capSpring) * 16}px) scale(${0.92 + capSpring * 0.08})`,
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
            {(activeCap.words && activeCap.words.length > 0
              ? activeCap.words
              : activeCap.text.split(" ").map((w) => ({ word: w, start: activeCap.start, end: activeCap.end }))
            ).map((w, idx) => {
              const isActive = t >= w.start && t <= w.end + 0.14;
              const isMoney = /[$%]/.test(w.word) || Boolean(w.emphasis);
              return (
                <span
                  key={idx}
                  style={{
                    fontSize: isMoney && isActive ? 70 : 64,
                    fontWeight: 900,
                    color: isActive ? (isMoney ? "#b91c1c" : "#dc2626") : isMoney ? "#92400e" : "#1c1917",
                    letterSpacing: 1,
                    textDecoration: isMoney && isActive ? "underline" : "none",
                  }}
                >
                  {w.word.toUpperCase()}
                </span>
              );
            })}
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
          backgroundColor: "#fbbf24",
        }}
      />
    </AbsoluteFill>
  );
};
