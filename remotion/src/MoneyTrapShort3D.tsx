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

export interface CinemaScene {
  scene_number?: number;
  narration?: string;
  image_prompt?: string;
  imageSrc?: string;
  camera?: string;
  atmosphere?: string;
  is_cta?: boolean;
  startSec?: number;
  endSec?: number;
}

export interface ShortProps {
  durationSec: number;
  audioUrl: string;
  hookHeadline: string;
  locationStamp?: string;
  brandTag: string;
  scenes: CinemaScene[];
  captions: CaptionChunk[];
}

const SubtleCinemaAtmosphere: React.FC<{ atmosphere: string; t: number }> = ({ atmosphere, t }) => {
  if (!atmosphere || atmosphere === "none") return null;
  return (
    <svg viewBox="0 0 1080 1920" width={1080} height={1920} style={{ position: "absolute", inset: 0, pointerEvents: "none" }}>
      {atmosphere === "rain_storm" ? (
        <g opacity={0.32} stroke="#cbd5e1" strokeWidth={2.5}>
          {Array.from({ length: 24 }, (_, i) => {
            const rx = (i * 51 + t * 140) % 1120 - 20;
            const ry = (i * 97 + t * 920) % 1980 - 60;
            return <line key={i} x1={rx} y1={ry} x2={rx - 14} y2={ry + 65} />;
          })}
        </g>
      ) : null}

      {atmosphere === "mist_fog" ? (
        <g opacity={0.18}>
          {[0, 1, 2].map((i) => {
            const mx = ((t * (24 + i * 10) + i * 390) % 1540) - 260;
            return <ellipse key={i} cx={mx} cy={1360 + i * 130} rx={440} ry={78} fill="#e2e8f0" />;
          })}
        </g>
      ) : null}

      {atmosphere === "sun_rays" ? (
        <g opacity={0.11 + Math.sin(t * 1.4) * 0.04}>
          <polygon points="120,0 380,0 780,1920 420,1920" fill="#fde68a" />
          <polygon points="560,0 760,0 1080,1920 820,1920" fill="#fde68a" />
        </g>
      ) : null}

      {atmosphere === "dust_indoors" ? (
        <g>
          {Array.from({ length: 14 }, (_, i) => {
            const dx = (i * 83 + Math.sin(t * 0.8 + i) * 28) % 1080;
            const dy = 1850 - ((t * (20 + (i % 4) * 7) + i * 140) % 1850);
            return <circle key={i} cx={dx} cy={dy} r={2.8 + (i % 3) * 1.5} fill="#fef08a" opacity={0.26 + Math.sin(t * 2.2 + i) * 0.14} />;
          })}
        </g>
      ) : null}
    </svg>
  );
};

const CinemaShotLayer: React.FC<{ scene: CinemaScene; durationFrames: number }> = ({ scene, durationFrames }) => {
  const localFrame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = localFrame / fps;
  const dur = Math.max(1, durationFrames);
  const cam = scene.camera || "zoom_in";

  // Smooth Hollywood Ken Burns push/pull + gentle organic drift (ZERO cutout artifacts!)
  const scale =
    cam === "zoom_out"
      ? interpolate(localFrame, [0, dur], [1.14, 1.02], { extrapolateRight: "clamp" })
      : interpolate(localFrame, [0, dur], [1.02, 1.14], { extrapolateRight: "clamp" });

  const tx =
    cam === "pan_right"
      ? interpolate(localFrame, [0, dur], [-30, 30], { extrapolateRight: "clamp" })
      : cam === "pan_left"
        ? interpolate(localFrame, [0, dur], [30, -30], { extrapolateRight: "clamp" })
        : Math.sin(t * 0.7) * 6;

  const ty = Math.cos(t * 0.6) * 5;
  const fade = interpolate(localFrame, [0, 9], [0.2, 1], { extrapolateRight: "clamp" });

  return (
    <AbsoluteFill style={{ backgroundColor: "#0e0c14", overflow: "hidden", opacity: fade }}>
      {scene.imageSrc ? (
        <Img
          src={staticFile(scene.imageSrc)}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            transform: `scale(${scale}) translate(${tx}px, ${ty}px)`,
            filter: "contrast(1.07) saturate(1.06)",
          }}
        />
      ) : (
        <AbsoluteFill style={{ background: "radial-gradient(circle at 50% 45%, #2d2538 0%, #15121d 70%, #09080e 100%)" }} />
      )}

      <SubtleCinemaAtmosphere atmosphere={scene.atmosphere || "dust_indoors"} t={t} />

      {/* Cinema Letterbox Vignette & Caption Scrim */}
      <AbsoluteFill
        style={{
          background:
            "linear-gradient(180deg, rgba(10,8,16,0.58) 0%, rgba(10,8,16,0.08) 26%, rgba(10,8,16,0.14) 60%, rgba(10,8,16,0.86) 100%)",
        }}
      />
    </AbsoluteFill>
  );
};

export const MoneyTrapShort3D: React.FC<ShortProps> = ({
  audioUrl,
  hookHeadline,
  locationStamp,
  brandTag,
  scenes,
  captions,
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const t = frame / fps;

  const safeScenes: CinemaScene[] =
    scenes && scenes.length > 0 ? scenes : [{ camera: "zoom_in", atmosphere: "dust_indoors", startSec: 0, endSec: durationInFrames / fps }];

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
    <AbsoluteFill style={{ backgroundColor: "#0e0c14", overflow: "hidden" }}>
      {audioUrl ? <Audio src={audioUrl.startsWith("http") ? audioUrl : staticFile(audioUrl)} /> : null}

      {safeScenes.map((sc, i) => {
        const startF = Math.max(0, Math.floor((sc.startSec ?? 0) * fps));
        const endF =
          i === safeScenes.length - 1
            ? durationInFrames
            : Math.min(durationInFrames, Math.max(startF + 1, Math.floor((sc.endSec ?? durationInFrames / fps) * fps)));
        const durF = Math.max(1, endF - startF);
        return (
          <Sequence key={i} from={startF} durationInFrames={durF}>
            <CinemaShotLayer scene={sc} durationFrames={durF} />
          </Sequence>
        );
      })}

      {/* 0.0s Subtle Cinema Camera Flash Pattern-Interrupt */}
      {frame < 7 ? (
        <AbsoluteFill style={{ backgroundColor: '#fffbeb', opacity: interpolate(frame, [0, 7], [0.42, 0]), pointerEvents: 'none' }} />
      ) : null}

      {/* Netflix Documentary Location & Year Stamp */}
      {locationStamp && t > 2.4 && !cur.is_cta ? (
        <div style={{ position: 'absolute', top: 96, left: 54, display: 'flex', alignItems: 'center', gap: 10, backgroundColor: 'rgba(14,12,20,0.72)', padding: '8px 18px', borderRadius: 8, borderLeft: '4px solid #d4a44a' }}>
          <span style={{ fontFamily: "Georgia, 'DejaVu Serif', serif", fontSize: 22, fontWeight: 700, color: '#f3d284', letterSpacing: 2.2 }}>{locationStamp.toUpperCase()}</span>
        </div>
      ) : null}

      {t <= 2.4 && hookHeadline ? (
        <div style={{ position: "absolute", top: 125, left: 60, right: 60, display: "flex", justifyContent: "center" }}>
          <div
            style={{
              backgroundColor: "rgba(18, 14, 26, 0.90)",
              color: "#f3d284",
              padding: "16px 30px",
              borderRadius: 14,
              fontSize: 36,
              fontWeight: 700,
              fontFamily: "Georgia, 'DejaVu Serif', serif",
              textAlign: "center",
              letterSpacing: 1.3,
              border: "2.5px solid #d4a44a",
              boxShadow: "0 14px 36px rgba(0, 0, 0, 0.7)",
            }}
          >
            {hookHeadline.toUpperCase()}
          </div>
        </div>
      ) : null}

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
            <div style={{ backgroundColor: "rgba(24, 20, 32, 0.92)", color: "#faf6ed", padding: "12px 32px", borderRadius: 14, fontSize: 32, fontWeight: 800, border: "3px solid #e8cf95" }}>
              OR NO
            </div>
          </div>
        </div>
      ) : null}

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
              textShadow: "0 5px 22px rgba(0, 0, 0, 0.96), 0 2px 6px rgba(0, 0, 0, 0.98)",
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
                    color: isActive ? "#6ee7d8" : /\d/.test(w.word) ? "#f3d284" : "#faf6ed",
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
