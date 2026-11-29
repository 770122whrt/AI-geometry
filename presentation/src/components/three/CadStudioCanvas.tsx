import React, { Suspense, useMemo } from 'react';
import { Canvas } from '@react-three/fiber';
import { OrbitControls, Grid, Edges, useGLTF } from '@react-three/drei';
import * as THREE from 'three';
import { assetUrl } from '../../utils/assetUrl';

export interface ExtractedMeshPart {
  name: string;
  geometry: THREE.BufferGeometry;
  center: [number, number, number];
  box: THREE.Box3;
}

export function useExtractedGlbParts(url: string): ExtractedMeshPart[] {
  const gltf = useGLTF(assetUrl(url));
  return useMemo(() => {
    const parts: ExtractedMeshPart[] = [];
    gltf.scene.updateMatrixWorld(true);
    gltf.scene.traverse((obj) => {
      if ((obj as THREE.Mesh).isMesh) {
        const mesh = obj as THREE.Mesh;
        const geom = mesh.geometry.clone();
        geom.applyMatrix4(mesh.matrixWorld);
        geom.computeVertexNormals();
        geom.computeBoundingBox();
        const box = geom.boundingBox ? geom.boundingBox.clone() : new THREE.Box3();
        const c = new THREE.Vector3();
        box.getCenter(c);
        parts.push({
          name: mesh.name || obj.parent?.name || `part_${parts.length}`,
          geometry: geom,
          center: [c.x, c.y, c.z],
          box,
        });
      }
    });
    return parts;
  }, [gltf]);
}

interface CadStudioCanvasProps {
  cameraPosition?: [number, number, number];
  target?: [number, number, number];
  fov?: number;
  gridY?: number;
  autoRotate?: boolean;
  children: React.ReactNode;
}

export const CadStudioCanvas: React.FC<CadStudioCanvasProps> = ({
  cameraPosition = [5.5, 4.8, 5.5],
  target = [0, 0.8, 0],
  fov = 36,
  gridY = -0.01,
  autoRotate = false,
  children,
}) => {
  return (
    <Canvas
      shadows
      dpr={[1, 2]}
      resize={{ offsetSize: true }}
      style={{ width: '100%', height: '100%' }}
      camera={{ position: cameraPosition, fov, near: 0.05, far: 120 }}
      gl={{ antialias: true, preserveDrawingBuffer: true }}
    >
      {/* Bright, High-Contrast Architectural CAD Studio Backdrop */}
      <color attach="background" args={['#EEF2FA']} />
      <fog attach="fog" args={['#EEF2FA', 22, 48]} />

      <ambientLight intensity={1.15} />
      <hemisphereLight args={['#FFFFFF', '#CBD5E1', 0.85]} />
      <directionalLight
        position={[10, 16, 9]}
        intensity={1.65}
        castShadow
        shadow-mapSize-width={1024}
        shadow-mapSize-height={1024}
      />
      <directionalLight position={[-9, 8, -7]} intensity={0.65} color="#DDD6FE" />

      <Grid
        position={[target[0], gridY, target[2]]}
        args={[28, 28]}
        cellSize={0.5}
        cellThickness={0.6}
        cellColor="#CBD5E1"
        sectionSize={2.0}
        sectionThickness={1.1}
        sectionColor="#94A3B8"
        fadeDistance={24}
        fadeStrength={1.2}
      />

      <Suspense fallback={null}>{children}</Suspense>

      <OrbitControls
        makeDefault
        target={target}
        enableDamping
        dampingFactor={0.08}
        autoRotate={autoRotate}
        autoRotateSpeed={0.65}
        maxPolarAngle={Math.PI * 0.48}
        minDistance={1.8}
        maxDistance={22}
      />
    </Canvas>
  );
};

interface CadPartMeshProps {
  geometry: THREE.BufferGeometry;
  color: string;
  opacity?: number;
  edgeColor?: string;
}

export const CadPartMesh: React.FC<CadPartMeshProps> = ({
  geometry,
  color,
  opacity = 1,
  edgeColor = '#1E1B4B',
}) => {
  const transparent = opacity < 0.99;
  return (
    <mesh geometry={geometry} castShadow receiveShadow>
      <meshStandardMaterial
        color={color}
        transparent={transparent}
        opacity={opacity}
        roughness={0.35}
        metalness={0.08}
        depthWrite={!transparent || opacity > 0.45}
      />
      <Edges threshold={18} color={edgeColor} />
    </mesh>
  );
};
