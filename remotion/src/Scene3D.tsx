import React, { useMemo } from "react";
import { useVideoConfig, spring, interpolate } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import * as THREE from "three";

export interface SceneItem {
  visual: string;
  env?: string;
  camera?: string;
  items?: string[][];
  startSec?: number;
  endSec?: number;
}

function parseNumericValue(raw: string, fallback: number): number {
  const cleaned = String(raw || "").replace(/,/g, "");
  const m = cleaned.match(/-?\d+(\.\d+)?/);
  if (!m) return fallback;
  const val = Math.abs(parseFloat(m[0]));
  return Number.isFinite(val) && val > 0 ? val : fallback;
}

function formatMoneyText(raw: string): string {
  const s = String(raw || "").trim();
  if (!s) return "";
  if (/^[+-]?\d[\d,]*(?:\.\d+)?$/.test(s)) {
    const sign = s.startsWith("+") || s.startsWith("-") ? s[0] : "";
    const digits = sign ? s.slice(1) : s;
    return `${sign}$${digits}`;
  }
  return s;
}

function makeCanvasTexture(
  width: number,
  height: number,
  draw: (ctx: CanvasRenderingContext2D, w: number, h: number) => void
): THREE.CanvasTexture | null {
  if (typeof document === "undefined") return null;
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext("2d");
  if (!ctx) return null;
  draw(ctx, width, height);
  const tex = new THREE.CanvasTexture(canvas);
  tex.needsUpdate = true;
  return tex;
}

const Coin3D: React.FC<{ position: [number, number, number]; rotY: number; scale?: number }> = ({
  position,
  rotY,
  scale = 1,
}) => (
  <group position={position} rotation={[Math.PI / 2, rotY, 0]} scale={scale}>
    <mesh>
      <cylinderGeometry args={[0.72, 0.72, 0.16, 48]} />
      <meshStandardMaterial
        color="#fbbf24"
        emissive="#b45309"
        emissiveIntensity={0.38}
        metalness={0.55}
        roughness={0.24}
      />
    </mesh>
    <mesh position={[0, 0.09, 0]}>
      <torusGeometry args={[0.52, 0.055, 20, 48]} />
      <meshStandardMaterial
        color="#fef08a"
        emissive="#ca8a04"
        emissiveIntensity={0.42}
        metalness={0.6}
        roughness={0.2}
      />
    </mesh>
  </group>
);

const SceneObjects: React.FC<{
  visual: string;
  items: string[][];
  localFrame: number;
  fps: number;
}> = ({ visual, items, localFrame, fps }) => {
  const t = localFrame / fps;
  const pop = spring({ frame: localFrame, fps, config: { damping: 12, stiffness: 125 } });
  const stampSlam = spring({
    frame: Math.max(0, localFrame - 10),
    fps,
    config: { damping: 9, stiffness: 210 },
  });

  // Floating background 3D particles for studio depth
  const particles = useMemo(
    () =>
      Array.from({ length: 16 }, (_, i) => ({
        x: Math.sin(i * 1.9) * 3.6,
        y: Math.cos(i * 1.3) * 4.0,
        z: -2.6 - (i % 4) * 0.85,
        size: 0.08 + (i % 3) * 0.035,
      })),
    []
  );

  // Dynamic proportional bar heights from parsed scene items
  const barSpecs = useMemo(() => {
    const defaults = [
      { label: "LISTED", val: 19, color: "#38bdf8", emissive: "#0369a1" },
      { label: "FEE", val: 30, color: "#ef4444", emissive: "#991b1b" },
      { label: "TOTAL", val: 49, color: "#fbbf24", emissive: "#b45309" },
    ];
    if (!items || items.length < 2) {
      return [
        { x: -1.45, h: 1.35, color: defaults[0].color, emissive: defaults[0].emissive },
        { x: 0, h: 2.25, color: defaults[1].color, emissive: defaults[1].emissive },
        { x: 1.45, h: 3.35, color: defaults[2].color, emissive: defaults[2].emissive },
      ];
    }
    const vals = items.slice(0, 3).map((row, idx) => parseNumericValue(row[1] || "", defaults[idx % 3].val));
    const maxV = Math.max(...vals, 1);
    const palette = [
      { color: "#38bdf8", emissive: "#0369a1" },
      { color: "#ef4444", emissive: "#991b1b" },
      { color: "#fbbf24", emissive: "#b45309" },
    ];
    const xs = vals.length === 2 ? [-1.0, 1.0] : [-1.45, 0, 1.45];
    return vals.map((v, i) => ({
      x: xs[i],
      h: 0.8 + (v / maxV) * 2.65,
      color: palette[i % 3].color,
      emissive: palette[i % 3].emissive,
    }));
  }, [items]);

  // Real UI texture for 3D Phone Trap screen
  const phoneTexture = useMemo(() => {
    if (visual !== "phone_trap") return null;
    const row0 = items[0] ? `${items[0][0]} ${formatMoneyText(items[0][1])}` : "$299 DEAL!";
    const row1 = items[1] ? `${items[1][0]} ${formatMoneyText(items[1][1])}` : "AUTO-RENEW: ON";
    const row2 = items[2] ? `${items[2][0]} ${formatMoneyText(items[2][1])}` : "HIDDEN FEE +$99";
    return makeCanvasTexture(512, 960, (ctx, w, h) => {
      const grad = ctx.createLinearGradient(0, 0, 0, h);
      grad.addColorStop(0, "#0f172a");
      grad.addColorStop(1, "#1e293b");
      ctx.fillStyle = grad;
      ctx.fillRect(0, 0, w, h);

      // Status bar
      ctx.fillStyle = "#94a3b8";
      ctx.font = "bold 28px sans-serif";
      ctx.fillText("9:41", 34, 52);
      ctx.fillText("5G  100%", w - 165, 52);

      // App header
      ctx.fillStyle = "#f8fafc";
      ctx.font = "bold 40px sans-serif";
      ctx.textAlign = "center";
      ctx.fillText("CHECKOUT", w / 2, 130);

      // Deal banner (gold)
      ctx.fillStyle = "#f59e0b";
      ctx.fillRect(36, 175, w - 72, 135);
      ctx.fillStyle = "#111827";
      ctx.font = "900 44px sans-serif";
      ctx.fillText(row0.toUpperCase().slice(0, 18), w / 2, 258);

      // Sneaky toggle card (green)
      ctx.fillStyle = "#14532d";
      ctx.fillRect(36, 355, w - 72, 135);
      ctx.strokeStyle = "#22c55e";
      ctx.lineWidth = 6;
      ctx.strokeRect(36, 355, w - 72, 135);
      ctx.fillStyle = "#bbf7d0";
      ctx.font = "bold 34px sans-serif";
      ctx.fillText(row1.toUpperCase().slice(0, 20), w / 2, 434);

      // Red hidden trap alert box
      ctx.fillStyle = "#7f1d1d";
      ctx.fillRect(36, 535, w - 72, 155);
      ctx.strokeStyle = "#ef4444";
      ctx.lineWidth = 8;
      ctx.strokeRect(36, 535, w - 72, 155);
      ctx.fillStyle = "#fecaca";
      ctx.font = "900 38px sans-serif";
      ctx.fillText("FINE PRINT TRAP", w / 2, 598);
      ctx.fillStyle = "#ffffff";
      ctx.font = "900 40px sans-serif";
      ctx.fillText(row2.toUpperCase().slice(0, 20), w / 2, 656);

      // Big fake CTA button
      ctx.fillStyle = "#22c55e";
      ctx.fillRect(60, 760, w - 120, 110);
      ctx.fillStyle = "#052e16";
      ctx.font = "900 42px sans-serif";
      ctx.fillText("AGREE & PAY", w / 2, 830);
    });
  }, [visual, items]);

  // Real printed text texture for 3D Receipt or Contract Stamp
  const docTexture = useMemo(() => {
    if (visual !== "fee_receipt" && visual !== "contract_stamp") return null;
    const isContract = visual === "contract_stamp";
    const rows =
      items && items.length > 0
        ? items.slice(0, 3)
        : isContract
          ? [
              ["CLAUSE 14.B", "AUTO-BILL"],
              ["CANCEL FEE", "$149"],
              ["LOCK-IN", "24 MONTHS"],
            ]
          : [
              ["LISTED PRICE", "$19"],
              ["SERVICE FEE", "+$11"],
              ["FINAL TOTAL", "$30"],
            ];
    return makeCanvasTexture(512, 720, (ctx, w, h) => {
      ctx.fillStyle = "#faf7f0";
      ctx.fillRect(0, 0, w, h);

      // Top header bar
      ctx.fillStyle = isContract ? "#1e293b" : "#0f172a";
      ctx.fillRect(0, 0, w, 108);
      ctx.fillStyle = "#f8fafc";
      ctx.font = "900 38px sans-serif";
      ctx.textAlign = "center";
      ctx.fillText(isContract ? "TERMS & FINE PRINT" : "OFFICIAL RECEIPT", w / 2, 68);

      // Line items
      let y = 185;
      rows.forEach((r, i) => {
        const highlight = i === 1;
        if (highlight) {
          ctx.fillStyle = "#fee2e2";
          ctx.fillRect(26, y - 50, w - 52, 78);
        }
        ctx.textAlign = "left";
        ctx.fillStyle = highlight ? "#b91c1c" : "#1c1917";
        ctx.font = "bold 32px sans-serif";
        ctx.fillText(String(r[0] || "").toUpperCase().slice(0, 15), 42, y);

        ctx.textAlign = "right";
        ctx.fillStyle = highlight ? "#dc2626" : "#0f172a";
        ctx.font = "900 36px sans-serif";
        ctx.fillText(formatMoneyText(String(r[1] || "")).slice(0, 12), w - 42, y);

        ctx.strokeStyle = "#d6d3d1";
        ctx.lineWidth = 3;
        ctx.beginPath();
        ctx.moveTo(36, y + 28);
        ctx.lineTo(w - 36, y + 28);
        ctx.stroke();
        y += 118;
      });

      // Tiny fine print lines at bottom
      ctx.fillStyle = "#78716c";
      for (let line = 0; line < 4; line++) {
        ctx.fillRect(42, 550 + line * 28, w - 84 - (line % 2) * 70, 10);
      }
    });
  }, [visual, items]);

  return (
    <>
      {/* V10 Cinema Studio 3-Point + Hemisphere Rim Lighting (Zero Crushed Blacks!) */}
      <ambientLight intensity={1.15} color="#f8fafc" />
      <hemisphereLight args={["#e0f2fe", "#334155", 0.95]} />
      <directionalLight position={[4, 7, 6]} intensity={2.4} color="#fffbeb" />
      <pointLight position={[-5, 3, -2]} intensity={2.2} color="#38bdf8" />
      <pointLight position={[5, -2, 3]} intensity={1.65} color="#fbbf24" />
      <pointLight position={[0, 4, -4]} intensity={1.5} color="#f43f5e" />

      {/* Background Depth Particles */}
      {particles.map((p, idx) => (
        <mesh key={idx} position={[p.x, p.y + Math.sin(t * 1.4 + idx) * 0.25, p.z]}>
          <octahedronGeometry args={[p.size, 0]} />
          <meshStandardMaterial
            color={idx % 2 === 0 ? "#fbbf24" : "#38bdf8"}
            emissive={idx % 2 === 0 ? "#92400e" : "#0369a1"}
            emissiveIntensity={0.45}
            roughness={0.28}
          />
        </mesh>
      ))}

      {visual === "dynamic_bars" ? (
        <group position={[0, -0.55, 0]} rotation={[0.14, Math.sin(t * 0.9) * 0.22, 0]}>
          {barSpecs.map((b, i) => {
            const curH = Math.max(0.12, b.h * pop);
            return (
              <group key={i} position={[b.x, 0, 0]}>
                <mesh position={[0, curH / 2 - 1.25, 0]}>
                  <boxGeometry args={[0.92, curH, 0.92]} />
                  <meshStandardMaterial
                    color={b.color}
                    emissive={b.emissive}
                    emissiveIntensity={0.32}
                    metalness={0.3}
                    roughness={0.25}
                  />
                </mesh>
                {/* Glowing Top Cap */}
                <mesh position={[0, curH - 1.21, 0]}>
                  <boxGeometry args={[0.98, 0.09, 0.98]} />
                  <meshStandardMaterial color="#fef08a" emissive="#f59e0b" emissiveIntensity={0.5} />
                </mesh>
              </group>
            );
          })}
          <mesh position={[0, -1.34, 0]}>
            <boxGeometry args={[4.7, 0.18, 1.85]} />
            <meshStandardMaterial color="#475569" emissive="#1e293b" emissiveIntensity={0.3} metalness={0.45} roughness={0.35} />
          </mesh>
        </group>
      ) : visual === "fee_receipt" ? (
        <group scale={pop} rotation={[0.08, Math.sin(t * 1.1) * 0.24, -0.04]}>
          {/* Crisp 3D Thermal Receipt Slab */}
          <mesh>
            <boxGeometry args={[2.25, 3.15, 0.12]} />
            <meshStandardMaterial color="#e7e5e4" roughness={0.4} metalness={0.1} />
          </mesh>
          <mesh position={[0, 0, 0.068]}>
            <planeGeometry args={[2.16, 3.04]} />
            <meshBasicMaterial map={docTexture || undefined} color="#ffffff" />
          </mesh>
          {/* Floating Red Cost Ring */}
          <mesh position={[1.05, 1.1, 0.35]} rotation={[0.3, t * 2.2, 0]}>
            <torusGeometry args={[0.38, 0.08, 20, 48]} />
            <meshStandardMaterial color="#ef4444" emissive="#b91c1c" emissiveIntensity={0.55} />
          </mesh>
        </group>
      ) : visual === "contract_stamp" ? (
        <group scale={pop} rotation={[0.1, Math.sin(t * 0.85) * 0.18, 0]}>
          {/* 3D Fine-Print Contract Page */}
          <mesh>
            <boxGeometry args={[2.35, 3.2, 0.14]} />
            <meshStandardMaterial color="#cbd5e1" roughness={0.35} />
          </mesh>
          <mesh position={[0, 0, 0.078]}>
            <planeGeometry args={[2.24, 3.08]} />
            <meshBasicMaterial map={docTexture || undefined} color="#ffffff" />
          </mesh>
          {/* Animated 3D Red Rubber Stamp Slamming Down */}
          <group
            position={[0.25, -0.35, interpolate(stampSlam, [0, 1], [1.9, 0.24])]}
            rotation={[0, 0, -0.26]}
          >
            <mesh>
              <boxGeometry args={[1.65, 0.56, 0.18]} />
              <meshStandardMaterial color="#dc2626" emissive="#991b1b" emissiveIntensity={0.55} roughness={0.3} />
            </mesh>
            <mesh position={[0, 0, 0.24]} rotation={[Math.PI / 2, 0, 0]}>
              <cylinderGeometry args={[0.18, 0.26, 0.38, 32]} />
              <meshStandardMaterial color="#451a03" emissive="#78350f" emissiveIntensity={0.25} roughness={0.35} />
            </mesh>
          </group>
        </group>
      ) : visual === "money_drain" ? (
        <group scale={pop}>
          {/* Brightly Lit Brushed-Steel 3D Vault + Gleaming Gold Dial + Orbiting Gold Coins */}
          <mesh position={[1.1, -0.15, 0]} rotation={[0.14, -0.36 + Math.sin(t) * 0.12, 0]}>
            <boxGeometry args={[1.95, 2.25, 1.45]} />
            <meshStandardMaterial
              color="#64748b"
              emissive="#1e293b"
              emissiveIntensity={0.38}
              metalness={0.52}
              roughness={0.28}
            />
          </mesh>
          <mesh position={[0.4, -0.15, 0.78]} rotation={[0, 0, t * 1.6]}>
            <torusGeometry args={[0.5, 0.095, 20, 48]} />
            <meshStandardMaterial
              color="#fbbf24"
              emissive="#b45309"
              emissiveIntensity={0.45}
              metalness={0.6}
              roughness={0.2}
            />
          </mesh>
          {[0, 1, 2, 3].map((i) => {
            const prog = (t * 0.78 + i * 0.25) % 1;
            const cx = -2.2 + prog * 3.1;
            const cy = Math.sin(prog * Math.PI) * 1.55 - 0.1;
            return <Coin3D key={i} position={[cx, cy, 0.55]} rotY={t * 4.2 + i} scale={0.6} />;
          })}
        </group>
      ) : visual === "digital_lock" ? (
        <group scale={pop} rotation={[0.12, Math.sin(t * 1.0) * 0.3, 0]}>
          {/* 3D Metallic Padlock Body */}
          <mesh position={[0, -0.45, 0]}>
            <boxGeometry args={[1.95, 1.65, 0.68]} />
            <meshStandardMaterial
              color="#ef4444"
              emissive="#991b1b"
              emissiveIntensity={0.38}
              metalness={0.45}
              roughness={0.25}
            />
          </mesh>
          {/* Steel Shackle */}
          <mesh position={[0, 0.55, 0]}>
            <torusGeometry args={[0.62, 0.15, 24, 48, Math.PI]} />
            <meshStandardMaterial
              color="#e2e8f0"
              emissive="#475569"
              emissiveIntensity={0.35}
              metalness={0.65}
              roughness={0.22}
            />
          </mesh>
          {/* Keyhole Glow */}
          <mesh position={[0, -0.42, 0.36]} rotation={[Math.PI / 2, 0, 0]}>
            <cylinderGeometry args={[0.2, 0.2, 0.06, 32]} />
            <meshStandardMaterial color="#fef08a" emissive="#f59e0b" emissiveIntensity={0.7} />
          </mesh>
          {/* Orbiting Control Ring */}
          <mesh rotation={[Math.PI / 2.5, t * 1.2, 0]}>
            <torusGeometry args={[1.95, 0.06, 20, 64]} />
            <meshStandardMaterial color="#38bdf8" emissive="#0284c7" emissiveIntensity={0.55} />
          </mesh>
        </group>
      ) : visual === "year_stack" ? (
        <group scale={pop} rotation={[0.22, t * 0.45, 0]}>
          {/* 3D Stacked Escalating Cost Plates (Year 1 -> Year 5) */}
          {[0, 1, 2, 3, 4].map((idx) => {
            const platePop = spring({
              frame: Math.max(0, localFrame - idx * 4),
              fps,
              config: { damping: 12, stiffness: 140 },
            });
            const yPos = -1.2 + idx * 0.58;
            const radius = 0.85 + idx * 0.16;
            const colors = ["#38bdf8", "#818cf8", "#f59e0b", "#f97316", "#ef4444"];
            return (
              <mesh key={idx} position={[0, yPos * platePop, 0]} scale={[platePop, 1, platePop]}>
                <cylinderGeometry args={[radius, radius, 0.34, 48]} />
                <meshStandardMaterial
                  color={colors[idx]}
                  emissive={colors[idx]}
                  emissiveIntensity={0.28}
                  metalness={0.4}
                  roughness={0.25}
                />
              </mesh>
            );
          })}
        </group>
      ) : visual === "real_brain" ? (
        <group scale={pop} rotation={[0.1, t * 0.65, 0]}>
          {/* Smooth High-Segment 3D Neural Core + Orbiting Trap Rings */}
          <mesh>
            <sphereGeometry args={[1.32, 48, 36]} />
            <meshStandardMaterial
              color="#ec4899"
              emissive="#9d174d"
              emissiveIntensity={0.45}
              metalness={0.32}
              roughness={0.26}
            />
          </mesh>
          <mesh rotation={[Math.PI / 3, t * 1.1, 0]}>
            <torusGeometry args={[2.02, 0.065, 24, 64]} />
            <meshStandardMaterial color="#fbbf24" emissive="#b45309" emissiveIntensity={0.5} metalness={0.6} roughness={0.2} />
          </mesh>
          <mesh rotation={[-Math.PI / 3, -t * 0.9, 0.5]}>
            <torusGeometry args={[2.28, 0.055, 24, 64]} />
            <meshStandardMaterial color="#38bdf8" emissive="#0369a1" emissiveIntensity={0.5} metalness={0.6} roughness={0.2} />
          </mesh>
        </group>
      ) : visual === "phone_trap" ? (
        <group scale={pop} rotation={[0.1, Math.sin(t * 1.15) * 0.3, -0.04]}>
          {/* Sleek Metallic 3D Smartphone Frame + REAL Canvas-Textured App UI Screen */}
          <mesh>
            <boxGeometry args={[2.0, 3.7, 0.24]} />
            <meshStandardMaterial color="#475569" emissive="#1e293b" emissiveIntensity={0.3} metalness={0.65} roughness={0.22} />
          </mesh>
          <mesh position={[0, 0, 0.128]}>
            <planeGeometry args={[1.82, 3.44]} />
            <meshBasicMaterial map={phoneTexture || undefined} color="#ffffff" />
          </mesh>
          {/* Pulsing Red Notification Orb */}
          <mesh position={[0.92, 1.55 + Math.sin(t * 6) * 0.1, 0.32]}>
            <sphereGeometry args={[0.28, 32, 24]} />
            <meshStandardMaterial color="#ef4444" emissive="#dc2626" emissiveIntensity={0.75} roughness={0.2} />
          </mesh>
        </group>
      ) : visual === "alarm_clock" ? (
        <group scale={pop} position={[Math.sin(t * 26) * 0.06, 0, 0]} rotation={[0.1, Math.sin(t) * 0.22, 0]}>
          <mesh rotation={[Math.PI / 2, 0, 0]}>
            <cylinderGeometry args={[1.55, 1.55, 0.55, 48]} />
            <meshStandardMaterial color="#ef4444" emissive="#991b1b" emissiveIntensity={0.38} metalness={0.45} roughness={0.25} />
          </mesh>
          <mesh position={[0, 0, 0.29]} rotation={[Math.PI / 2, 0, 0]}>
            <cylinderGeometry args={[1.34, 1.34, 0.05, 48]} />
            <meshStandardMaterial color="#fafaf9" emissive="#e7e5e4" emissiveIntensity={0.25} roughness={0.35} />
          </mesh>
          <group position={[0, 0, 0.36]} rotation={[0, 0, -t * 4.5]}>
            <mesh position={[0, 0.45, 0]}>
              <boxGeometry args={[0.12, 0.95, 0.08]} />
              <meshStandardMaterial color="#dc2626" emissive="#991b1b" emissiveIntensity={0.4} />
            </mesh>
          </group>
        </group>
      ) : visual === "hero_shield" ? (
        <group scale={pop} rotation={[0.1, Math.sin(t * 1.1) * 0.3, 0]}>
          <mesh>
            <octahedronGeometry args={[1.65, 1]} />
            <meshStandardMaterial color="#10b981" emissive="#047857" emissiveIntensity={0.45} metalness={0.5} roughness={0.2} />
          </mesh>
          <mesh rotation={[Math.PI / 2, 0, t * 1.5]}>
            <torusGeometry args={[2.15, 0.075, 24, 64]} />
            <meshStandardMaterial color="#fbbf24" emissive="#b45309" emissiveIntensity={0.5} metalness={0.6} roughness={0.18} />
          </mesh>
        </group>
      ) : visual === "cta_finale" ? (
        <group scale={pop} rotation={[0.08, Math.sin(t * 1.4) * 0.25, 0]}>
          {/* 3D Glowing Red YouTube Play Plaque */}
          <mesh position={[0, 0.35, 0]}>
            <boxGeometry args={[2.6, 1.75, 0.42]} />
            <meshStandardMaterial
              color="#ef4444"
              emissive="#b91c1c"
              emissiveIntensity={0.55}
              metalness={0.35}
              roughness={0.2}
            />
          </mesh>
          {/* Crisp White 3D Play Triangle */}
          <mesh position={[0.08, 0.35, 0.26]} rotation={[0, 0, -Math.PI / 2]}>
            <coneGeometry args={[0.52, 0.85, 3]} />
            <meshStandardMaterial color="#ffffff" emissive="#e2e8f0" emissiveIntensity={0.4} roughness={0.2} />
          </mesh>
          {/* Orbiting Gold Halo */}
          <mesh position={[0, 0.35, 0]} rotation={[Math.PI / 2.4, t * 1.4, 0]}>
            <torusGeometry args={[2.1, 0.07, 24, 64]} />
            <meshStandardMaterial color="#fbbf24" emissive="#d97706" emissiveIntensity={0.55} />
          </mesh>
        </group>
      ) : (
        <group scale={pop}>
          {/* Default Hero: Giant Gleaming 3D Gold Coin + Orbiting Cyan Ring */}
          <Coin3D position={[0, Math.sin(t * 2.5) * 0.2, 0]} rotY={t * 1.9} scale={1.95} />
          <mesh rotation={[0.6, t * 0.9, 0.3]}>
            <torusGeometry args={[2.15, 0.065, 24, 64]} />
            <meshStandardMaterial color="#38bdf8" emissive="#0284c7" emissiveIntensity={0.55} metalness={0.55} roughness={0.2} />
          </mesh>
        </group>
      )}
    </>
  );
};

export const Scene3D: React.FC<{ scene: SceneItem; localFrame: number }> = ({ scene, localFrame }) => {
  const { width, height, fps } = useVideoConfig();
  const camMode = scene.camera || "zoom_in";
  const camZ =
    camMode === "zoom_out"
      ? interpolate(localFrame, [0, 120], [5.4, 6.5], { extrapolateRight: "clamp" })
      : interpolate(localFrame, [0, 120], [6.4, 5.45], { extrapolateRight: "clamp" });
  const camX =
    camMode === "pan_right"
      ? interpolate(localFrame, [0, 120], [-0.45, 0.45], { extrapolateRight: "clamp" })
      : camMode === "pan_left"
        ? interpolate(localFrame, [0, 120], [0.45, -0.45], { extrapolateRight: "clamp" })
        : 0;

  return (
    <ThreeCanvas
      width={width}
      height={height}
      camera={{ position: [camX, 0.28, camZ], fov: 45 }}
      style={{ position: "absolute", top: 0, left: 0 }}
    >
      {/* Lightweight grounded studio floor disc for 3D depth on CPU swangle */}
      <mesh position={[0, -2.15, -0.4]} rotation={[-Math.PI / 2, 0, 0]}>
        <circleGeometry args={[3.4, 48]} />
        <meshStandardMaterial color="#0f172a" emissive="#1e293b" emissiveIntensity={0.22} metalness={0.35} roughness={0.65} />
      </mesh>
      <SceneObjects
        visual={scene.visual}
        items={scene.items || []}
        localFrame={localFrame}
        fps={fps}
      />
    </ThreeCanvas>
  );
};
