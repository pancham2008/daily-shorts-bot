import React from "react";
import { AbsoluteFill, Audio, Img, Sequence, staticFile, useCurrentFrame, useVideoConfig, spring, interpolate } from "remotion";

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

export interface FluxScene {
  scene_number?: number;
  narration?: string;
  image_prompt?: string;
  imageSrc?: string;
  camera?: string;
  is_cta?: boolean;
  startSec?: number;
  endSec?: number;
}

export interface ShortProps {
  durationSec: number;
  audioUrl: string;
  hookHeadline: string;
  brandTag: string;
  scenes: FluxScene[];
  captions: CaptionChunk[];
}

const ArtSceneLayer: React.FC<{ scene: FluxScene; durationFrames: number }> = ({ scene, durationFrames }) => {
  const localFrame = useCurrentFrame();
  const cam = scene.camera || "zoom_in";
  const dur = Math.max(1, durationFrames);

  const scale =
    cam === "zoom_out"
      ? interpolate(localFrame, [0, dur], [1.14, 1.02], { extrapolateRight: "clamp" })
      : interpolate(localFrame, [0, dur], [1.02, 1.14], { extrapolateRight: "clamp" });

  const tx =
    cam === "pan_right"
      ? interpolate(localFrame, [0, dur], [-28, 28], { extrapolateRight: "clamp" })
      : cam === "pan_left"
        ? interpolate(localFrame, [0, dur], [28, -28], { extrapolateRight: "clamp" })
        : 0;

  const fade = interpolate(localFrame, [0, 8], [0.25, 1], { extrapolateRight: "clamp" });

  return (
    <AbsoluteFill style={{ backgroundColor: "#14111a", overflow: "hidden", opacity: fade }}>
      {scene.imageSrc ? (
        <Img
          src={staticFile(scene.imageSrc)}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            transform: `scale(${scale}) translateX(${tx}px)`,
            filter: "contrast(1.06) saturate(1.08)",
          }}
        />
      ) : (
        <AbsoluteFill
          style={{
            background: "radial-gradient(circle at 50% 45%, #3b2f45 0%, #1d1a24 65%, #0e0c14 100%)",
          }}
        />
      )}

      {/* Cinematic Warm Vignette + Top/Bottom Contrast Scrim */}
      <AbsoluteFill
        style={{
          background:
            "linear-gradient(180deg, rgba(16,13,22,0.58) 0%, rgba(16,13,22,0.12) 28%, rgba(16,13,22,0.16) 60%, rgba(16,13,22,0.82) 100%)",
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

  const safeScenes: FluxScene[] =
    scenes && scenes.length > 0
      ? scenes
      : [{ camera: "zoom_in", startSec: 0, endSec: durationInFrames / fps }];

  let sceneIdx = safeScenes.findIndex((s, i) => {
    const start = s.startSec ?? (i * (durationInFrames / fps)) / safeScenes.length;
    const end = s.endSec ?? ((i + 1) * (durationInFrames / fps)) / safeScenes.length;
    return i === safeScenes.length - 1 ? t >= start : t >= start && t < end;
  });
  if (sceneIdx < 0) sceneIdx = safeScenes.length - 1;
  const cur = safeScenes[sceneIdx];
  const localFrame = Math.max(0, frame - Math.floor((cur.startSec ?? 0) * fps));
  const ctaPop = cur.is_cta ? spring({ frame: localFrame, fps, config: { damping: 12, stiffness: 165 } }) : 0;

  const activeCap = captions.find((c) => t >= c.start && t <= c.end + 0.14);

  return (
    <AbsoluteFill style={{ backgroundColor: "#14111a", overflow: "hidden" }}>
      {audioUrl ? <Audio src={audioUrl.startsWith("http") ? audioUrl : staticFile(audioUrl)} /> : null}

      {/* Full-Screen Bespoke FLUX.1-schnell AI Illustrations (Word-to-Word Synced) */}
      {safeScenes.map((sc, i) => {
        const startF = Math.max(0, Math.floor((sc.startSec ?? 0) * fps));
        const endF =
          i === safeScenes.length - 1
            ? durationInFrames
            : Math.min(durationInFrames, Math.max(startF + 1, Math.floor((sc.endSec ?? durationInFrames / fps) * fps)));
        const durF = Math.max(1, endF - startF);
        return (
          <Sequence key={i} from={startF} durationInFrames={durF}>
            <ArtSceneLayer scene={sc} durationFrames={durF} />
          </Sequence>
        );
      })}

      {/* Opening 2.3s Gold-Trimmed Hook Banner */}
      {t <= 2.3 && hookHeadline ? (
        <div style={{ position: "absolute", top: 120, left: 64, right: 64, display: "flex", justifyContent: "center" }}>
          <div
            style={{
              backgroundColor: "rgba(22, 18, 30, 0.88)",
              color: "#f3d284",
              padding: "16px 30px",
              borderRadius: 14,
              fontSize: 36,
              fontWeight: 700,
              fontFamily: "Georgia, 'DejaVu Serif', serif",
              textAlign: "center",
              letterSpacing: 1.4,
              border: "2.5px solid #d4a44a",
              boxShadow: "0 12px 32px rgba(0, 0, 0, 0.65)",
            }}
          >
            {hookHeadline.toUpperCase()}
          </div>
        </div>
      ) : null}

      {/* Final Scene Subscribe + YES/NO CTA */}
      {cur.is_cta ? (
        <div
          style={{
            position: "absolute",
            top: 260,
            left: 70,
            right: 70,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            gap: 18,
            transform: `scale(${0.9 + ctaPop * 0.1})`,
          }}
        >
          <div
            style={{
              backgroundColor: "rgba(184, 59, 50, 0.95)",
              color: "#faf6ed",
              padding: "16px 42px",
              borderRadius: 999,
              fontSize: 40,
              fontWeight: 800,
              fontFamily: "Georgia, 'DejaVu Serif', serif",
              border: "4px solid #e8cf95",
              boxShadow: "0 14px 36px rgba(0,0,0,0.65)",
            }}
          >
            SUBSCRIBE • {brandTag || "@PanchamDocs"}
          </div>
          <div style={{ display: "flex", gap: 20 }}>
            <div style={{ backgroundColor: "#2f6f5e", color: "#faf6ed", padding: "12px 32px", borderRadius: 14, fontSize: 32, fontWeight: 800, border: "3px solid #e8cf95" }}>
              COMMENT YES
            </div>
            <div style={{ backgroundColor: "rgba(35, 31, 43, 0.92)", color: "#faf6ed", padding: "12px 32px", borderRadius: 14, fontSize: 32, fontWeight: 800, border: "3px solid #e8cf95" }}>
              OR NO
            </div>
          </div>
        </div>
      ) : null}

      {/* Editorial Serif Karaoke Captions (No White Box) */}
      {activeCap ? (
        <div style={{ position: "absolute", bottom: 370, left: 60, right: 60, display: "flex", flexDirection: "column", alignItems: "center", gap: 14 }}>
          <div
            style={{
              display: "flex",
              flexWrap: "wrap",
              justifyContent: "center",
              gap: 18,
              maxWidth: 940,
              fontFamily: "Georgia, 'DejaVu Serif', serif",
              textShadow: "0 5px 20px rgba(0, 0, 0, 0.96), 0 2px 5px rgba(0, 0, 0, 0.98)",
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
                    fontSize: isActive ? 68 : 62,
                    fontWeight: 700,
                    letterSpacing: 1.6,
                    color: isActive ? "#6ee7d8" : "#faf6ed",
                  }}
                >
                  {w.word.toUpperCase()}
                </span>
              );
            })}
          </div>
          <div style={{ fontFamily: "Georgia, 'DejaVu Serif', serif", fontSize: 24, color: "rgba(232, 207, 149, 0.65)", letterSpacing: 1.5, textShadow: "0 2px 8px rgba(0,0,0,0.9)" }}>
            {brandTag || "@PanchamDocs"}
          </div>
        </div>
      ) : null}

      <div style={{ position: "absolute", top: 0, left: 0, height: 8, width: `${(frame / durationInFrames) * 100}%`, backgroundColor: "#d4a44a" }} />
    </AbsoluteFill>
  );
};
