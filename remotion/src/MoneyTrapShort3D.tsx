import React from "react";
import { AbsoluteFill, Audio, staticFile, useCurrentFrame, useVideoConfig, spring, interpolate } from "remotion";
import { GoldenBankGate, ModernCityBackdrop, ModernHumanPuppet } from "./ModernPuppets";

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

export interface MarionetteScene {
  scene_number?: number;
  scene_type: string;
  setting?: string;
  narration?: string;
  items?: string[][];
  startSec?: number;
  endSec?: number;
}

export interface ShortProps {
  durationSec: number;
  audioUrl: string;
  hookHeadline: string;
  brandTag: string;
  scenes: MarionetteScene[];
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

  const safeScenes: MarionetteScene[] =
    scenes && scenes.length > 0
      ? scenes
      : [{ scene_type: "hero_closeup", setting: "bank_street", items: [], startSec: 0, endSec: durationInFrames / fps }];

  let sceneIdx = safeScenes.findIndex((s, i) => {
    const start = s.startSec ?? (i * (durationInFrames / fps)) / safeScenes.length;
    const end = s.endSec ?? ((i + 1) * (durationInFrames / fps)) / safeScenes.length;
    return i === safeScenes.length - 1 ? t >= start : t >= start && t < end;
  });
  if (sceneIdx < 0) sceneIdx = safeScenes.length - 1;

  const curScene = safeScenes[sceneIdx];
  const sceneStart = curScene.startSec ?? 0;
  const sceneEnd = curScene.endSec ?? durationInFrames / fps;
  const localT = Math.max(0, t - sceneStart);
  const localFrame = Math.floor(localT * fps);
  const sceneDur = Math.max(0.5, sceneEnd - sceneStart);
  const prog = Math.min(1, localT / sceneDur);

  // Smooth fade-in on each scene cut
  const fade = interpolate(localFrame, [0, 8], [0.25, 1], { extrapolateRight: "clamp" });
  const pop = spring({ frame: localFrame, fps, config: { damping: 14, stiffness: 150 } });

  const activeCap = captions.find((c) => t >= c.start && t <= c.end + 0.14);
  const hasItems = Array.isArray(curScene.items) && curScene.items.length >= 2;

  const sType = curScene.scene_type || "hero_closeup";
  const setting = curScene.setting || "bank_street";

  return (
    <AbsoluteFill style={{ backgroundColor: "#1d1a24", overflow: "hidden" }}>
      {audioUrl ? <Audio src={audioUrl.startsWith("http") ? audioUrl : staticFile(audioUrl)} /> : null}

      {/* Full-Screen 1080x1920 Articulated Paper-Cutout SVG Stage */}
      <svg viewBox="0 0 1080 1920" width={1080} height={1920} style={{ opacity: fade }}>
        <ModernCityBackdrop
          t={t}
          setting={setting}
          glowIntensity={sType === "gate_slam_trap" || sType === "puppet_fall_curse" ? 0.55 : 0.92}
        />

        {/* Scene 1: Hero Close-Up Portrait (Executive or Barista presenting the trap) */}
        {sType === "hero_closeup" ? (
          <g>
            <ModernHumanPuppet
              x={540}
              y={1440}
              scale={2.45 * (0.95 + pop * 0.05)}
              role={setting === "cafe" ? "barista" : "executive"}
              pose={setting === "cafe" ? "hold_coffee" : "point"}
              t={t}
            />
          </g>
        ) : sType === "golden_gate_open" ? (
          <g>
            <GoldenBankGate openProgress={interpolate(prog, [0, 0.7], [0, 0.9], { extrapolateRight: "clamp" })} label="THE $0 PROMISE" />
            <ModernHumanPuppet x={200} y={1450} scale={1.38} role="executive" pose="point" facing="right" t={t} />
            <ModernHumanPuppet x={880} y={1450} scale={1.38} role="executive" pose="hold_card" facing="left" t={t} phase={1.4} />
          </g>
        ) : sType === "crowd_walking" ? (
          <g>
            <GoldenBankGate openProgress={0.25} label={setting === "cafe" ? "CITY COFFEE CO." : "MEGA CORP"} />
            {[0, 1, 2, 3].map((idx) => (
              <ModernHumanPuppet
                key={idx}
                x={120 + idx * 210 + prog * 180}
                y={1500}
                scale={1.15}
                role="consumer"
                pose="walk"
                facing="right"
                t={t}
                phase={idx * 0.9}
              />
            ))}
          </g>
        ) : sType === "deal_vs_trap" ? (
          <g>
            <GoldenBankGate openProgress={0.05} label="FINE PRINT" />
            <ModernHumanPuppet x={250} y={1460} scale={1.45} role="consumer" pose={setting === "cafe" ? "hold_coffee" : "hold_phone"} facing="right" t={t} />
            <ModernHumanPuppet x={820} y={1460} scale={1.45} role="executive" pose="point" facing="left" t={t} phase={1.2} />
          </g>
        ) : sType === "phone_checkout" ? (
          <g>
            {/* Giant Vintage-Cutout Modern Smartphone in Center */}
            <g transform={`translate(540, 1270) scale(${0.92 + pop * 0.08})`}>
              <rect x={-185} y={-300} width={370} height={600} rx={36} fill="#262230" stroke="#d4a44a" strokeWidth={8} />
              <rect x={-158} y={-255} width={316} height={495} rx={16} fill="#181520" stroke="#474157" strokeWidth={3} />
              <text x={0} y={-195} textAnchor="middle" fill="#e8cf95" fontSize={28} fontWeight="bold" letterSpacing={3}>
                CHECKOUT TRAP
              </text>
              {(hasItems ? curScene.items!.slice(0, 3) : [["LISTED", "LOW"], ["HIDDEN FEE", "ADDED"], ["TOTAL", "HIGHER"]]).map(
                (row, i) => (
                  <g key={i} transform={`translate(0, ${-110 + i * 115})`}>
                    <rect
                      x={-132}
                      y={-40}
                      width={264}
                      height={84}
                      rx={12}
                      fill={i === 1 ? "#7f2d2d" : "#2c2838"}
                      stroke={i === 1 ? "#ef4444" : "#d4a44a"}
                      strokeWidth={3}
                    />
                    <text x={-112} y={10} fill="#f8f4e8" fontSize={26} fontWeight="bold">
                      {String(row[0] || "").toUpperCase().slice(0, 12)}
                    </text>
                    <text x={112} y={10} textAnchor="end" fill={i === 1 ? "#fca5a5" : "#6ee7d8"} fontSize={30} fontWeight="bold">
                      {String(row[1] || "").slice(0, 10)}
                    </text>
                  </g>
                )
              )}
            </g>
            <ModernHumanPuppet x={170} y={1500} scale={1.3} role="consumer" pose="shock" facing="right" t={t} />
          </g>
        ) : sType === "receipt_reveal" ? (
          <g>
            {/* Vintage-Cutout Long Paper Receipt Scroll */}
            <g transform={`translate(540, 1250) scale(${0.92 + pop * 0.08})`}>
              <rect x={-230} y={-280} width={460} height={540} rx={14} fill="#f4ecd8" stroke="#2c241d" strokeWidth={6} />
              <rect x={-230} y={-280} width={460} height={86} rx={10} fill="#2b2634" stroke="#2c241d" strokeWidth={5} />
              <text x={0} y={-225} textAnchor="middle" fill="#e8cf95" fontSize={34} fontWeight="bold" letterSpacing={3} fontFamily="Georgia, serif">
                THE REAL BILL
              </text>
              {(hasItems ? curScene.items!.slice(0, 3) : [["BASE PRICE", "LOW"], ["EXTRA FEE", "HIDDEN"], ["YOU PAY", "MORE"]]).map(
                (row, i) => (
                  <g key={i} transform={`translate(0, ${-115 + i * 120})`}>
                    {i === 1 ? <rect x={-205} y={-48} width={410} height={86} rx={8} fill="#f8d7da" stroke="#b91c1c" strokeWidth={3} /> : null}
                    <text x={-185} y={8} fill={i === 1 ? "#991b1b" : "#26212c"} fontSize={32} fontWeight="bold">
                      {String(row[0] || "").toUpperCase().slice(0, 14)}
                    </text>
                    <text x={185} y={8} textAnchor="end" fill={i === 1 ? "#b91c1c" : "#1f1b24"} fontSize={38} fontWeight="bold" fontFamily="Georgia, serif">
                      {String(row[1] || "").slice(0, 12)}
                    </text>
                    <line x1={-190} y1={48} x2={190} y2={48} stroke="#cbbba0" strokeWidth={2.5} strokeDasharray="6 6" />
                  </g>
                )
              )}
            </g>
          </g>
        ) : sType === "gate_slam_trap" ? (
          <g>
            {/* Doors physically SLAM shut on the consumer! */}
            <GoldenBankGate openProgress={interpolate(prog, [0, 0.45], [0.85, 0], { extrapolateRight: "clamp" })} label="LOCKED IN" />
            <ModernHumanPuppet x={540} y={1490} scale={1.45} role="consumer" pose="shock" t={t} />
          </g>
        ) : sType === "puppet_fall_curse" ? (
          <g>
            {/* Dramatic falling puppets (Exact homage to @thelostpuranas falling scene!) */}
            <g transform="translate(540, 440) scale(0.45)">
              <GoldenBankGate openProgress={0} label="CLOSED" />
            </g>
            <ModernHumanPuppet x={310} y={1180 + prog * 280} scale={1.32} role="consumer" pose="falling" facing="right" t={t} />
            <ModernHumanPuppet x={770} y={1180 + prog * 280} scale={1.32} role="consumer" pose="falling" facing="left" t={t} phase={1.7} />
          </g>
        ) : sType === "cta_finale" ? (
          <g>
            <ModernHumanPuppet x={540} y={1460} scale={1.75} role="consumer" pose="point" t={t} />
            {/* Vintage-Gold Framed Subscribe & YES/NO Plaque */}
            <g transform={`translate(540, 960) scale(${0.9 + pop * 0.1})`}>
              <rect x={-300} y={-70} width={600} height={110} rx={55} fill="#b83b32" stroke="#e8cf95" strokeWidth={5} />
              <text x={0} y={2} textAnchor="middle" fill="#faf6ed" fontSize={40} fontWeight="bold" letterSpacing={2.5} fontFamily="Georgia, serif">
                SUBSCRIBE • {brandTag || "@PanchamDocs"}
              </text>
              <rect x={-250} y={68} width={235} height={74} rx={16} fill="#2f6f5e" stroke="#e8cf95" strokeWidth={3.5} />
              <text x={-132} y={116} textAnchor="middle" fill="#faf6ed" fontSize={32} fontWeight="bold">
                COMMENT YES
              </text>
              <rect x={15} y={68} width={235} height={74} rx={16} fill="#312d3c" stroke="#e8cf95" strokeWidth={3.5} />
              <text x={132} y={116} textAnchor="middle" fill="#faf6ed" fontSize={32} fontWeight="bold">
                OR NO
              </text>
            </g>
          </g>
        ) : (
          <g>
            <ModernHumanPuppet x={540} y={1460} scale={1.85} role="consumer" pose="hold_card" t={t} />
          </g>
        )}

        {/* Subtle Paper-Grain Vignette Frame */}
        <rect x={0} y={0} width={1080} height={1920} fill="none" stroke="#120f17" strokeWidth={40} opacity={0.45} />
      </svg>

      {/* Signature Editorial Serif Captions (Exact @thelostpuranas Style — NO White Box!) */}
      {activeCap ? (
        <div
          style={{
            position: "absolute",
            top: 560,
            left: 60,
            right: 60,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            gap: 14,
          }}
        >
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
              const isMoney = /[$%]/.test(w.word) || Boolean(w.emphasis);
              return (
                <span
                  key={idx}
                  style={{
                    fontSize: isMoney && isActive ? 68 : 62,
                    fontWeight: 700,
                    letterSpacing: 2,
                    color: isActive ? "#6ee7d8" : isMoney ? "#f3d284" : "#f7f2e7",
                  }}
                >
                  {w.word.toUpperCase()}
                </span>
              );
            })}
          </div>

          {/* Subtle Centered Watermark Right Below Captions (like @thelostpuranas) */}
          <div
            style={{
              fontFamily: "Georgia, 'DejaVu Serif', serif",
              fontSize: 24,
              color: "rgba(232, 207, 149, 0.48)",
              letterSpacing: 1.5,
            }}
          >
            {brandTag || "@PanchamDocs"}
          </div>
        </div>
      ) : null}

      {/* Opening 2.2s Subtle Gold-Bordered Hook Banner at Top */}
      {t <= 2.2 && hookHeadline ? (
        <div
          style={{
            position: "absolute",
            top: 110,
            left: 70,
            right: 70,
            display: "flex",
            justifyContent: "center",
          }}
        >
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

      {/* Thin Vintage Gold Top Progress Bar */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          height: 8,
          width: `${(frame / durationInFrames) * 100}%`,
          backgroundColor: "#d4a44a",
        }}
      />
    </AbsoluteFill>
  );
};
