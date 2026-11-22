import React, { useMemo } from "react";
import { useCurrentFrame, useVideoConfig, spring, interpolate } from "remotion";
import { ThreeCanvas } from "@remotion/three";

export interface SceneItem {
  visual: string;
  env?: string;
  camera?: string;
  items?: string[][];
}

const Coin3D: React.FC<{ position: [number, number, number]; rotY: number; scale?: number }> = ({
  position,
  rotY,
  scale = 1,
}) => (
  <group position={position} rotation={[Math.PI / 2, rotY, 0]} scale={scale}>
    <mesh>
      <cylinderGeometry args={[0.72, 0.72, 0.16, 36]} />
      <meshStandardMaterial color="#f59e0b" metalness={0.85} roughness={0.22} />
    </mesh>
    <mesh position={[0, 0.09, 0]}>
      <torusGeometry args={[0.52, 0.05, 16, 32]} />
      <meshStandardMaterial color="#fef08a" metalness={0.9} roughness={0.18} />
    </mesh>
  </group>
);

const SceneObjects: React.FC<{ visual: string; localFrame: number; fps: number }> = ({
  visual,
  localFrame,
  fps,
}) => {
  const t = localFrame / fps;
  const pop = spring({ frame: localFrame, fps, config: { damping: 12, stiffness: 120 } });

  // Floating background 3D particles for depth
  const particles = useMemo(
    () =>
      Array.from({ length: 14 }, (_, i) => ({
        x: Math.sin(i * 1.9) * 3.4,
        y: Math.cos(i * 1.3) * 3.8,
        z: -2.5 - (i % 4) * 0.9,
        size: 0.08 + (i % 3) * 0.04,
      })),
    []
  );

  return (
    <>
      <ambientLight intensity={0.65} />
      <directionalLight position={[4, 6, 6]} intensity={2.2} color="#fff7ed" />
      <pointLight position={[-4, -2, 4]} intensity={1.8} color="#38bdf8" />
      <pointLight position={[3, 2, -2]} intensity={1.5} color="#ef4444" />

      {particles.map((p, idx) => (
        <mesh key={idx} position={[p.x, p.y + Math.sin(t * 1.4 + idx) * 0.25, p.z]}>
          <octahedronGeometry args={[p.size, 0]} />
          <meshStandardMaterial color={idx % 2 === 0 ? "#f59e0b" : "#38bdf8"} emissive="#1e293b" roughness={0.3} />
        </mesh>
      ))}

      {visual === "dynamic_bars" || visual === "fee_receipt" ? (
        <group position={[0, -0.6, 0]} rotation={[0.14, Math.sin(t * 0.9) * 0.24, 0]}>
          {[
            { x: -1.45, h: 1.5, color: "#64748b" },
            { x: 0, h: 2.6, color: "#ef4444" },
            { x: 1.45, h: 3.3, color: "#f59e0b" },
          ].map((b, i) => {
            const curH = Math.max(0.1, b.h * pop);
            return (
              <mesh key={i} position={[b.x, curH / 2 - 1.1, 0]}>
                <boxGeometry args={[0.92, curH, 0.92]} />
                <meshStandardMaterial color={b.color} metalness={0.35} roughness={0.28} />
              </mesh>
            );
          })}
          <mesh position={[0, -1.18, 0]}>
            <boxGeometry args={[4.6, 0.16, 1.8]} />
            <meshStandardMaterial color="#1e293b" metalness={0.5} roughness={0.4} />
          </mesh>
        </group>
      ) : visual === "money_drain" ? (
        <group scale={pop}>
          {/* 3D Vault Cube + Orbiting Spinning Gold Coins */}
          <mesh position={[1.15, -0.2, 0]} rotation={[0.15, -0.4 + Math.sin(t) * 0.12, 0]}>
            <boxGeometry args={[1.9, 2.2, 1.4]} />
            <meshStandardMaterial color="#334155" metalness={0.75} roughness={0.25} />
          </mesh>
          <mesh position={[0.45, -0.2, 0.72]} rotation={[0, 0, t * 1.4]}>
            <torusGeometry args={[0.48, 0.09, 16, 32]} />
            <meshStandardMaterial color="#f59e0b" metalness={0.9} roughness={0.18} />
          </mesh>
          {[0, 1, 2, 3].map((i) => {
            const prog = (t * 0.75 + i * 0.25) % 1;
            const cx = -2.2 + prog * 3.1;
            const cy = Math.sin(prog * Math.PI) * 1.55 - 0.1;
            return <Coin3D key={i} position={[cx, cy, 0.5]} rotY={t * 4 + i} scale={0.58} />;
          })}
        </group>
      ) : visual === "real_brain" ? (
        <group scale={pop} rotation={[0.1, t * 0.65, 0]}>
          {/* 3D Glowing Neural Core + Orbiting Trap Rings */}
          <mesh>
            <icosahedronGeometry args={[1.35, 2]} />
            <meshStandardMaterial color="#ec4899" emissive="#831843" metalness={0.3} roughness={0.35} wireframe={false} />
          </mesh>
          <mesh rotation={[Math.PI / 3, t * 1.1, 0]}>
            <torusGeometry args={[2.05, 0.06, 16, 64]} />
            <meshStandardMaterial color="#f59e0b" emissive="#b45309" metalness={0.8} roughness={0.2} />
          </mesh>
          <mesh rotation={[-Math.PI / 3, -t * 0.9, 0.5]}>
            <torusGeometry args={[2.3, 0.05, 16, 64]} />
            <meshStandardMaterial color="#38bdf8" emissive="#0369a1" metalness={0.8} roughness={0.2} />
          </mesh>
        </group>
      ) : visual === "phone_trap" ? (
        <group scale={pop} rotation={[0.12, Math.sin(t * 1.2) * 0.35, -0.06]}>
          {/* Sleek 3D Smartphone Slab + Glowing Red Alert Sphere */}
          <mesh>
            <boxGeometry args={[1.9, 3.6, 0.24]} />
            <meshStandardMaterial color="#0f172a" metalness={0.8} roughness={0.2} />
          </mesh>
          <mesh position={[0, 0, 0.13]}>
            <boxGeometry args={[1.68, 3.3, 0.04]} />
            <meshStandardMaterial color="#1e293b" emissive="#0f172a" roughness={0.15} />
          </mesh>
          <mesh position={[0, 0.55 + Math.sin(t * 5) * 0.12, 0.35]}>
            <boxGeometry args={[1.35, 0.65, 0.12]} />
            <meshStandardMaterial color="#f59e0b" emissive="#92400e" metalness={0.4} roughness={0.25} />
          </mesh>
          <mesh position={[0, -0.45, 0.32]}>
            <boxGeometry args={[1.25, 0.52, 0.1]} />
            <meshStandardMaterial color="#22c55e" emissive="#14532d" roughness={0.3} />
          </mesh>
        </group>
      ) : visual === "alarm_clock" ? (
        <group scale={pop} position={[Math.sin(t * 28) * 0.08, 0, 0]} rotation={[0.1, Math.sin(t) * 0.22, 0]}>
          <mesh rotation={[Math.PI / 2, 0, 0]}>
            <cylinderGeometry args={[1.55, 1.55, 0.55, 40]} />
            <meshStandardMaterial color="#ef4444" metalness={0.55} roughness={0.25} />
          </mesh>
          <mesh position={[0, 0, 0.29]} rotation={[Math.PI / 2, 0, 0]}>
            <cylinderGeometry args={[1.32, 1.32, 0.05, 40]} />
            <meshStandardMaterial color="#fafaf9" roughness={0.4} />
          </mesh>
          {/* Spinning clock hand */}
          <group position={[0, 0, 0.36]} rotation={[0, 0, -t * 4.5]}>
            <mesh position={[0, 0.45, 0]}>
              <boxGeometry args={[0.12, 0.95, 0.08]} />
              <meshStandardMaterial color="#dc2626" />
            </mesh>
          </group>
        </group>
      ) : visual === "hero_shield" ? (
        <group scale={pop} rotation={[0.1, Math.sin(t * 1.1) * 0.3, 0]}>
          <mesh>
            <octahedronGeometry args={[1.65, 0]} />
            <meshStandardMaterial color="#10b981" emissive="#064e3b" metalness={0.65} roughness={0.2} />
          </mesh>
          <mesh rotation={[Math.PI / 2, 0, t * 1.5]}>
            <torusGeometry args={[2.15, 0.07, 16, 48]} />
            <meshStandardMaterial color="#f59e0b" metalness={0.9} roughness={0.15} />
          </mesh>
        </group>
      ) : (
        <group scale={pop}>
          {/* Default Hero: Giant Spinning 3D Gold Coin + Orbiting Accent Ring */}
          <Coin3D position={[0, Math.sin(t * 2.5) * 0.2, 0]} rotY={t * 1.9} scale={1.95} />
          <mesh rotation={[0.6, t * 0.9, 0.3]}>
            <torusGeometry args={[2.1, 0.06, 16, 64]} />
            <meshStandardMaterial color="#38bdf8" emissive="#0284c7" metalness={0.8} roughness={0.2} />
          </mesh>
        </group>
      )}
    </>
  );
};

export const Scene3D: React.FC<{ scene: SceneItem; localFrame: number }> = ({ scene, localFrame }) => {
  const { width, height, fps } = useVideoConfig();
  const camZ = interpolate(localFrame, [0, 120], [6.4, 5.5], { extrapolateRight: "clamp" });

  return (
    <ThreeCanvas
      width={width}
      height={height}
      camera={{ position: [0, 0.3, camZ], fov: 45 }}
      style={{ position: "absolute", top: 0, left: 0 }}
    >
      <SceneObjects visual={scene.visual} localFrame={localFrame} fps={fps} />
    </ThreeCanvas>
  );
};
