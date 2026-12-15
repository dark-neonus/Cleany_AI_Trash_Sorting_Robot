// 3D shots of the box (R1-R4 in the scripts), from public/box.glb exported by SolidCraft
// (docs/videos/build/renders/solidcraft/cleany_box_coloured.sc). Three.js inside Remotion, frame-exact.
import React, {useEffect, useMemo, useState} from 'react';
import {ThreeCanvas} from '@remotion/three';
import {AbsoluteFill, continueRender, delayRender, Easing, interpolate, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import * as THREE from 'three';
import {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js';
import {useThree} from '@react-three/fiber';
import {c} from './theme';

export type Shot = 'turntable' | 'exploded' | 'cutaway' | 'doors';
export type Box3DProps = {shot: Shot; highlight?: string[]; highlightEvery?: number; yaw0?: number; yawSpan?: number};

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;

// Part groups by node name (same as renders/solidcraft/groups.json)
const GROUPS: Record<string, (n: string) => boolean> = {
  arm: (n) => n.includes('SO101') || n.includes('Wrist_Camera_Mount') || n.includes('STS3215'),
  camera: (n) => n.includes('Logitech') || n.includes('Pin_camera') || n.includes('Ambient_Camera') || n.includes('Wrist_Camera_Mockup'),
  led: (n) => n.includes('LED_Lamp'),
  bins: (n) => n.includes('Trash_Bin'),
  doors: (n) => n.includes('Drop_Bin') || n.includes('Telo') || n.includes('Hriadel') || n.includes('Kole') || n.includes('Un'),
  panel: (n) => n.includes('Plane_540') || n.includes('Base_Plane') || n.includes('Bottom_Plane') || n.includes('Front_Plane') || n.includes('Bin_Side') || n.includes('Bin_Front'),
  frame: (n) => n.includes('PROFILE') || n.includes('Cube') || n.includes('Gusseted') || n.includes('Handle') || n.includes('Wheel') || n.includes('KM-CALIBRO') || n.includes('Wire_Hodler'),
  bottle: (n) => n.includes('water_bottle'),
};
const groupOf = (o: THREE.Object3D): string => {
  for (let p: THREE.Object3D | null = o; p; p = p.parent) {
    for (const [g, f] of Object.entries(GROUPS)) if (p.name && f(p.name)) return g;
  }
  return 'other';
};
const topPart = (o: THREE.Object3D): THREE.Object3D => {
  // the child of Main_Assembly1 that holds this mesh = one part for the exploded view
  let p = o;
  while (p.parent && !p.parent.name.startsWith('Main_Assembly')) p = p.parent; // GLTFLoader drops ':' from names
  return p;
};

/** Load the GLB once per render tab. */
const useBox = () => {
  const [scene, setScene] = useState<THREE.Group | null>(null);
  const [handle] = useState(() => delayRender('box.glb'));
  useEffect(() => {
    new GLTFLoader().load(
      staticFile('box.glb'),
      (g) => {
        setScene(g.scene);
        continueRender(handle);
      },
      undefined,
      (e) => {
        console.error(e);
        continueRender(handle);
      },
    );
  }, [handle]);
  return scene;
};

type Part = {obj: THREE.Object3D; base: THREE.Matrix4; dir: THREE.Vector3; order: number; group: string};

const Scene: React.FC<Box3DProps & {model: THREE.Group}> = ({model, shot, highlight = [], highlightEvery = 30, yaw0 = -1.75, yawSpan = 0.7}) => {
  const f = useCurrentFrame();
  const {durationInFrames: D, width: W, height: H} = useVideoConfig();
  const wide = W > H;

  const {parts, meshes, doors, center} = useMemo(() => {
    model.updateMatrixWorld(true);
    const box = new THREE.Box3().setFromObject(model);
    const center = box.getCenter(new THREE.Vector3());
    const tops = new Map<THREE.Object3D, Part>();
    const meshes: {m: THREE.Mesh; group: string; mat: THREE.MeshStandardMaterial}[] = [];
    model.traverse((o) => {
      if (!(o as THREE.Mesh).isMesh) return;
      const m = o as THREE.Mesh;
      const group = groupOf(m);
      const mat = (m.material as THREE.MeshStandardMaterial).clone();
      if (group === 'led') {
        mat.emissive = new THREE.Color('#E6F7FF');
        mat.emissiveIntensity = 2.2;
      }
      let funnel = false;
      for (let q: THREE.Object3D | null = m; q; q = q.parent) if (q.name.includes('Component5')) funnel = true;
      if (funnel) {
        mat.transparent = true;
        mat.opacity = 0.22;
        mat.color = new THREE.Color('#BFD9E8');
      }
      if (mat.transparent) {
        mat.depthWrite = false;
        mat.side = THREE.DoubleSide;
      }
      m.material = mat;
      m.castShadow = true;
      m.receiveShadow = true;
      meshes.push({m, group, mat});
      const t = topPart(m);
      if (t.parent && !tops.has(t)) {
        const wb = new THREE.Box3().setFromObject(t);
        const pc = wb.getCenter(new THREE.Vector3());
        const dir = pc.sub(center);
        dir.y *= 1.4;
        tops.set(t, {obj: t, base: t.matrix.clone(), dir, order: 0, group});
      }
    });
    // explode order: frame first, then panels, bins, doors, arm, cameras, led
    const rank: Record<string, number> = {frame: 0, panel: 1, bins: 2, doors: 3, arm: 4, camera: 5, led: 6, bottle: 7, other: 3};
    const parts = [...tops.values()].sort((a, b) => rank[a.group] - rank[b.group] || a.dir.length() - b.dir.length());
    parts.forEach((p, i) => (p.order = i / Math.max(1, parts.length - 1)));
    const doors: {obj: THREE.Object3D; base: THREE.Matrix4; pivot: THREE.Vector3; sign: number}[] = [];
    model.traverse((o) => {
      if (o.name.startsWith('Drop_Bin_Door')) {
        const wb = new THREE.Box3().setFromObject(o);
        const cc = wb.getCenter(new THREE.Vector3());
        // hinge = outer long edge, top of the door (world z of CAD = -world z of three)
        const outer = cc.z > center.z ? wb.max.z : wb.min.z;
        doors.push({obj: o, base: o.matrix.clone(), pivot: new THREE.Vector3(cc.x, wb.max.y, outer), sign: cc.z > center.z ? 1 : -1});
      }
    });
    return {parts, meshes, doors, center};
  }, [model]);

  // ---- exploded view: parts fly in from 1.8x their offset, staggered by group order ----
  for (const p of parts) {
    let k = 0;
    if (shot === 'exploded') {
      const t0 = p.order * D * 0.55;
      k = interpolate(f, [t0, t0 + D * 0.35], [1, 0], {...clamp, easing: Easing.inOut(Easing.cubic)});
    }
    p.obj.matrix.copy(p.base);
    if (k > 0) {
      // a world-space offset, expressed in the parent's frame
      const parentInv = new THREE.Matrix4().copy(p.obj.parent!.matrixWorld).invert();
      const o0 = new THREE.Vector3().applyMatrix4(parentInv);
      const d = p.dir.clone().multiplyScalar(k * 1.4).applyMatrix4(parentInv).sub(o0);
      p.obj.matrix.premultiply(new THREE.Matrix4().makeTranslation(d.x, d.y, d.z));
    }
    p.obj.matrix.decompose(p.obj.position, p.obj.quaternion, p.obj.scale);
  }

  // ---- doors open (R4) ----
  for (const d of doors) {
    d.obj.matrix.copy(d.base);
    if (shot === 'doors') {
      const a = interpolate(f, [D * 0.2, D * 0.45], [0, 1], {...clamp, easing: Easing.out(Easing.back(1.4))}) * (Math.PI / 2.2) * d.sign;
      const parentInv = new THREE.Matrix4().copy(d.obj.parent!.matrixWorld).invert();
      const pl = d.pivot.clone().applyMatrix4(parentInv);
      const axisW = new THREE.Vector3(1, 0, 0);
      const axisL = axisW.transformDirection(parentInv);
      const R = new THREE.Matrix4().makeTranslation(pl.x, pl.y, pl.z).multiply(new THREE.Matrix4().makeRotationAxis(axisL, a)).multiply(new THREE.Matrix4().makeTranslation(-pl.x, -pl.y, -pl.z));
      d.obj.matrix.premultiply(R);
    }
    d.obj.matrix.decompose(d.obj.position, d.obj.quaternion, d.obj.scale);
  }

  // ---- cut-away highlight: the named group glows cyan, the rest dims ----
  const active = shot === 'cutaway' && highlight.length ? highlight[Math.min(highlight.length - 1, Math.floor(f / highlightEvery))] : null;
  for (const {group, mat} of meshes) {
    if (group === 'led') continue;
    const on = active !== null && group === active;
    const pulse = on ? interpolate(f % highlightEvery, [0, 6, highlightEvery], [0, 1, 0.75], clamp) : 0;
    mat.emissive = new THREE.Color(c.cyan);
    mat.emissiveIntensity = pulse * 2.4;
  }

  // ---- camera: slow orbit, ease in-out ----
  const span = shot === 'turntable' ? yawSpan : shot === 'exploded' ? 0.9 : shot === 'doors' ? 0.25 : 0.35;
  const yaw = yaw0 + interpolate(f, [0, D], [0, span], {easing: Easing.inOut(Easing.sin)});
  const close = shot === 'doors';
  const k = wide ? 0.62 : 1;
  const dist = close ? interpolate(f, [0, D], [1.35, 1.15], clamp) : (shot === 'exploded' ? interpolate(f, [0, D], [4.4, 3.3], clamp) : shot === 'cutaway' ? 2.6 : 3.4) * k;
  // doors: centre of the trap doors (CAD x 329, z -80 mm), seen almost straight down through the glass roof
  const tgt = close ? new THREE.Vector3(0.329, -0.06, center.z) : new THREE.Vector3(center.x, center.y + (wide ? 0.12 : 0.05), center.z);
  const pitch = close ? 1.35 : 0.32;
  const cam = new THREE.Vector3(tgt.x + dist * Math.cos(pitch) * Math.cos(yaw), tgt.y + dist * Math.sin(pitch), tgt.z + dist * Math.cos(pitch) * Math.sin(yaw));

  const {camera} = useThree();
  camera.position.copy(cam);
  camera.lookAt(tgt);
  camera.updateMatrixWorld();

  return (
    <>
      <color attach="background" args={[c.bg0]} />
      <fog attach="fog" args={[c.bg0, 4, 9]} />
      <ambientLight intensity={0.35} color="#9FB8D0" />
      <hemisphereLight args={['#C8E4FF', '#05070A', 0.5]} />
      <directionalLight position={[2.5, 3.5, 2]} intensity={2.2} color="#EAF4FF" castShadow shadow-mapSize-width={2048} shadow-mapSize-height={2048} shadow-bias={-0.0004} shadow-normalBias={0.02} />
      <directionalLight position={[-3, 1.5, -2.5]} intensity={3.2} color={c.cyan} />
      <directionalLight position={[0.5, 0.5, -3]} intensity={1.2} color="#4C9BFF" />
      <primitive object={model} />
      {/* glossy dark floor just below the casters */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[center.x, -0.565, center.z]} receiveShadow>
        <planeGeometry args={[30, 30]} />
        <meshStandardMaterial color="#0A0E14" metalness={0.7} roughness={0.32} />
      </mesh>
    </>
  );
};

/** One 3D shot. Make the camera the default one so ThreeCanvas renders through it. */
export const Box3D: React.FC<Box3DProps> = (props) => {
  const {width, height} = useVideoConfig();
  const model = useBox();
  return (
    <AbsoluteFill style={{backgroundColor: c.bg0}}>
      <ThreeCanvas width={width} height={height} shadows gl={{antialias: true, toneMapping: THREE.ACESFilmicToneMapping, outputColorSpace: THREE.SRGBColorSpace}} camera={{fov: 30, near: 0.05, far: 50, position: [3, 1, 3]}}>
        {model && <Scene {...props} model={model} />}
      </ThreeCanvas>
      {/* vignette */}
      <AbsoluteFill style={{background: 'radial-gradient(ellipse at 50% 45%, transparent 45%, rgba(7,9,13,0.85) 100%)'}} />
    </AbsoluteFill>
  );
};

