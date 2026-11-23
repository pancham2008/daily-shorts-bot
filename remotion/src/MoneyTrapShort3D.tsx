import React from "react";
import {
  AbsoluteFill,
  Audio,
  OffthreadVideo,
  Sequence,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
  spring,
  interpolate,
} from "remotion";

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

export interface RealSceneItem {
  scene_number?: number;
  narration?: string;
  video_query?: string;
  videoSrc?: string;
  overlay_type?: string;
  camera?: string;
  items?: string[][];
  startSec?: number;
  endSec?: number;
}

export interface ShortProps {
  durationSec: number;
  audioUrl: string;
  hookHeadline: string;
  brandTag: string;
  scenes: RealSceneItem[];
  captions: CaptionChunk[];
}

const SceneFootageLayer: React.FC<{ scene: RealSceneItem; durationFrames: number }> = ({
  scene,
  durationFrames,
}) => {
  const localFrame = useCurrentFrame();
  const cam = scene.camera || "zoom_in";

  const scale =
    cam === "zoom_out"
      ? interpolate(localFrame, [0, Math.max(1, durationFrames)], [1.1, 1.01], { extrapolateRight: "clamp" })
      : interpolate(localFrame, [0, Math.max(1, durationFrames)], [1.01, 1.1], { extrapolateRight: "clamp" });

  const tx =
    cam === "pan_right"
      ? interpolate(localFrame, [0, Math.max(1, durationFrames)], [-18, 18], { extrapolateRight: "clamp" })
      : cam === "pan_left"
        ? interpolate(localFrame, [0, Math.max(1, durationFrames)], [18, -18], { extrapolateRight: "clamp" })
        : 0;

  return (
    <AbsoluteFill style={{ backgroundColor: "#090d16", overflow: "hidden" }}>
      {scene.videoSrc ? (
        <OffthreadVideo
          src={staticFile(scene.videoSrc)}
          muted
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            transform: `scale(${scale}) translateX(${tx}px)`,
            filter: "contrast(1.08) saturate(1.12) brightness(0.86)",
          }}
        />
      ) : (
        <AbsoluteFill
          style={{
            background: "radial-gradient(circle at 50% 35%, #1e293b 0%, #0f172a 60%, #020617 100%)",
          }}
        />
      )}

      {/* Cinematic top & bottom gradient scrim so captions & price cards always pop cleanly */}
      <AbsoluteFill
        style={{
          background:
            "linear-gradient(180deg, rgba(2,6,23,0.62) 0%, rgba(2,6,23,0.10) 32%, rgba(2,6,23,0.18) 62%, rgba(2,6,23,0.82) 100%)",
        }}
      />
    </AbsoluteFill>
  );
};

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

  const safeScenes = scenes && scenes.length > 0 ? scenes : [{ overlay_type: "none", items: [], startSec: 0, endSec: durationInFrames / fps }];

  // Determine active scene for overlays
  let sceneIdx = safeScenes.findIndex((s, i) => {
    const start = s.startSec ?? (i * (durationInFrames / fps)) / safeScenes.length;
    const end = s.endSec ?? ((i + 1) * (durationInFrames / fps)) / safeScenes.length;
    return i === safeScenes.length - 1 ? t >= start : t >= start && t < end;
  });
  if (sceneIdx < 0) sceneIdx = safeScenes.length - 1;
  const curScene = safeScenes[sceneIdx];
  const sceneStartFrame = Math.floor((curScene.startSec ?? 0) * fps);
  const localFrame = Math.max(0, frame - sceneStartFrame);

  const activeCap = captions.find((c) => t >= c.start && t <= c.end + 0.14);
  const capSpring = activeCap
    ? spring({ frame: Math.max(0, Math.floor((t - activeCap.start) * fps)), fps, config: { damping: 14, stiffness: 230 } })
    : 0;

  const showPriceCard =
    (curScene.overlay_type === "price_tag" || curScene.overlay_type === "receipt_card") &&
    Array.isArray(curScene.items) &&
    curScene.items.length >= 2;
  const cardSpring = showPriceCard
    ? spring({ frame: localFrame, fps, config: { damping: 13, stiffness: 170 } })
    : 0;

  const isCtaFinale = curScene.overlay_type === "cta_subscribe";
  const ctaSpring = isCtaFinale
    ? spring({ frame: localFrame, fps, config: { damping: 11, stiffness: 160 } })
    : 0;

  return (
    <AbsoluteFill style={{ backgroundColor: "#020617", fontFamily: "DejaVu Sans, Arial, sans-serif", overflow: "hidden" }}>
      {audioUrl ? <Audio src={audioUrl.startsWith("http") ? audioUrl : staticFile(audioUrl)} /> : null}

      {/* Full-Screen Word-to-Word Matched Real HD Stock Video Sequences */}
      {safeScenes.map((sc, i) => {
        const startF = Math.max(0, Math.floor((sc.startSec ?? 0) * fps));
        const endF =
          i === safeScenes.length - 1
            ? durationInFrames
            : Math.min(durationInFrames, Math.max(startF + 1, Math.floor((sc.endSec ?? (durationInFrames / fps)) * fps)));
        const durF = Math.max(1, endF - startF);
        return (
          <Sequence key={i} from={startF} durationInFrames={durF}>
            <SceneFootageLayer scene={sc} durationFrames={durF} />
          </Sequence>
        );
      })}

      {/* Opening 2.6s High-Impact Red Hook Banner */}
      {t <= 2.6 && hookHeadline ? (
        <div
          style={{
            position: "absolute",
            top: 140,
            left: 64,
            right: 64,
            display: "flex",
            justifyContent: "center",
          }}
        >
          <div
            style={{
              backgroundColor: "rgba(220, 38, 38, 0.94)",
              color: "#ffffff",
              padding: "18px 32px",
              borderRadius: 18,
              fontSize: 42,
              fontWeight: 900,
              textAlign: "center",
              letterSpacing: 0.8,
              boxShadow: "0 14px 36px rgba(0, 0, 0, 0.55)",
              border: "4px solid #faf7f0",
            }}
          >
            {hookHeadline.toUpperCase()}
          </div>
        </div>
      ) : null}

      {/* Real Topic-Accurate Glassmorphic Price / Receipt Card (Zero Fake Placeholders!) */}
      {showPriceCard ? (
        <div
          style={{
            position: "absolute",
            top: 300,
            left: 95,
            right: 95,
            background: "rgba(15, 23, 42, 0.86)",
            border: "3px solid rgba(251, 191, 36, 0.75)",
            borderRadius: 24,
            padding: "24px 32px",
            boxShadow: "0 20px 55px rgba(0,0,0,0.6)",
            transform: `translateY(${(1 - cardSpring) * 30}px) scale(${0.92 + cardSpring * 0.08})`,
          }}
        >
          <div
            style={{
              color: "#fbbf24",
              fontSize: 26,
              fontWeight: 900,
              letterSpacing: 2,
              marginBottom: 14,
              textAlign: "center",
            }}
          >
            {curScene.overlay_type === "receipt_card" ? "THE REAL RECEIPT" : "PRICE BREAKDOWN"}
          </div>
          {curScene.items!.slice(0, 3).map((row, idx) => (
            <div
              key={idx}
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                padding: "12px 16px",
                marginBottom: idx < curScene.items!.length - 1 ? 10 : 0,
                borderRadius: 12,
                background: idx === 1 ? "rgba(220, 38, 38, 0.32)" : "rgba(255, 255, 255, 0.06)",
                border: idx === 1 ? "2px solid #ef4444" : "none",
                color: idx === 1 ? "#fecaca" : "#f8fafc",
                fontSize: 38,
                fontWeight: 800,
              }}
            >
              <span>{String(row[0] || "").toUpperCase()}</span>
              <span style={{ color: idx === 1 ? "#f87171" : "#fbbf24" }}>{String(row[1] || "")}</span>
            </div>
          ))}
        </div>
      ) : null}

      {/* Final Scene: Crisp Subscribe + YES/NO Comment Callout over Real Footage */}
      {isCtaFinale ? (
        <div
          style={{
            position: "absolute",
            top: 250,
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
              boxShadow: "0 16px 40px rgba(0, 0, 0, 0.65)",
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
                boxShadow: "0 10px 25px rgba(0,0,0,0.5)",
              }}
            >
              COMMENT: YES
            </div>
            <div
              style={{
                backgroundColor: "rgba(15, 23, 42, 0.92)",
                color: "#f8fafc",
                padding: "12px 34px",
                borderRadius: 14,
                fontSize: 34,
                fontWeight: 900,
                border: "3px solid #94a3b8",
                boxShadow: "0 10px 25px rgba(0,0,0,0.5)",
              }}
            >
              OR NO
            </div>
          </div>
        </div>
      ) : null}

      {/* Signature High-Contrast Karaoke Captions */}
      {activeCap ? (
        <div
          style={{
            position: "absolute",
            bottom: 390,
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
              padding: "20px 38px",
              borderRadius: 14,
              boxShadow: "0 14px 36px rgba(0,0,0,0.65)",
              display: "flex",
              flexWrap: "wrap",
              justifyContent: "center",
              gap: 16,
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
                    fontSize: isMoney && isActive ? 70 : 62,
                    fontWeight: 900,
                    color: isActive ? (isMoney ? "#b91c1c" : "#dc2626") : isMoney ? "#92400e" : "#1c1917",
                    letterSpacing: 0.8,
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

      {/* Top Progress Bar */}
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
