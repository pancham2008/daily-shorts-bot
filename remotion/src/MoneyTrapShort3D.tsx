import React from "react";
import { AbsoluteFill, Audio, staticFile, useCurrentFrame, useVideoConfig, spring, interpolate } from "remotion";
import { FallingGoldCoins, GoldenBankGate, ModernCityBackdrop, ModernHumanPuppet } from "./ModernPuppets";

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
  emotion?: string;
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

function extractBigDollar(text: string): string {
  const m = String(text || "").match(/\$\d[\d,]*(?:\.\d{1,2})?/);
  return m ? m[0] : "";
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

  const fade = interpolate(localFrame, [0, 7], [0.3, 1], { extrapolateRight: "clamp" });
  const pop = spring({ frame: localFrame, fps, config: { damping: 13, stiffness: 165 } });
  const stampSlam = spring({ frame: Math.max(0, localFrame - 14), fps, config: { damping: 9, stiffness: 220 } });

  const activeCap = captions.find((c) => t >= c.start && t <= c.end + 0.14);
  const hasItems = Array.isArray(curScene.items) && curScene.items.length >= 2;

  const sType = curScene.scene_type || "hero_closeup";
  const setting = curScene.setting || "bank_street";
  const bigDollar = extractBigDollar(curScene.narration || hookHeadline);

  // App Dark-Pattern VFX: Cancel button shrinks while Subscribe & Pay grows!
  const cancelScale = interpolate(prog, [0, 0.8], [1.0, 0.42], { extrapolateRight: "clamp" });
  const payScale = interpolate(prog, [0, 0.8], [0.95, 1.14], { extrapolateRight: "clamp" });

  // Receipt Unfold VFX: Receipt physically rolls open downward!
  const unfoldHeight = interpolate(pop, [0, 1], [120, 560], { extrapolateRight: "clamp" });

  return (
    <AbsoluteFill style={{ backgroundColor: "#1d1a24", overflow: "hidden" }}>
      {audioUrl ? <Audio src={audioUrl.startsWith("http") ? audioUrl : staticFile(audioUrl)} /> : null}

      <svg viewBox="0 0 1080 1920" width={1080} height={1920} style={{ opacity: fade }}>
        <ModernCityBackdrop
          t={t}
          setting={setting}
          glowIntensity={sType === "gate_slam_trap" || sType === "puppet_fall_curse" ? 0.55 : 0.94}
        />

        {/* Scene 1: Pattern-Interrupt Hero Close-Up + Giant Dollar Reveal */}
        {sType === "hero_closeup" ? (
          <g>
            {bigDollar ? (
              <text
                x={540}
                y={1040}
                textAnchor="middle"
                fill="#f5d484"
                opacity={0.28 + pop * 0.25}
                fontSize={220 * (0.85 + pop * 0.15)}
                fontWeight="bold"
                fontFamily="Georgia, serif"
              >
                {bigDollar}
              </text>
            ) : null}
            <ModernHumanPuppet
              x={540}
              y={1440}
              scale={2.45 * (0.95 + pop * 0.05)}
              role={setting === "cafe" ? "barista" : "fee_collector"}
              pose={setting === "cafe" ? "hold_coffee" : "point"}
              t={t}
            />
          </g>
        ) : sType === "golden_gate_open" ? (
          <g>
            <GoldenBankGate openProgress={interpolate(prog, [0, 0.7], [0, 0.92], { extrapolateRight: "clamp" })} label="THE HIDDEN VAULT" />
            <FallingGoldCoins t={t} />
            <ModernHumanPuppet x={200} y={1450} scale={1.38} role="executive" pose="point" facing="right" t={t} />
            <ModernHumanPuppet x={880} y={1450} scale={1.38} role="fee_collector" pose="hold_card" facing="left" t={t} phase={1.4} />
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
                role={idx === 2 ? "clever_shopper" : "consumer"}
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
            <ModernHumanPuppet x={250} y={1460} scale={1.45} role="consumer" pose="suspicious" facing="right" t={t} />
            <ModernHumanPuppet x={820} y={1460} scale={1.45} role="executive" pose="point" facing="left" t={t} phase={1.2} />
          </g>
        ) : sType === "phone_checkout" ? (
          <g>
            {/* App Dark-Pattern Trap: Cancel Button Shrinks while Subscribe & Pay Grows! */}
            <g transform={`translate(540, 1255) scale(${0.92 + pop * 0.08})`}>
              <rect x={-190} y={-310} width={380} height={620} rx={36} fill="#262230" stroke="#d4a44a" strokeWidth={8} />
              <rect x={-162} y={-265} width={324} height={515} rx={16} fill="#181520" stroke="#474157" strokeWidth={3} />
              <text x={0} y={-205} textAnchor="middle" fill="#e8cf95" fontSize={26} fontWeight="bold" letterSpacing={3}>
                APP DARK PATTERN
              </text>
              {(hasItems ? curScene.items!.slice(0, 3) : [["TRIAL", "$0"], ["AUTO-BILL", "HIDDEN"], ["TOTAL", "HIGHER"]]).map(
                (row, i) => (
                  <g key={i} transform={`translate(0, ${-130 + i * 92})`}>
                    <rect x={-136} y={-34} width={272} height={70} rx={10} fill={i === 1 ? "#7f2d2d" : "#2c2838"} stroke={i === 1 ? "#ef4444" : "#d4a44a"} strokeWidth={2.5} />
                    <text x={-118} y={8} fill="#f8f4e8" fontSize={23} fontWeight="bold">{String(row[0] || "").toUpperCase().slice(0, 12)}</text>
                    <text x={118} y={8} textAnchor="end" fill={i === 1 ? "#fca5a5" : "#6ee7d8"} fontSize={26} fontWeight="bold">{String(row[1] || "").slice(0, 10)}</text>
                  </g>
                )
              )}
              {/* Growing Pay/Subscribe Button */}
              <g transform={`translate(0, 145) scale(${payScale})`}>
                <rect x={-125} y={-28} width={250} height={56} rx={12} fill="#16a34a" stroke="#dcfce7" strokeWidth={3} />
                <text x={0} y={9} textAnchor="middle" fill="#ffffff" fontSize={24} fontWeight="bold">SUBSCRIBE & PAY</text>
              </g>
              {/* Shrinking Cancel Button */}
              <g transform={`translate(0, 212) scale(${cancelScale})`}>
                <rect x={-95} y={-18} width={190} height={36} rx={8} fill="#334155" stroke="#64748b" strokeWidth={2} />
                <text x={0} y={6} textAnchor="middle" fill="#cbd5e1" fontSize={18}>cancel</text>
              </g>
            </g>
            <ModernHumanPuppet x={165} y={1500} scale={1.3} role="consumer" pose="shock" facing="right" t={t} />
          </g>
        ) : sType === "receipt_reveal" ? (
          <g>
            {/* Unfolding Long Paper Receipt + Slamming Red Warning Stamp! */}
            <g transform="translate(540, 960)">
              <rect x={-230} y={0} width={460} height={unfoldHeight} rx={14} fill="#f4ecd8" stroke="#2c241d" strokeWidth={6} />
              <rect x={-230} y={0} width={460} height={86} rx={10} fill="#2b2634" stroke="#2c241d" strokeWidth={5} />
              <text x={0} y={56} textAnchor="middle" fill="#e8cf95" fontSize={34} fontWeight="bold" letterSpacing={3} fontFamily="Georgia, serif">
                THE REAL BILL
              </text>
              {(hasItems ? curScene.items!.slice(0, 3) : [["BASE PRICE", "LOW"], ["EXTRA FEE", "HIDDEN"], ["YOU PAY", "MORE"]]).map(
                (row, i) => {
                  const rowY = 155 + i * 120;
                  if (unfoldHeight < rowY + 35) return null;
                  return (
                    <g key={i} transform={`translate(0, ${rowY})`}>
                      {i === 1 ? <rect x={-205} y={-48} width={410} height={86} rx={8} fill="#f8d7da" stroke="#b91c1c" strokeWidth={3} /> : null}
                      <text x={-185} y={8} fill={i === 1 ? "#991b1b" : "#26212c"} fontSize={32} fontWeight="bold">{String(row[0] || "").toUpperCase().slice(0, 14)}</text>
                      <text x={185} y={8} textAnchor="end" fill={i === 1 ? "#b91c1c" : "#1f1b24"} fontSize={38} fontWeight="bold" fontFamily="Georgia, serif">{String(row[1] || "").slice(0, 12)}</text>
                      <line x1={-190} y1={48} x2={190} y2={48} stroke="#cbbba0" strokeWidth={2.5} strokeDasharray="6 6" />
                    </g>
                  );
                }
              )}
              {/* Slamming Red Warning Stamp */}
              <g transform={`translate(75, 435) rotate(-14) scale(${interpolate(stampSlam, [0, 1], [2.2, 1])})`} opacity={stampSlam}>
                <rect x={-135} y={-36} width={270} height={72} rx={10} fill="none" stroke="#b91c1c" strokeWidth={7} />
                <text x={0} y={12} textAnchor="middle" fill="#b91c1c" fontSize={38} fontWeight="bold" letterSpacing={3}>HIDDEN TRAP</text>
              </g>
            </g>
          </g>
        ) : sType === "gate_slam_trap" ? (
          <g>
            <GoldenBankGate openProgress={interpolate(prog, [0, 0.42], [0.88, 0], { extrapolateRight: "clamp" })} label="LOCKED IN" />
            <ModernHumanPuppet x={540} y={1490} scale={1.45} role="consumer" pose="shock" t={t} />
          </g>
        ) : sType === "puppet_fall_curse" ? (
          <g>
            <FallingGoldCoins t={t} />
            <g transform="translate(540, 440) scale(0.45)">
              <GoldenBankGate openProgress={0} label="CLOSED" />
            </g>
            <ModernHumanPuppet x={310} y={1180 + prog * 280} scale={1.32} role="consumer" pose="falling" facing="right" t={t} />
            <ModernHumanPuppet x={770} y={1180 + prog * 280} scale={1.32} role="consumer" pose="falling" facing="left" t={t} phase={1.7} />
          </g>
        ) : sType === "cta_finale" ? (
          <g>
            {/* Seamless Loop Echo: Clever Shopper framed in the opening hero scale for smooth replay! */}
            <ModernHumanPuppet x={540} y={1450} scale={interpolate(prog, [0, 1], [1.75, 2.25])} role="clever_shopper" pose="point" t={t} />
            <g transform={`translate(540, 960) scale(${0.9 + pop * 0.1})`}>
              <rect x={-300} y={-70} width={600} height={110} rx={55} fill="#b83b32" stroke="#e8cf95" strokeWidth={5} />
              <text x={0} y={2} textAnchor="middle" fill="#faf6ed" fontSize={40} fontWeight="bold" letterSpacing={2.5} fontFamily="Georgia, serif">
                SUBSCRIBE • {brandTag || "@PanchamDocs"}
              </text>
              <rect x={-250} y={68} width={235} height={74} rx={16} fill="#2f6f5e" stroke="#e8cf95" strokeWidth={3.5} />
              <text x={-132} y={116} textAnchor="middle" fill="#faf6ed" fontSize={32} fontWeight="bold">COMMENT YES</text>
              <rect x={15} y={68} width={235} height={74} rx={16} fill="#312d3c" stroke="#e8cf95" strokeWidth={3.5} />
              <text x={132} y={116} textAnchor="middle" fill="#faf6ed" fontSize={32} fontWeight="bold">OR NO</text>
            </g>
          </g>
        ) : (
          <g>
            <ModernHumanPuppet x={540} y={1460} scale={1.85} role="clever_shopper" pose="hold_card" t={t} />
          </g>
        )}

        <rect x={0} y={0} width={1080} height={1920} fill="none" stroke="#120f17" strokeWidth={40} opacity={0.45} />
      </svg>

      {/* Editorial Serif Captions (No White Box) */}
      {activeCap ? (
        <div style={{ position: "absolute", top: 550, left: 60, right: 60, display: "flex", flexDirection: "column", alignItems: "center", gap: 14 }}>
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
          <div style={{ fontFamily: "Georgia, 'DejaVu Serif', serif", fontSize: 24, color: "rgba(232, 207, 149, 0.48)", letterSpacing: 1.5 }}>
            {brandTag || "@PanchamDocs"}
          </div>
        </div>
      ) : null}

      {t <= 2.2 && hookHeadline ? (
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
