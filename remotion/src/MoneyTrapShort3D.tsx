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

export interface LivingScene {
  scene_number?: number;
  narration?: string;
  image_prompt?: string;
  imageSrc?: string;
  bgSrc?: string;
  fgSrc?: string;
  has25D?: boolean;
  camera?: string;
  motion_mode?: string;
  atmosphere?: string;
  is_cta?: boolean;
  startSec?: number;
  endSec?: number;
}

export interface ShortProps {
  durationSec: number;
  audioUrl: string;
  hookHeadline: string;
  brandTag: string;
  scenes: LivingScene[];
  captions: CaptionChunk[];
}

const LivingAtmosphereOverlay: React.FC<{ atmosphere: string; t: number }> = ({ atmosphere, t }) => {
  if (!atmosphere || atmosphere === "none") return null;

  return (
    <svg
      viewBox="0 0 1080 1920"
      width={1080}
      height={1920}
      style={{ position: "absolute", inset: 0, pointerEvents: "none" }}
    >
      {/* Flying Flapping Birds Silhouettes across Upper Sky */}
      {atmosphere === "birds_sky" ? (
        <g opacity={0.62}>
          {[
            { y: 270, speed: 78, offset: 0, s: 1.0 },
            { y: 340, speed: 62, offset: 280, s: 0.78 },
            { y: 230, speed: 92, offset: 590, s: 0.65 },
            { y: 390, speed: 54, offset: 820, s: 0.85 },
          ].map((b, i) => {
            const bx = ((t * b.speed + b.offset) % 1260) - 90;
            const by = b.y + Math.sin(t * 2.2 + i) * 16;
            const wing = Math.sin(t * 9.5 + i * 1.7) * 14;
            return (
              <path
                key={i}
                d={`M -28 ${wing} Q -12 -14 0 0 Q 12 -14 28 ${wing}`}
                transform={`translate(${bx}, ${by}) scale(${b.s})`}
                fill="none"
                stroke="#1c1824"
                strokeWidth={4.5}
                strokeLinecap="round"
              />
            );
          })}
        </g>
      ) : null}

      {/* Soft Drifting Forest / Night Mist */}
      {atmosphere === "mist_forest" ? (
        <g opacity={0.26}>
          {[0, 1, 2].map((i) => {
            const mx = ((t * (28 + i * 12) + i * 380) % 1500) - 240;
            return (
              <ellipse
                key={i}
                cx={mx}
                cy={1240 + i * 150}
                rx={420}
                ry={85}
                fill="#e2e8f0"
              />
            );
          })}
        </g>
      ) : null}

      {/* Warm Breathing Sun Rays */}
      {atmosphere === "sun_rays" ? (
        <g opacity={0.14 + Math.sin(t * 1.4) * 0.05}>
          <polygon points="120,0 380,0 780,1920 420,1920" fill="#fde68a" />
          <polygon points="560,0 760,0 1080,1920 820,1920" fill="#fde68a" />
        </g>
      ) : null}

      {/* Gently Floating Golden Dust Motes Indoors */}
      {atmosphere === "dust_indoors" ? (
        <g>
          {Array.from({ length: 14 }, (_, i) => {
            const dx = (i * 83 + Math.sin(t * 0.9 + i) * 32) % 1080;
            const dy = 1850 - ((t * (22 + (i % 4) * 8) + i * 140) % 1850);
            const r = 3 + (i % 4) * 1.8;
            return (
              <circle
                key={i}
                cx={dx}
                cy={dy}
                r={r}
                fill="#fef08a"
                opacity={0.28 + Math.sin(t * 2.5 + i) * 0.18}
              />
            );
          })}
        </g>
      ) : null}
    </svg>
  );
};

const LivingPhotoSceneLayer: React.FC<{ scene: LivingScene; durationFrames: number }> = ({
  scene,
  durationFrames,
}) => {
  const localFrame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = localFrame / fps;
  const dur = Math.max(1, durationFrames);
  const fade = interpolate(localFrame, [0, 8], [0.25, 1], { extrapolateRight: "clamp" });

  const mode = scene.motion_mode || "character_breathe";
  const cam = scene.camera || "zoom_in";
  const atm = scene.atmosphere || "dust_indoors";
  const use25D = Boolean(scene.has25D && scene.bgSrc && scene.fgSrc);

  // Independent Background vs Character Motion!
  const bgScale =
    mode === "bg_parallax"
      ? interpolate(localFrame, [0, dur], [1.08, 1.18], { extrapolateRight: "clamp" })
      : interpolate(localFrame, [0, dur], [1.04, 1.07], { extrapolateRight: "clamp" });
  const bgTx =
    mode === "bg_parallax"
      ? interpolate(localFrame, [0, dur], cam === "pan_left" ? [28, -28] : [-28, 28], { extrapolateRight: "clamp" })
      : interpolate(localFrame, [0, dur], [-6, 6], { extrapolateRight: "clamp" });

  const fgBreatheScale = mode === "character_breathe" ? 1.02 + Math.sin(t * 2.1) * 0.018 : 1.01 + Math.sin(t * 1.5) * 0.008;
  const fgBobY = mode === "character_breathe" ? Math.sin(t * 2.1) * -9 : Math.sin(t * 1.4) * -3;
  const fgSwayRot = mode === "character_breathe" ? Math.sin(t * 1.3) * 1.35 : 0;
  const fgTx = mode === "bg_parallax" ? -bgTx * 0.45 : Math.sin(t * 1.1) * 7;

  return (
    <AbsoluteFill style={{ backgroundColor: "#14111a", overflow: "hidden", opacity: fade }}>
      {use25D ? (
        <>
          {/* Layer 1: Inpainted Background (moves independently!) */}
          <Img
            src={staticFile(scene.bgSrc!)}
            style={{
              position: "absolute",
              inset: 0,
              width: "100%",
              height: "100%",
              objectFit: "cover",
              transform: `scale(${bgScale}) translateX(${bgTx}px)`,
              filter: "contrast(1.05) saturate(1.06)",
            }}
          />

          {/* Layer 2: Living Atmospheric Micro-Details BETWEEN BG & Character! */}
          <LivingAtmosphereOverlay atmosphere={atm} t={t} />

          {/* Layer 3: Separated Foreground Character (breathes & sways naturally!) */}
          <Img
            src={staticFile(scene.fgSrc!)}
            style={{
              position: "absolute",
              inset: 0,
              width: "100%",
              height: "100%",
              objectFit: "cover",
              transform: `scale(${fgBreatheScale}) translate(${fgTx}px, ${fgBobY}px) rotate(${fgSwayRot}deg)`,
              filter: "drop-shadow(0 18px 28px rgba(0, 0, 0, 0.52))",
            }}
          />
        </>
      ) : scene.imageSrc ? (
        <>
          <Img
            src={staticFile(scene.imageSrc)}
            style={{
              width: "100%",
              height: "100%",
              objectFit: "cover",
              transform: `scale(${bgScale}) translateX(${bgTx}px)`,
              filter: "contrast(1.06) saturate(1.08)",
            }}
          />
          <LivingAtmosphereOverlay atmosphere={atm} t={t} />
        </>
      ) : (
        <AbsoluteFill style={{ background: "radial-gradient(circle at 50% 45%, #3b2f45 0%, #1d1a24 65%, #0e0c14 100%)" }} />
      )}

      {/* Cinematic Warm Vignette */}
      <AbsoluteFill
        style={{
          background:
            "linear-gradient(180deg, rgba(16,13,22,0.56) 0%, rgba(16,13,22,0.10) 28%, rgba(16,13,22,0.14) 60%, rgba(16,13,22,0.82) 100%)",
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

  const safeScenes: LivingScene[] =
    scenes && scenes.length > 0
      ? scenes
      : [{ camera: "zoom_in", motion_mode: "character_breathe", atmosphere: "dust_indoors", startSec: 0, endSec: durationInFrames / fps }];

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

      {safeScenes.map((sc, i) => {
        const startF = Math.max(0, Math.floor((sc.startSec ?? 0) * fps));
        const endF =
          i === safeScenes.length - 1
            ? durationInFrames
            : Math.min(durationInFrames, Math.max(startF + 1, Math.floor((sc.endSec ?? durationInFrames / fps) * fps)));
        const durF = Math.max(1, endF - startF);
        return (
          <Sequence key={i} from={startF} durationInFrames={durF}>
            <LivingPhotoSceneLayer scene={sc} durationFrames={durF} />
          </Sequence>
        );
      })}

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
