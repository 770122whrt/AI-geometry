import React, { Suspense, useLayoutEffect, useMemo } from 'react';
import { Canvas, useThree } from '@react-three/fiber';
import { Grid, useGLTF } from '@react-three/drei';
import * as THREE from 'three';
import { CadPartMesh, useExtractedGlbParts } from '../components/three/CadStudioCanvas';
import { ResolvedFrameState } from './timelineConfig';
import { VideoThemeTokens } from './videoTheme';
import { assetUrl } from '../utils/assetUrl';

const ALL_VIDEO_GLBS = [
  '/models/room_main.glb',
  '/models/t06_4_8m_square.glb',
  '/models/t06_6_0m_square.glb',
  '/models/t06_6_0m_circle.glb',
  '/models/t06_5_4m_circle.glb',
  '/models/t07_box_raised.glb',
  '/models/t07_sphere_cut.glb',
  '/models/rocket_launchpad_docked.glb',
  '/models/cleanroom_repaired.glb',
  '/models/workcell_docked.glb',
];
ALL_VIDEO_GLBS.forEach((u) => useGLTF.preload(assetUrl(u)));

const ROLE_COLORS: Record<string, { color: string; edge: string; opacity?: number }> = {
  p03: { color: '#CBD5E1', edge: '#475569' },
  p05: { color: '#F1F5F9', edge: '#64748B', opacity: 0.56 },
  p08: { color: '#F1F5F9', edge: '#64748B', opacity: 0.72 },
  p06: { color: '#F1F5F9', edge: '#64748B', opacity: 0.56 },
  p12: { color: '#7C3AED', edge: '#3B0764' },
  p02: { color: '#F59E0B', edge: '#78350F' },
  p16: { color: '#6366F1', edge: '#312E81' },
  p09: { color: '#6366F1', edge: '#312E81' },
  p04: { color: '#6366F1', edge: '#312E81' },
  p01: { color: '#0284C7', edge: '#0C4A6E' },
  p14: { color: '#38BDF8', edge: '#0284C7', opacity: 0.72 },
  p07: { color: '#EA580C', edge: '#7C2D12' },
  p10: { color: '#FB923C', edge: '#9A3412' },
  p15: { color: '#10B981', edge: '#064E3B' },
};

// Exact Endpoint-to-Endpoint 3D Measurement Beam (Zero Misalignment!)
const SegmentBeam: React.FC<{
  from: [number, number, number];
  to: [number, number, number];
  color: string;
  radius?: number;
}> = ({ from, to, color, radius = 0.032 }) => {
  const { mid, quat, len } = useMemo(() => {
    const a = new THREE.Vector3(...from);
    const b = new THREE.Vector3(...to);
    const diff = new THREE.Vector3().subVectors(b, a);
    const l = diff.length();
    const m = new THREE.Vector3().addVectors(a, b).multiplyScalar(0.5);
    const q = new THREE.Quaternion().setFromUnitVectors(
      new THREE.Vector3(0, 1, 0),
      diff.clone().normalize()
    );
    return { mid: [m.x, m.y, m.z] as [number, number, number], quat: q, len: l };
  }, [from[0], from[1], from[2], to[0], to[1], to[2]]);

  return (
    <group>
      <mesh position={mid} quaternion={quat}>
        <cylinderGeometry args={[radius, radius, len, 12]} />
        <meshBasicMaterial color={color} />
      </mesh>
      <mesh position={from}>
        <sphereGeometry args={[radius * 1.9, 12, 12]} />
        <meshBasicMaterial color={color} />
      </mesh>
      <mesh position={to}>
        <sphereGeometry args={[radius * 1.9, 12, 12]} />
        <meshBasicMaterial color={color} />
      </mesh>
    </group>
  );
};

const DeterministicCameraRig: React.FC<{
  pos: [number, number, number];
  lookAt: [number, number, number];
  fov?: number;
}> = ({ pos, lookAt, fov = 40 }) => {
  const { camera, gl, scene } = useThree();
  useLayoutEffect(() => {
    const cam = camera as THREE.PerspectiveCamera;
    cam.position.set(pos[0], pos[1], pos[2]);
    cam.fov = fov;
    cam.updateProjectionMatrix();
    cam.lookAt(lookAt[0], lookAt[1], lookAt[2]);
    cam.updateMatrixWorld();
    gl.render(scene, cam);
  }, [camera, gl, scene, pos[0], pos[1], pos[2], lookAt[0], lookAt[1], lookAt[2], fov]);
  return null;
};

const StandardRoomMeshes: React.FC<{
  revealRatio?: number;
  hideChair?: boolean;
  hideDoor?: boolean;
  ghostMode?: boolean;
}> = ({ revealRatio = 1, hideChair = false, hideDoor = false, ghostMode = false }) => {
  const parts = useExtractedGlbParts('/models/room_main.glb');
  return (
    <group>
      {parts.map((p, idx) => {
        const key = p.name.slice(0, 3);
        if (hideChair && key === 'p15') return null;
        if (hideDoor && (key === 'p12' || key === 'p02')) return null;
        if (ghostMode) {
          if (key !== 'p03' && key !== 'p05' && key !== 'p08' && key !== 'p15') return null;
          return (
            <CadPartMesh
              key={`ghost-${p.name}`}
              geometry={p.geometry}
              color="#BAE6FD"
              opacity={0.22}
              edgeColor="#0284C7"
            />
          );
        }
        const revealed = idx / Math.max(1, parts.length) <= revealRatio;
        const info = revealed
          ? ROLE_COLORS[key] ?? { color: '#94A3B8', edge: '#334155' }
          : { color: '#CBD5E1', edge: '#64748B', opacity: 0.45 };
        return (
          <CadPartMesh
            key={p.name}
            geometry={p.geometry}
            color={info.color}
            opacity={info.opacity ?? 1}
            edgeColor={info.edge}
          />
        );
      })}
    </group>
  );
};

// ============================================================================
// 12 Audited 3D Scenes
// ============================================================================

const IntroScene3D: React.FC<{ p: number }> = ({ p }) => {
  const angle = -0.4 + p * 0.8;
  const radius = 8.2;
  const cx = 7.0 + Math.sin(angle) * radius;
  const cz = Math.cos(angle) * radius;
  const reveal = THREE.MathUtils.smoothstep(p, 0.12, 0.72);

  return (
    <>
      <DeterministicCameraRig pos={[cx, 5.4, cz]} lookAt={[7.0, 1.2, 0.0]} fov={39} />
      <StandardRoomMeshes revealRatio={reveal} />
      <SegmentBeam from={[4.6, 0.05, 2.0]} to={[7.8, 0.05, 2.0]} color="#10B981" radius={0.04} />
      <SegmentBeam from={[4.6, 0.05, 2.0]} to={[4.6, 0.05, -1.2]} color="#0284C7" radius={0.04} />
      <SegmentBeam from={[4.6, 0.05, 2.0]} to={[4.6, 2.75, 2.0]} color="#7C3AED" radius={0.04} />
    </>
  );
};

// REBUILT Task 01: Exact Pivot [4.6, 0, 2.0], Both 0° Ghost & +90° Room Centered Overhead!
const Task01Scene3D: React.FC<{ p: number }> = ({ p }) => {
  const rotProgress = THREE.MathUtils.smoothstep(p, 0.30, 0.82);
  const rotRad = rotProgress * (Math.PI * 0.5); // +90° around +Y at [4.6, 0.0, 2.0]

  // Curved floor trajectory arc showing center moving from [7.0, 0, 0] -> [2.6, 0, -0.4] around [4.6, 0, 2.0]
  const arcPoints = useMemo(() => {
    const pts: [number, number, number][] = [];
    const r = Math.hypot(7.0 - 4.6, 0.0 - 2.0); // 3.124m
    const a0 = Math.atan2(0.0 - 2.0, 7.0 - 4.6); // initial angle in (x,z)
    const steps = 24;
    for (let i = 0; i <= steps; i++) {
      const th = a0 - (i / steps) * rotRad;
      pts.push([4.6 + r * Math.cos(th), 0.06, 2.0 + r * Math.sin(th)]);
    }
    return pts;
  }, [rotRad]);

  return (
    <>
      {/* High-angle isometric framing BOTH main [4.6..9.6] and rot90 [0.4..4.6] cleanly! */}
      <DeterministicCameraRig
        pos={[4.85, 12.3, 9.5]}
        lookAt={[4.85, 0.55, -0.35]}
        fov={42}
      />

      {/* 0° Initial Room Ghost Blueprint (Remains visible at original world coords to prove 90° motion!) */}
      {rotProgress > 0.03 && <StandardRoomMeshes ghostMode />}

      {/* Glowing Golden Vertical Pivot Axis at Front-Left Corner [4.6, 0.0, 2.0] */}
      <SegmentBeam from={[4.6, -0.1, 2.0]} to={[4.6, 3.6, 2.0]} color="#D97706" radius={0.055} />
      <mesh position={[4.6, 0.03, 2.0]} rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[0.26, 0.38, 32]} />
        <meshBasicMaterial color="#D97706" side={THREE.DoubleSide} />
      </mesh>

      {/* Dynamic Rotation Sweep Trail on World Floor */}
      {arcPoints.length > 1 &&
        arcPoints.slice(0, -1).map((pt, i) => (
          <SegmentBeam
            key={i}
            from={pt}
            to={arcPoints[i + 1]}
            color="#059669"
            radius={0.04}
          />
        ))}

      {/* Rotating Room Group (Exact Rigid Body Rotation Around [4.6, 0.0, 2.0]) */}
      <group position={[4.6, 0, 2.0]} rotation={[0, rotRad, 0]}>
        <group position={[-4.6, 0, -2.0]}>
          <StandardRoomMeshes />
          {/* Intrinsic (+u, +v) Axes Rotating Rigidly With Room */}
          <SegmentBeam from={[4.6, 0.06, 2.0]} to={[7.2, 0.06, 2.0]} color="#10B981" radius={0.04} />
          <SegmentBeam from={[4.6, 0.06, 2.0]} to={[4.6, 0.06, -0.6]} color="#0284C7" radius={0.04} />

          {/* Exact Endpoint-to-Endpoint Surface Distance Rays From Chair p15 [5.30, 0.50, 0.38] */}
          <SegmentBeam
            from={[5.30, 0.52, 0.38]}
            to={[5.05, 0.72, 1.25]}
            color="#7C3AED"
            radius={0.032}
          />
          <SegmentBeam
            from={[5.30, 0.52, 0.38]}
            to={[7.00, 1.45, -2.00]}
            color="#0284C7"
            radius={0.032}
          />
          <SegmentBeam
            from={[5.30, 0.52, 0.38]}
            to={[9.35, 1.62, -0.12]}
            color="#EA580C"
            radius={0.032}
          />
        </group>
      </group>
    </>
  );
};

const Task02Scene3D: React.FC<{ p: number }> = ({ p }) => {
  const dists = [0, 0.25, 0.75, 2.25, 2.75];
  const seg = p * (dists.length - 1);
  const i0 = Math.min(dists.length - 2, Math.floor(seg));
  const frac = THREE.MathUtils.smoothstep(seg - i0, 0.15, 0.85);
  const d = THREE.MathUtils.lerp(dists[i0], dists[i0 + 1], frac);

  return (
    <>
      <DeterministicCameraRig pos={[4.8, 3.6, 6.2]} lookAt={[1.1, 1.25, 0]} fov={38} />
      <mesh position={[0, 1.25, 0]}>
        <boxGeometry args={[2.5, 2.5, 2.5]} />
        <meshStandardMaterial color="#38BDF8" transparent opacity={0.28} />
      </mesh>
      <mesh position={[0, 1.25, 0]}>
        <boxGeometry args={[2.5, 2.5, 2.5]} />
        <meshBasicMaterial color="#0284C7" wireframe />
      </mesh>
      <SegmentBeam from={[0, 1.25, 0]} to={[3.6, 1.25, 0]} color="#D97706" radius={0.03} />
      <mesh position={[d, 1.25, 0]}>
        <sphereGeometry args={[1.0, 48, 32]} />
        <meshStandardMaterial
          color={d < 2.25 ? '#7C3AED' : '#10B981'}
          transparent
          opacity={0.84}
          roughness={0.25}
        />
      </mesh>
    </>
  );
};

const Task03Scene3D: React.FC<{ p: number }> = ({ p }) => {
  const showSphere = p >= 0.52;
  const sliceH = THREE.MathUtils.lerp(
    0.05,
    0.1747,
    THREE.MathUtils.smoothstep((p - 0.52) / 0.48, 0, 1)
  );

  if (!showSphere) {
    return (
      <>
        <DeterministicCameraRig pos={[7.0, 7.8, 4.8]} lookAt={[7.0, 0.4, 0.0]} fov={40} />
        <StandardRoomMeshes />
        {/* 19.20 m² Floor Slab */}
        <mesh position={[7.0, 0.025, 0.0]} rotation={[-Math.PI / 2, 0, 0]}>
          <planeGeometry args={[4.78, 3.98]} />
          <meshBasicMaterial color="#0EA5E9" transparent opacity={0.26} />
        </mesh>
        {/* Exact Chair p15 Union Footprint at [5.30, 0.04, 0.38] */}
        <mesh position={[5.30, 0.04, 0.38]} rotation={[-Math.PI / 2, 0, 0]}>
          <planeGeometry args={[0.48, 0.50]} />
          <meshBasicMaterial color="#F43F5E" />
        </mesh>
      </>
    );
  }

  const ringR = Math.sqrt(Math.max(0.02, 2 * 1.0 * sliceH - sliceH * sliceH));
  return (
    <>
      <DeterministicCameraRig pos={[3.6, 2.2, 3.8]} lookAt={[0, 1.0, 0]} fov={36} />
      <mesh position={[0, 1.0, 0]}>
        <sphereGeometry args={[1.0, 48, 32]} />
        <meshStandardMaterial color="#0284C7" transparent opacity={0.36} />
      </mesh>
      <mesh position={[0, sliceH, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <circleGeometry args={[ringR, 48]} />
        <meshBasicMaterial color="#059669" side={THREE.DoubleSide} />
      </mesh>
      <mesh position={[0, sliceH, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <planeGeometry args={[2.8, 2.8]} />
        <meshBasicMaterial color="#10B981" transparent opacity={0.22} side={THREE.DoubleSide} />
      </mesh>
    </>
  );
};

const Task04Scene3D: React.FC<{ p: number }> = ({ p }) => {
  const radius = p < 0.55 ? 1.0 : 1.2;
  return (
    <>
      <DeterministicCameraRig pos={[8.6, 7.0, 5.2]} lookAt={[6.6, 0.5, 0.1]} fov={40} />
      <StandardRoomMeshes />
      {/* Exact Doorway Threshold Center [4.60, 0.03, 1.05] (z ∈ [0.55, 1.55]) */}
      <SegmentBeam from={[4.60, 0.04, 0.55]} to={[4.60, 0.04, 1.55]} color="#E11D48" radius={0.04} />
      <mesh position={[4.60, 0.03, 1.05]} rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[radius - 0.045, radius, 48, 1, -Math.PI / 2, Math.PI]} />
        <meshBasicMaterial color="#E11D48" side={THREE.DoubleSide} />
      </mesh>
      <mesh position={[4.60, 0.02, 1.05]} rotation={[-Math.PI / 2, 0, 0]}>
        <circleGeometry args={[radius, 48, -Math.PI / 2, Math.PI]} />
        <meshBasicMaterial color="#F43F5E" transparent opacity={0.22} side={THREE.DoubleSide} />
      </mesh>
    </>
  );
};

const Task05Scene3D: React.FC<{ p: number }> = ({ p }) => {
  const parts = useExtractedGlbParts('/models/room_main.glb');
  const chairPart = parts.find((x) => x.name.startsWith('p15'));
  const repairK = THREE.MathUtils.smoothstep(p, 0.35, 0.82);

  return (
    <>
      <DeterministicCameraRig pos={[9.2, 6.6, 5.6]} lookAt={[6.3, 0.7, 0.0]} fov={40} />
      <StandardRoomMeshes hideChair />
      {/* 1.20m Narrow Room Right Wall Plane at x = 4.6 + 1.20 = 5.80 */}
      <mesh position={[5.80, 1.1, 0.0]}>
        <boxGeometry args={[0.06, 2.2, 3.9]} />
        <meshBasicMaterial color="#D97706" transparent opacity={0.32} />
      </mesh>
      {/* Bad B2 right-shifted ghost chair crashing through x = 5.80 narrow wall */}
      {chairPart && p > 0.25 && (
        <group position={[0.72, 0, 0]}>
          <CadPartMesh
            geometry={chairPart.geometry}
            color="#F43F5E"
            opacity={0.48}
            edgeColor="#9F1239"
          />
        </group>
      )}
      {/* LLM Adaptive Repair along +v (-Z) staying safely inside x < 5.80 */}
      {chairPart && (
        <group position={[0.05 * repairK, 0, -1.25 * repairK]}>
          <CadPartMesh
            geometry={chairPart.geometry}
            color={repairK > 0.7 ? '#10B981' : '#F59E0B'}
            edgeColor="#064E3B"
          />
        </group>
      )}
    </>
  );
};

const Task06Scene3D: React.FC<{ p: number }> = ({ p }) => {
  const stageIdx = Math.min(3, Math.floor(p * 4));
  const urls = [
    '/models/t06_4_8m_square.glb',
    '/models/t06_6_0m_square.glb',
    '/models/t06_6_0m_circle.glb',
    '/models/t06_5_4m_circle.glb',
  ];
  const widths = [4.8, 6.0, 6.0, 5.4];
  const winHalves = [0.7, 0.7, 0.79, 0.79];

  const m0 = useExtractedGlbParts(urls[0]);
  const m1 = useExtractedGlbParts(urls[1]);
  const m2 = useExtractedGlbParts(urls[2]);
  const m3 = useExtractedGlbParts(urls[3]);
  const activeParts = [m0, m1, m2, m3][stageIdx];

  const w = widths[stageIdx];
  const wh = winHalves[stageIdx];
  const winCenterX = 4.6 + 0.5 * w;
  const shiftX = 7.6 - winCenterX;
  const leftSpan = 0.5 * w - wh - 0.14;

  return (
    <>
      <DeterministicCameraRig pos={[7.6, 4.45, 8.8]} lookAt={[7.6, 1.35, -0.2]} fov={42} />
      <group position={[shiftX, 0, 0]}>
        {activeParts.map((part, idx) => {
          const key = part.name.slice(0, 3);
          const info = ROLE_COLORS[key] ?? { color: '#CBD5E1', edge: '#475569' };
          return (
            <CadPartMesh
              key={`${stageIdx}-${part.name}-${idx}`}
              geometry={part.geometry}
              color={info.color}
              opacity={info.opacity ?? 1}
              edgeColor={info.edge}
            />
          );
        })}
        <mesh position={[4.68 + leftSpan * 0.5, 1.6, -1.94]}>
          <boxGeometry args={[leftSpan, 0.06, 0.04]} />
          <meshBasicMaterial color="#10B981" />
        </mesh>
        <mesh position={[4.6 + w - 0.08 - leftSpan * 0.5, 1.6, -1.94]}>
          <boxGeometry args={[leftSpan, 0.06, 0.04]} />
          <meshBasicMaterial color="#10B981" />
        </mesh>
      </group>
    </>
  );
};

const Task07Scene3D: React.FC<{ p: number }> = ({ p }) => {
  const boxParts = useExtractedGlbParts('/models/t07_box_raised.glb');
  const sphParts = useExtractedGlbParts('/models/t07_sphere_cut.glb');
  const angle = -0.3 + p * 0.6;

  return (
    <>
      <DeterministicCameraRig
        pos={[-6.7 + Math.sin(angle) * 8.4, 3.6, Math.cos(angle) * 8.4]}
        lookAt={[-6.7, 1.35, 0]}
        fov={40}
      />
      {boxParts.map((pt, i) => (
        <CadPartMesh
          key={`b-${i}`}
          geometry={pt.geometry}
          color="#6366F1"
          edgeColor="#312E81"
          opacity={0.92}
        />
      ))}
      {sphParts.map((pt, i) => (
        <CadPartMesh
          key={`s-${i}`}
          geometry={pt.geometry}
          color="#0284C7"
          edgeColor="#075985"
          opacity={0.95}
        />
      ))}
      <mesh position={[-8.3, 0.5, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <planeGeometry args={[2.7, 2.7]} />
        <meshBasicMaterial color="#10B981" transparent opacity={0.3} side={THREE.DoubleSide} />
      </mesh>
    </>
  );
};

// Audited Task 08: Exact Hinge [4.60, 0, 1.53] & Exact State 2 Chair [5.15, 0.45, 1.05]!
const Task08Scene3D: React.FC<{ p: number }> = ({ p }) => {
  const parts = useExtractedGlbParts('/models/room_main.glb');
  const chairPart = parts.find((x) => x.name.startsWith('p15'));
  const deg = p * 90.0;
  const colliding = deg >= 20.9 && deg <= 77.1;

  // Closed (deg=0): leaf extends from hinge [4.60, 0, 1.53] toward -Z (along left wall).
  // Opening by `deg` into room (+X): direction vector = [sin(deg), 0, -cos(deg)].
  // In Three.js, local +X rotated by rotY around Y gives [cos(rotY), 0, -sin(rotY)].
  // Setting rotY = 90° - deg gives [sin(deg), 0, -cos(deg)] — 100% exact!
  const rotY = THREE.MathUtils.degToRad(90.0 - deg);

  return (
    <>
      <DeterministicCameraRig pos={[8.4, 6.4, 4.8]} lookAt={[5.3, 0.85, 0.9]} fov={39} />
      <StandardRoomMeshes hideChair hideDoor />
      {/* State 2 Chair moved from [5.30, 0.45, 0.38] to uv=[0.55, 0.95] => world [5.15, 0.45, 1.05] */}
      {chairPart && (
        <group position={[-0.15, 0, 0.67]}>
          <CadPartMesh
            geometry={chairPart.geometry}
            color={colliding ? '#F43F5E' : '#10B981'}
            edgeColor="#881337"
          />
        </group>
      )}
      {/* Far-Jamb Thickness Centerline Hinge Axis at [4.60, 0, 1.53] */}
      <SegmentBeam from={[4.60, 0.0, 1.53]} to={[4.60, 2.25, 1.53]} color="#D97706" radius={0.03} />
      {/* Door Leaf + Handle Sweeping 0° -> 90° */}
      <group position={[4.60, 0, 1.53]} rotation={[0, rotY, 0]}>
        <mesh position={[0.47, 1.02, 0]}>
          <boxGeometry args={[0.94, 2.03, 0.045]} />
          <meshStandardMaterial color={colliding ? '#E11D48' : '#7C3AED'} roughness={0.35} />
        </mesh>
        <mesh position={[0.84, 1.0, 0.05]}>
          <sphereGeometry args={[0.045, 16, 16]} />
          <meshBasicMaterial color="#F59E0B" />
        </mesh>
      </group>
      {/* Exact [21.0°, 77.1°] Overlap Sector on Floor */}
      <mesh position={[4.60, 0.03, 1.53]} rotation={[-Math.PI / 2, 0, 0]}>
        <circleGeometry
          args={[
            0.95,
            40,
            THREE.MathUtils.degToRad(90.0 - 77.1),
            THREE.MathUtils.degToRad(77.1 - 21.0),
          ]}
        />
        <meshBasicMaterial color="#F43F5E" transparent opacity={0.34} side={THREE.DoubleSide} />
      </mesh>
    </>
  );
};

const Task09Scene3D: React.FC<{ p: number }> = ({ p }) => {
  const angle = -0.28 + p * 0.56;
  return (
    <>
      <DeterministicCameraRig
        pos={[7.0 + Math.sin(angle) * 7.8, 5.1, Math.cos(angle) * 7.8]}
        lookAt={[7.0, 1.25, 0]}
        fov={40}
      />
      <StandardRoomMeshes revealRatio={THREE.MathUtils.smoothstep(p, 0.08, 0.72)} />
      {/* Window Piercing Ray at exact p01 [7.0, 1.6, -2.1] */}
      <SegmentBeam from={[7.0, 1.6, -0.9]} to={[7.0, 1.6, -3.1]} color="#0284C7" radius={0.04} />
      {/* Picture Blocked Ray at exact p07 [9.37, 1.65, -0.12] */}
      <SegmentBeam from={[8.3, 1.65, -0.12]} to={[9.38, 1.65, -0.12]} color="#EA580C" radius={0.04} />
      {p > 0.52 && (
        <mesh position={[6.9, 2.35, 0.7]}>
          <boxGeometry args={[0.58, 0.44, 0.06]} />
          <meshBasicMaterial color="#D97706" wireframe />
        </mesh>
      )}
    </>
  );
};

const Task10Scene3D: React.FC<{ p: number }> = ({ p }) => {
  const parts = useExtractedGlbParts('/models/rocket_launchpad_docked.glb');
  const sorted = useMemo(() => [...parts].sort((a, b) => b.center[1] - a.center[1]), [parts]);
  const rocketPart = sorted[0];
  const padPart = sorted[1] ?? sorted[0];

  const alignK = THREE.MathUtils.smoothstep(p, 0.08, 0.46);
  const descendK = THREE.MathUtils.smoothstep(p, 0.48, 0.88);

  const rx = 0.62 * (1 - alignK);
  const rz = -0.24 * (1 - alignK);
  const ry = 0.92 * (1 - descendK);
  const yaw = THREE.MathUtils.degToRad(-40.0 * (1 - alignK));
  const camAngle = -0.35 + p * 0.7;

  return (
    <>
      <DeterministicCameraRig
        pos={[Math.sin(camAngle) * 8.4, 4.3, Math.cos(camAngle) * 8.4]}
        lookAt={[0, 2.25, 0]}
        fov={40}
      />
      {padPart && (
        <CadPartMesh
          geometry={padPart.geometry}
          color="#BAE6FD"
          edgeColor="#0284C7"
          opacity={0.46}
        />
      )}
      {rocketPart && (
        <group position={[rx, ry, rz]} rotation={[0, yaw, 0]}>
          <CadPartMesh
            geometry={rocketPart.geometry}
            color={descendK > 0.95 ? '#10B981' : '#7C3AED'}
            edgeColor="#1E1B4B"
            opacity={0.96}
          />
        </group>
      )}
    </>
  );
};

const OutroScene3D: React.FC<{ p: number }> = ({ p }) => {
  const cleanParts = useExtractedGlbParts('/models/cleanroom_repaired.glb');
  const workParts = useExtractedGlbParts('/models/workcell_docked.glb');
  const showWorkcell = p >= 0.5;
  const a = -0.3 + (p % 0.5) * 1.2;

  if (!showWorkcell) {
    return (
      <>
        <DeterministicCameraRig
          pos={[3.2 + Math.sin(a) * 8.2, 5.8, -2.3 + Math.cos(a) * 8.2]}
          lookAt={[3.2, 1.2, -2.3]}
          fov={40}
        />
        {cleanParts.map((pt, i) => (
          <CadPartMesh
            key={`cl-${i}`}
            geometry={pt.geometry}
            color={i % 3 === 0 ? '#10B981' : i % 2 === 0 ? '#38BDF8' : '#CBD5E1'}
            edgeColor="#334155"
            opacity={0.88}
          />
        ))}
      </>
    );
  }

  return (
    <>
      <DeterministicCameraRig
        pos={[-1.1 + Math.sin(a) * 5.8, 3.8, 0.2 + Math.cos(a) * 5.8]}
        lookAt={[-1.1, 0.7, 0.2]}
        fov={38}
      />
      {workParts.map((pt, i) => (
        <CadPartMesh
          key={`wk-${i}`}
          geometry={pt.geometry}
          color={i === 0 ? '#10B981' : '#93C5FD'}
          edgeColor="#0284C7"
          opacity={i === 0 ? 0.94 : 0.52}
        />
      ))}
    </>
  );
};

export const Video3DViewport: React.FC<{
  state: ResolvedFrameState;
  theme: VideoThemeTokens;
}> = ({ state, theme }) => {
  const { chapter, localProgress: p } = state;

  const telemetryLabel = (() => {
    switch (chapter.sceneKind) {
      case 'intro':
        return p < 0.45
          ? '输入：无名三角网格（0 图层标签）'
          : '贴墙内生坐标 (+u, +v, +h) 已建立 ✓';
      case 't01': {
        const deg = (THREE.MathUtils.smoothstep(p, 0.30, 0.82) * 90).toFixed(1);
        return `绕前左角旋转 ${deg}° · 内部测距差 0.000m`;
      }
      case 't02':
        return '法向推球 5 位置 · 椅面接触 0.0121m²';
      case 't03':
        return p < 0.52
          ? '地板 19.20 − 椅并集 0.23 = 18.97m²'
          : '球截面 S = 1.00m² → 高度 h = 0.1747m';
      case 't04':
        return p < 0.55
          ? '标准阈值 1.0m → 实测 0.470m [违规]'
          : '口语改写 1200mm → 1.20m [4/4 全过]';
      case 't05':
        return p < 0.45
          ? '标准房右移→1.0700m | 1.2m窄房右移穿墙[FAIL]'
          : '1.2m窄房变体：沿纵深退避 → 门距 1.5036m ✓';
      case 't06': {
        const tags = [
          '状态 1/4：4.8m 标准方窗',
          '状态 2/4：6.0m 右扩联动',
          '状态 3/4：等面积圆窗 R=0.7899m',
          '状态 4/4：5.4m 缩回居中 u=2.70m',
        ];
        return tags[Math.min(3, Math.floor(p * 4))];
      }
      case 't07':
        return '长方体拉高 3.0m · 球底 0.5m 切平封口';
      case 't08': {
        const deg = (p * 90).toFixed(1);
        return `扫掠 ${deg}° · 首碰 20.9° · 重叠 [21°, 77.1°]`;
      }
      case 't09':
        return p < 0.55
          ? '开口取证：贯通=窗 | 实心阻挡=画'
          : '粘连网格切分 · 悬空框标 UNKNOWN';
      case 't10':
        return p < 0.48
          ? '阶段 1：偏航锁定 +40.0° · 平移 0.696m'
          : `阶段 2：下降 ${Math.min(47, Math.floor(((p - 0.48) / 0.42) * 47) + 1)}/47 步 · 0 穿插`;
      case 'outro':
        return p < 0.5
          ? '零改代码盲测 ①：封闭双门洁净室 ✓'
          : '零改代码盲测 ②：8 孔工装盲压装 ✓';
    }
  })();

  const gridCenter: [number, number] =
    chapter.sceneKind === 't01'
      ? [5.0, -0.2]
      : chapter.sceneKind === 't07'
      ? [-6.7, 0]
      : chapter.sceneKind === 't10' || chapter.sceneKind === 't02'
      ? [0, 0]
      : chapter.sceneKind === 'outro'
      ? [1.0, -1.0]
      : [7.0, 0];

  return (
    <div className="w-full h-full relative">
      {/* Ultra-Clear 24px Top Telemetry Pill */}
      <div className="absolute top-4 left-4 right-4 z-20 flex items-center justify-between gap-3 pointer-events-none">
        <div className="px-4 py-2 rounded-xl border-2 border-[#7030A0]/40 bg-white/96 text-[#0F172A] text-[23.5px] font-black shadow-md whitespace-nowrap truncate">
          {telemetryLabel}
        </div>

        <div className="px-3.5 py-2 rounded-xl border-2 border-emerald-500 bg-[#ECFDF5] text-[#047857] text-[19px] font-black whitespace-nowrap shrink-0 shadow-sm">
          100% 水密 ✓
        </div>
      </div>

      <Canvas
        dpr={1}
        frameloop="always"
        style={{ width: '100%', height: '100%' }}
        camera={{ position: [7, 5, 8], fov: 40, near: 0.05, far: 120 }}
        gl={{ antialias: true, preserveDrawingBuffer: true }}
      >
        <color attach="background" args={[theme.threeBg]} />
        <ambientLight intensity={1.22} />
        <hemisphereLight args={['#FFFFFF', '#CBD5E1', 0.85]} />
        <directionalLight position={[10, 16, 9]} intensity={1.65} />
        <directionalLight position={[-9, 8, -7]} intensity={0.7} color="#A78BFA" />

        <Grid
          position={[gridCenter[0], -0.02, gridCenter[1]]}
          args={[36, 36]}
          cellSize={0.5}
          cellThickness={0.75}
          cellColor={theme.threeGridCell}
          sectionSize={2.0}
          sectionThickness={1.3}
          sectionColor={theme.threeGridSection}
          fadeDistance={28}
          fadeStrength={1.2}
        />

        <Suspense fallback={null}>
          {chapter.sceneKind === 'intro' && <IntroScene3D p={p} />}
          {chapter.sceneKind === 't01' && <Task01Scene3D p={p} />}
          {chapter.sceneKind === 't02' && <Task02Scene3D p={p} />}
          {chapter.sceneKind === 't03' && <Task03Scene3D p={p} />}
          {chapter.sceneKind === 't04' && <Task04Scene3D p={p} />}
          {chapter.sceneKind === 't05' && <Task05Scene3D p={p} />}
          {chapter.sceneKind === 't06' && <Task06Scene3D p={p} />}
          {chapter.sceneKind === 't07' && <Task07Scene3D p={p} />}
          {chapter.sceneKind === 't08' && <Task08Scene3D p={p} />}
          {chapter.sceneKind === 't09' && <Task09Scene3D p={p} />}
          {chapter.sceneKind === 't10' && <Task10Scene3D p={p} />}
          {chapter.sceneKind === 'outro' && <OutroScene3D p={p} />}
        </Suspense>
      </Canvas>
    </div>
  );
};
