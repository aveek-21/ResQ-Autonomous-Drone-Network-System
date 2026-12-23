import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { OrbitControls, Line, Sky } from "@react-three/drei";
import * as THREE from "three";
import React from "react";
import { useViewStore } from "../store";
import type { Drone, Mission, WeatherState } from "../types";
import {
  CITY_BUILDINGS,
  ROOFTOP_LANDING_SITES,
  terrainElevation,
} from "../rooftopSites";

const FLOOD_WATER_LEVEL = 1.8;

function scenePosition(drone: Drone) {
  return new THREE.Vector3(
    drone.position.x,
    drone.position.z,
    -drone.position.y,
  );
}

function createTerrainTexture() {
  const canvas = document.createElement("canvas");
  canvas.width = 512;
  canvas.height = 512;
  const context = canvas.getContext("2d");
  if (!context) throw new Error("Unable to create the terrain texture.");

  context.fillStyle = "#536b43";
  context.fillRect(0, 0, canvas.width, canvas.height);
  let seed = 29417;
  const random = () => {
    seed = (seed * 1664525 + 1013904223) >>> 0;
    return seed / 4294967296;
  };
  const groundColors = ["#49613d", "#65764a", "#3e5739", "#7b7850", "#5a6c43"];
  for (let index = 0; index < 8000; index += 1) {
    context.globalAlpha = 0.12 + random() * 0.22;
    context.fillStyle = groundColors[Math.floor(random() * groundColors.length)];
    const size = 1 + random() * 6;
    context.beginPath();
    context.ellipse(
      random() * 512,
      random() * 512,
      size,
      size * (0.3 + random() * 0.7),
      random() * Math.PI,
      0,
      Math.PI * 2,
    );
    context.fill();
  }
  context.globalAlpha = 0.18;
  for (let index = 0; index < 420; index += 1) {
    const x = random() * 512;
    const y = random() * 512;
    context.strokeStyle = random() > 0.5 ? "#344d37" : "#b2a16a";
    context.lineWidth = 0.6 + random() * 1.2;
    context.beginPath();
    context.moveTo(x, y);
    context.lineTo(x + (random() - 0.5) * 14, y + random() * 8);
    context.stroke();
  }
  context.globalAlpha = 1;

  const texture = new THREE.CanvasTexture(canvas);
  texture.wrapS = THREE.RepeatWrapping;
  texture.wrapT = THREE.RepeatWrapping;
  texture.repeat.set(4, 4);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = 8;
  return texture;
}

function createEnvironmentTexture() {
  const canvas = document.createElement("canvas");
  canvas.width = 512;
  canvas.height = 256;
  const context = canvas.getContext("2d");
  if (!context) throw new Error("Unable to create the scene environment.");

  const sky = context.createLinearGradient(0, 0, 0, 256);
  sky.addColorStop(0, "#607d83");
  sky.addColorStop(0.42, "#b8c5b7");
  sky.addColorStop(0.58, "#d5c9a7");
  sky.addColorStop(1, "#394c40");
  context.fillStyle = sky;
  context.fillRect(0, 0, 512, 256);

  const sunGlow = context.createRadialGradient(372, 96, 2, 372, 96, 92);
  sunGlow.addColorStop(0, "rgba(255, 242, 207, 0.8)");
  sunGlow.addColorStop(0.2, "rgba(255, 229, 174, 0.28)");
  sunGlow.addColorStop(1, "rgba(255, 229, 174, 0)");
  context.fillStyle = sunGlow;
  context.fillRect(280, 4, 184, 184);

  const texture = new THREE.CanvasTexture(canvas);
  texture.mapping = THREE.EquirectangularReflectionMapping;
  texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
}

function ProceduralEnvironment() {
  const { scene } = useThree();
  const environment = React.useMemo(createEnvironmentTexture, []);

  React.useEffect(() => {
    const previousEnvironment = scene.environment;
    const previousIntensity = scene.environmentIntensity;
    scene.environment = environment;
    scene.environmentIntensity = 0.55;
    return () => {
      scene.environment = previousEnvironment;
      scene.environmentIntensity = previousIntensity;
      environment.dispose();
    };
  }, [environment, scene]);

  return null;
}

function Floodwater() {
  const mesh = React.useRef<THREE.Mesh>(null);
  const geometry = React.useMemo(
    () => new THREE.PlaneGeometry(180, 180, 72, 72),
    [],
  );

  React.useEffect(() => () => geometry.dispose(), [geometry]);

  useFrame(({ clock }) => {
    const position = geometry.attributes.position;
    const time = clock.elapsedTime;
    for (let index = 0; index < position.count; index += 1) {
      const x = position.getX(index);
      const z = position.getY(index);
      position.setZ(
        index,
        Math.sin(x * 0.28 + time * 0.9) * 0.09 +
          Math.sin(z * 0.4 - time * 0.7) * 0.06,
      );
    }
    position.needsUpdate = true;
    geometry.computeVertexNormals();
    if (mesh.current) {
      mesh.current.position.y = FLOOD_WATER_LEVEL + Math.sin(time * 0.45) * 0.025;
    }
  });

  return (
    <mesh
      ref={mesh}
      geometry={geometry}
      receiveShadow
      rotation={[-Math.PI / 2, 0, 0]}
      position={[50, FLOOD_WATER_LEVEL, -50]}
    >
      <meshPhysicalMaterial
        color="#536f69"
        transparent
        opacity={0.86}
        roughness={0.2}
        metalness={0.02}
        clearcoat={0.72}
        clearcoatRoughness={0.2}
        side={THREE.DoubleSide}
      />
    </mesh>
  );
}

function FloodedHouse({
  x,
  z,
  width,
  depth,
  height,
  rotation = 0,
}: {
  x: number;
  z: number;
  width: number;
  depth: number;
  height: number;
  rotation?: number;
}) {
  const roofAngle = 0.48;
  const roofPeak = 0.8 + height + 0.55;
  return (
    <group position={[x, terrainElevation(x, z), z]} rotation={[0, rotation, 0]}>
      {[[-1, -1], [1, -1], [-1, 1], [1, 1]].map(([sideX, sideZ], index) => (
        <mesh
          key={`stilts-${index}`}
          position={[sideX * (width / 2 - 0.25), 0.8, sideZ * (depth / 2 - 0.25)]}
          castShadow
        >
          <cylinderGeometry args={[0.12, 0.16, 1.6, 8]} />
          <meshStandardMaterial color="#554b3b" roughness={0.88} />
        </mesh>
      ))}
      <mesh position={[0, 0.8 + height / 2, 0]} castShadow receiveShadow>
        <boxGeometry args={[width, height, depth]} />
        <meshStandardMaterial color="#817965" roughness={0.94} />
      </mesh>
      {[-1, 1].map((side) => (
        <mesh
          key={`roof-${side}`}
          position={[side * width * 0.24, roofPeak - width * 0.12, 0]}
          rotation={[0, 0, -side * roofAngle]}
          castShadow
        >
          <boxGeometry args={[width * 0.57, 0.18, depth + 0.7]} />
          <meshStandardMaterial color="#4d4a43" roughness={0.86} metalness={0.08} />
        </mesh>
      ))}
      {[-1, 1].map((side) => (
        <group key={`window-${side}`} position={[side * width * 0.24, 0.8 + height * 0.58, -depth / 2 - 0.035]}>
          <mesh castShadow>
            <boxGeometry args={[0.95, 0.82, 0.09]} />
            <meshStandardMaterial color="#504b40" roughness={0.88} />
          </mesh>
          <mesh position={[0, 0, -0.055]}>
            <boxGeometry args={[0.7, 0.59, 0.035]} />
            <meshStandardMaterial
              color="#34545a"
              roughness={0.22}
              metalness={0.24}
              emissive="#132c31"
              emissiveIntensity={0.25}
            />
          </mesh>
        </group>
      ))}
      <mesh position={[0, 1.48, -depth / 2 - 0.045]} castShadow>
        <boxGeometry args={[0.78, 1.35, 0.1]} />
        <meshStandardMaterial color="#594b3b" roughness={0.82} />
      </mesh>
      <mesh position={[0, 0.8, 0]} receiveShadow>
        <boxGeometry args={[width + 0.7, 0.16, depth + 0.7]} />
        <meshStandardMaterial color="#9b896d" roughness={0.88} />
      </mesh>
    </group>
  );
}

function FloodTree({ x, z, height }: { x: number; z: number; height: number }) {
  const leafColor = ["#385c3b", "#456746", "#526d49", "#334f37"][
    Math.abs(Math.round(x * 3 + z)) % 4
  ];
  const canopy = React.useMemo(() => {
    const geometry = new THREE.SphereGeometry(1, 12, 8);
    const material = new THREE.MeshStandardMaterial({ color: "#ffffff", roughness: 0.96 });
    const mesh = new THREE.InstancedMesh(geometry, material, 28);
    const transform = new THREE.Object3D();
    const baseColor = new THREE.Color(leafColor);
    let seed = Math.abs(Math.round(x * 173 + z * 311)) || 1;
    const random = () => {
      seed = (seed * 1664525 + 1013904223) >>> 0;
      return seed / 4294967296;
    };

    for (let index = 0; index < 28; index += 1) {
      const angle = random() * Math.PI * 2;
      const spread = height * (0.08 + random() * 0.23);
      transform.position.set(
        Math.cos(angle) * spread,
        height * (0.78 + (random() - 0.5) * 0.3),
        Math.sin(angle) * spread,
      );
      const size = height * (0.1 + random() * 0.055);
      transform.scale.set(size * (0.9 + random() * 0.3), size * 0.76, size);
      transform.rotation.set(random() * 0.4, angle, random() * 0.4);
      transform.updateMatrix();
      mesh.setMatrixAt(index, transform.matrix);
      mesh.setColorAt(index, baseColor.clone().offsetHSL(0, 0, (random() - 0.5) * 0.14));
    }

    mesh.instanceMatrix.needsUpdate = true;
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    mesh.frustumCulled = false;
    return { geometry, material, mesh };
  }, [height, leafColor, x, z]);

  React.useEffect(() => () => {
    canopy.geometry.dispose();
    canopy.material.dispose();
  }, [canopy]);

  return (
    <group position={[x, terrainElevation(x, z), z]}>
      <mesh position={[0, height * 0.35, 0]} castShadow>
        <cylinderGeometry args={[0.16, 0.34, height * 0.72, 10]} />
        <meshStandardMaterial color="#493e32" roughness={0.96} />
      </mesh>
      {[-1, 1].map((side) => (
        <mesh
          key={`branch-${side}`}
          position={[side * height * 0.17, height * 0.55, 0]}
          rotation={[0, 0, side * 0.7]}
          castShadow
        >
          <cylinderGeometry args={[0.055, 0.11, height * 0.42, 7]} />
          <meshStandardMaterial color="#514536" roughness={0.95} />
        </mesh>
      ))}
      <primitive object={canopy.mesh} />
    </group>
  );
}

function RoadSurface({
  points,
  width,
  color,
}: {
  points: [number, number][];
  width: number;
  color: string;
}) {
  const geometry = React.useMemo(() => {
    const curve = new THREE.CatmullRomCurve3(
      points.map(([x, z]) => new THREE.Vector3(x, 0, z)),
    );
    const segments = 120;
    const vertices = new Float32Array((segments + 1) * 2 * 3);
    const indices: number[] = [];

    for (let index = 0; index <= segments; index += 1) {
      const progress = index / segments;
      const point = curve.getPointAt(progress);
      const tangent = curve.getTangentAt(progress);
      const side = new THREE.Vector3(-tangent.z, 0, tangent.x).normalize();
      for (let edge = 0; edge < 2; edge += 1) {
        const direction = edge === 0 ? 1 : -1;
        const x = point.x + side.x * width * 0.5 * direction;
        const z = point.z + side.z * width * 0.5 * direction;
        const vertex = (index * 2 + edge) * 3;
        vertices[vertex] = x;
        vertices[vertex + 1] = terrainElevation(x, z) + 0.06;
        vertices[vertex + 2] = z;
      }
      if (index < segments) {
        const base = index * 2;
        indices.push(base, base + 2, base + 1, base + 2, base + 3, base + 1);
      }
    }

    const roadGeometry = new THREE.BufferGeometry();
    roadGeometry.setAttribute("position", new THREE.BufferAttribute(vertices, 3));
    roadGeometry.setIndex(indices);
    roadGeometry.computeVertexNormals();
    return roadGeometry;
  }, [points, width]);

  React.useEffect(() => () => geometry.dispose(), [geometry]);

  return (
    <mesh geometry={geometry} receiveShadow>
      <meshStandardMaterial color={color} roughness={0.94} />
    </mesh>
  );
}

function CityBuilding({
  x,
  z,
  width,
  depth,
  height,
  color,
}: {
  x: number;
  z: number;
  width: number;
  depth: number;
  height: number;
  color: string;
}) {
  const floors = Math.floor(height / 3.2);
  const frontWindows = Math.max(3, Math.floor(width / 3));
  const sideWindows = Math.max(2, Math.floor(depth / 3));
  const windowGeometry = React.useMemo(
    () => new THREE.BoxGeometry(Math.min(1.5, (width / frontWindows) * 0.62), 1.55, 0.1),
    [frontWindows, width],
  );
  const windows = React.useMemo(() => {
    const glass = new THREE.MeshPhysicalMaterial({
      color: "#81989a",
      roughness: 0.22,
      metalness: 0.36,
      clearcoat: 0.9,
      clearcoatRoughness: 0.12,
    });
    const mesh = new THREE.InstancedMesh(
      windowGeometry,
      glass,
      floors * (frontWindows + sideWindows),
    );
    const transform = new THREE.Object3D();
    const sideRotation = new THREE.Quaternion().setFromAxisAngle(
      new THREE.Vector3(0, 1, 0),
      Math.PI / 2,
    );
    let index = 0;

    for (let floor = 0; floor < floors; floor += 1) {
      const y = 1.85 + floor * 3.2;
      for (let column = 0; column < frontWindows; column += 1) {
        transform.position.set(
          -width / 2 + ((column + 0.5) * width) / frontWindows,
          y,
          -depth / 2 - 0.065,
        );
        transform.quaternion.identity();
        transform.updateMatrix();
        mesh.setMatrixAt(index, transform.matrix);
        index += 1;
      }
      for (let column = 0; column < sideWindows; column += 1) {
        transform.position.set(
          width / 2 + 0.065,
          y,
          -depth / 2 + ((column + 0.5) * depth) / sideWindows,
        );
        transform.quaternion.copy(sideRotation);
        transform.updateMatrix();
        mesh.setMatrixAt(index, transform.matrix);
        index += 1;
      }
    }
    mesh.instanceMatrix.needsUpdate = true;
    mesh.receiveShadow = true;
    return { mesh, glass };
  }, [depth, floors, frontWindows, sideWindows, width, windowGeometry]);

  React.useEffect(() => () => {
    windowGeometry.dispose();
    windows.glass.dispose();
  }, [windowGeometry, windows]);

  return (
    <group position={[x, terrainElevation(x, z), z]}>
      <mesh position={[0, height / 2, 0]} castShadow receiveShadow>
        <boxGeometry args={[width, height, depth]} />
        <meshStandardMaterial color={color} roughness={0.82} metalness={0.08} />
      </mesh>
      <primitive object={windows.mesh} />
      {Array.from({ length: floors + 1 }, (_, floor) => {
        const y = floor * 3.2 + 0.15;
        return (
          <group key={`floor-band-${floor}`}>
            <mesh position={[0, y, -depth / 2 - 0.08]}>
              <boxGeometry args={[width + 0.28, 0.12, 0.14]} />
              <meshStandardMaterial color="#a4a8a2" roughness={0.8} />
            </mesh>
            <mesh position={[width / 2 + 0.08, y, 0]} rotation={[0, Math.PI / 2, 0]}>
              <boxGeometry args={[depth + 0.28, 0.12, 0.14]} />
              <meshStandardMaterial color="#a4a8a2" roughness={0.8} />
            </mesh>
          </group>
        );
      })}
      <mesh position={[0, height + 0.22, 0]} castShadow>
        <boxGeometry args={[width + 0.6, 0.44, depth + 0.6]} />
        <meshStandardMaterial color="#737b78" roughness={0.88} />
      </mesh>
      {[-1, 1].map((side) => (
        <mesh key={`roof-unit-${side}`} position={[side * width * 0.2, height + 0.62, 0]} castShadow>
          <boxGeometry args={[2.2, 0.42, 1.6]} />
          <meshStandardMaterial color="#565e5e" roughness={0.9} metalness={0.16} />
        </mesh>
      ))}
    </group>
  );
}

function RooftopLandingMarker({
  site,
  active,
  onSelect,
}: {
  site: (typeof ROOFTOP_LANDING_SITES)[number];
  active: boolean;
  onSelect: () => void;
}) {
  const marker = React.useRef<THREE.Group>(null);

  useFrame(({ clock }) => {
    if (marker.current) {
      marker.current.scale.setScalar(active ? 1 + Math.sin(clock.elapsedTime * 2.4) * 0.05 : 1);
    }
  });

  return (
    <group
      ref={marker}
      position={[site.x, site.landingAltitudeM + 0.08, -site.y]}
      onClick={(event) => {
        event.stopPropagation();
        onSelect();
      }}
    >
      <mesh rotation={[-Math.PI / 2, 0, 0]}>
        <circleGeometry args={[2, 32]} />
        <meshBasicMaterial
          color={active ? "#5ce9e0" : "#c8da92"}
          transparent
          opacity={0.16}
          depthWrite={false}
          side={THREE.DoubleSide}
        />
      </mesh>
      <mesh rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[2.05, 2.3, 32]} />
        <meshBasicMaterial
          color={active ? "#5ce9e0" : "#c8da92"}
          transparent
          opacity={0.9}
          side={THREE.DoubleSide}
        />
      </mesh>
      <mesh position={[0, 0.28, 0]}>
        <sphereGeometry args={[0.16, 12, 8]} />
        <meshBasicMaterial color={active ? "#5ce9e0" : "#c8da92"} />
      </mesh>
    </group>
  );
}

function StreetLight({ x, z }: { x: number; z: number }) {
  return (
    <group position={[x, terrainElevation(x, z), z]}>
      <mesh position={[0, 2.7, 0]} castShadow>
        <cylinderGeometry args={[0.08, 0.13, 5.4, 10]} />
        <meshStandardMaterial color="#3a4547" metalness={0.72} roughness={0.38} />
      </mesh>
      <mesh position={[0.7, 5.25, 0]}>
        <boxGeometry args={[1.45, 0.08, 0.1]} />
        <meshStandardMaterial color="#3a4547" metalness={0.72} roughness={0.38} />
      </mesh>
      <mesh position={[1.28, 5.12, 0]}>
        <boxGeometry args={[0.42, 0.13, 0.3]} />
        <meshStandardMaterial
          color="#dce8cf"
          emissive="#dce8cf"
          emissiveIntensity={0.6}
          roughness={0.32}
        />
      </mesh>
    </group>
  );
}

function CityVehicle({
  x,
  z,
  rotation = 0,
  color,
  bus = false,
}: {
  x: number;
  z: number;
  rotation?: number;
  color: string;
  bus?: boolean;
}) {
  const width = bus ? 2.5 : 1.85;
  const length = bus ? 7.4 : 4.1;
  const bodyHeight = bus ? 1.95 : 0.86;
  const bodyY = bus ? 1.2 : 0.76;
  const wheelRadius = bus ? 0.48 : 0.38;

  return (
    <group position={[x, terrainElevation(x, z) + 0.08, z]} rotation={[0, rotation, 0]}>
      <mesh position={[0, bodyY, 0]} castShadow receiveShadow>
        <boxGeometry args={[width, bodyHeight, length]} />
        <meshPhysicalMaterial color={color} roughness={0.34} metalness={0.42} clearcoat={0.76} />
      </mesh>
      <mesh position={[0, bodyY + bodyHeight * 0.48, -length * 0.12]}>
        <boxGeometry args={[width * 0.82, bus ? 0.05 : 0.035, length * 0.68]} />
        <meshStandardMaterial color={bus ? "#c5c6bd" : color} roughness={0.38} metalness={0.35} />
      </mesh>
      {bus ? (
        Array.from({ length: 5 }, (_, index) => (
          <group key={`bus-window-${index}`} position={[0, bodyY + 0.28, -length * 0.34 + index * 1.08]}>
            {[-1, 1].map((side) => (
              <mesh key={side} position={[side * (width / 2 + 0.015), 0, 0]} rotation={[0, side * Math.PI / 2, 0]}>
                <boxGeometry args={[0.86, 0.92, 0.05]} />
                <meshPhysicalMaterial color="#6f929a" roughness={0.2} metalness={0.3} />
              </mesh>
            ))}
          </group>
        ))
      ) : (
        <mesh position={[0, bodyY + 0.47, -0.24]}>
          <boxGeometry args={[width * 0.76, 0.58, length * 0.45]} />
          <meshPhysicalMaterial color="#7f9a9e" roughness={0.2} metalness={0.32} clearcoat={0.8} />
        </mesh>
      )}
      {[-1, 1].map((side) =>
        [-1, 1].map((front) => (
          <group key={`wheel-${side}-${front}`} position={[side * (width / 2), wheelRadius, front * length * 0.31]}>
            <mesh rotation={[0, 0, Math.PI / 2]} castShadow>
              <cylinderGeometry args={[wheelRadius, wheelRadius, 0.22, 20]} />
              <meshStandardMaterial color="#171c1d" roughness={0.9} />
            </mesh>
            <mesh position={[side * 0.12, 0, 0]} rotation={[0, 0, Math.PI / 2]}>
              <cylinderGeometry args={[wheelRadius * 0.48, wheelRadius * 0.48, 0.025, 16]} />
              <meshStandardMaterial color="#879294" metalness={0.8} roughness={0.3} />
            </mesh>
          </group>
        )),
      )}
      {[-1, 1].map((side) => (
        <group key={`lamps-${side}`}>
          <mesh position={[side * width * 0.34, bodyY, length / 2 + 0.025]}>
            <boxGeometry args={[0.3, 0.18, 0.06]} />
            <meshStandardMaterial color="#e5eee7" emissive="#fff1d2" emissiveIntensity={0.4} />
          </mesh>
          <mesh position={[side * width * 0.34, bodyY, -length / 2 - 0.025]}>
            <boxGeometry args={[0.28, 0.16, 0.06]} />
            <meshStandardMaterial color="#a8342c" emissive="#8e231d" emissiveIntensity={0.2} />
          </mesh>
        </group>
      ))}
    </group>
  );
}

function Crosswalk({ x, z, acrossX }: { x: number; z: number; acrossX: boolean }) {
  return (
    <group position={[x, terrainElevation(x, z) + 0.13, z]}>
      {Array.from({ length: 7 }, (_, index) => (
        <mesh
          key={index}
          position={acrossX ? [(index - 3) * 0.72, 0, 0] : [0, 0, (index - 3) * 0.72]}
        >
          <boxGeometry args={acrossX ? [0.42, 0.035, 3.4] : [3.4, 0.035, 0.42]} />
          <meshStandardMaterial color="#d5d8d1" roughness={0.82} />
        </mesh>
      ))}
    </group>
  );
}

function UrbanRescueBlock({
  selectedLandingSiteId,
  onSelectLandingSite,
}: {
  selectedLandingSiteId: string | null;
  onSelectLandingSite: (siteId: string) => void;
}) {
  const layout = React.useMemo(() => {
    const horizontalNorth: [number, number][] = [
      [-28, -28], [0, -28], [38, -28], [76, -28], [112, -28], [145, -28],
    ];
    const horizontalSouth: [number, number][] = [
      [-28, -96], [0, -96], [38, -96], [76, -96], [112, -96], [145, -96],
    ];
    const verticalWest: [number, number][] = [
      [-12, 10], [-12, -20], [-12, -52], [-12, -85], [-12, -118], [-12, -145],
    ];
    const verticalEast: [number, number][] = [
      [110, 10], [110, -20], [110, -52], [110, -85], [110, -118], [110, -145],
    ];
    const shift = (points: [number, number][], x: number, z: number) =>
      points.map(([pointX, pointZ]): [number, number] => [pointX + x, pointZ + z]);
    const eastWestRoads = [horizontalNorth, horizontalSouth].flatMap((points) => [
      { points, width: 8.5, color: "#343b3e" },
      { points: shift(points, 0, -5.8), width: 2.8, color: "#777a76" },
      { points: shift(points, 0, 5.8), width: 2.8, color: "#777a76" },
    ]);
    const northSouthRoads = [verticalWest, verticalEast].flatMap((points) => [
      { points, width: 8.5, color: "#343b3e" },
      { points: shift(points, -5.8, 0), width: 2.8, color: "#777a76" },
      { points: shift(points, 5.8, 0), width: 2.8, color: "#777a76" },
    ]);

    return {
      buildings: CITY_BUILDINGS,
      roads: [...eastWestRoads, ...northSouthRoads],
      crosswalks: [
        { x: -5, z: -28, acrossX: true },
        { x: 100, z: -28, acrossX: true },
        { x: -5, z: -96, acrossX: true },
        { x: 100, z: -96, acrossX: true },
        { x: -12, z: -40, acrossX: false },
        { x: 110, z: -40, acrossX: false },
        { x: -12, z: -86, acrossX: false },
        { x: 110, z: -86, acrossX: false },
      ],
      laneMarkings: [-2, 31, 65, 98].flatMap((x) => [
        { x, z: -28 },
        { x, z: -96 },
      ]),
      vehicles: [
        { x: 37, z: -25, rotation: Math.PI / 2, color: "#e5e4db" },
        { x: 68, z: -94, rotation: Math.PI / 2, color: "#305a9c" },
        { x: -10, z: -62, color: "#313b42" },
        { x: 108, z: -68, color: "#d0b440", bus: true },
        { x: 53, z: -29, rotation: Math.PI / 2, color: "#d1d2ca" },
      ],
      streetLights: [
        [-8, -24], [35, -24], [78, -24], [104, -44],
        [-8, -91], [35, -91], [78, -91], [104, -80],
      ] as [number, number][],
    };
  }, []);

  return (
    <group>
      {layout.buildings.map((building, index) => (
        <CityBuilding key={`building-${index}`} {...building} />
      ))}
      {ROOFTOP_LANDING_SITES.map((site) => (
        <RooftopLandingMarker
          key={site.id}
          site={site}
          active={selectedLandingSiteId === site.id}
          onSelect={() => onSelectLandingSite(site.id)}
        />
      ))}
      {layout.roads.map((road, index) => (
        <RoadSurface key={`road-${index}`} {...road} />
      ))}
      {layout.crosswalks.map(({ x, z, acrossX }, index) => (
        <Crosswalk key={`crosswalk-${index}`} x={x} z={z} acrossX={acrossX} />
      ))}
      {layout.laneMarkings.map(({ x, z }, index) => (
        <mesh key={`lane-marking-${index}`} position={[x, terrainElevation(x, z) + 0.12, z]}>
          <boxGeometry args={[2.6, 0.035, 0.16]} />
          <meshStandardMaterial color="#c5c8bf" roughness={0.82} />
        </mesh>
      ))}
      {layout.vehicles.map((vehicle, index) => (
        <CityVehicle key={`vehicle-${index}`} {...vehicle} />
      ))}
      {layout.streetLights.map(([x, z], index) => (
        <StreetLight key={`street-light-${index}`} x={x} z={z} />
      ))}
    </group>
  );
}

function Terrain({
  showFlood,
  showRestricted,
  selectedLandingSiteId,
  onSelectLandingSite,
}: {
  showFlood: boolean;
  showRestricted: boolean;
  selectedLandingSiteId: string | null;
  onSelectLandingSite: (siteId: string) => void;
}) {
  const groundTexture = React.useMemo(createTerrainTexture, []);
  const groundGeometry = React.useMemo(() => {
    const geometry = new THREE.PlaneGeometry(160, 160, 96, 96);
    const position = geometry.attributes.position;
    for (let index = 0; index < position.count; index += 1) {
      position.setZ(
        index,
        terrainElevation(50 + position.getX(index), -50 - position.getY(index)),
      );
    }
    position.needsUpdate = true;
    geometry.computeVertexNormals();
    return geometry;
  }, []);

  React.useEffect(() => () => {
    groundTexture.dispose();
    groundGeometry.dispose();
  }, [groundTexture, groundGeometry]);

  return (
    <group>
      <mesh receiveShadow geometry={groundGeometry} rotation={[-Math.PI / 2, 0, 0]} position={[50, -0.05, -50]}>
        <meshStandardMaterial
          map={groundTexture}
          bumpMap={groundTexture}
          bumpScale={0.12}
          color="#ffffff"
          roughness={0.98}
          metalness={0}
        />
      </mesh>
      {showFlood && (
        <>
          <Floodwater />
          <FloodedHouse x={43} z={-48} width={7} depth={6} height={3.5} rotation={0.2} />
          <FloodedHouse x={52} z={-77} width={8} depth={6} height={3.8} rotation={-0.18} />
          <FloodedHouse x={72} z={-47} width={7} depth={6} height={3.2} rotation={0.35} />
          <FloodedHouse x={78} z={-78} width={8} depth={6} height={3.7} rotation={-0.28} />
          {[
            [34, -60, 7],
            [39, -82, 9],
            [61, -46, 8],
            [68, -83, 7],
            [86, -61, 9],
            [29, -70, 8],
            [6, -34, 15],
            [14, -52, 13],
            [8, -82, 16],
            [22, -98, 14],
            [36, -108, 13],
            [70, -106, 15],
            [91, -98, 16],
            [105, -78, 13],
            [108, -46, 16],
            [94, -24, 14],
            [72, -10, 12],
            [40, -8, 14],
            [15, -12, 16],
          ].map(([x, z, height], index) => (
            <FloodTree key={`tree-${index}`} x={x} z={z} height={height} />
          ))}
          {[
            [24, FLOOD_WATER_LEVEL + 0.12, -42, 1.6, 0.34, 0.5],
            [49, FLOOD_WATER_LEVEL + 0.12, -59, 1.6, 0.34, 0.5],
            [65, FLOOD_WATER_LEVEL + 0.12, -68, 2.2, 0.3, 0.5],
            [56, FLOOD_WATER_LEVEL + 0.12, -73, 1.2, 0.4, 0.6],
            [73, FLOOD_WATER_LEVEL + 0.12, -58, 1.8, 0.25, 0.45],
            [88, FLOOD_WATER_LEVEL + 0.12, -45, 1.4, 0.3, 0.55],
            [101, FLOOD_WATER_LEVEL + 0.12, -59, 2, 0.25, 0.45],
            [34, FLOOD_WATER_LEVEL + 0.12, -92, 1.7, 0.35, 0.6],
            [79, FLOOD_WATER_LEVEL + 0.12, -103, 1.4, 0.3, 0.5],
          ].map(([x, y, z, width, height, depth], index) => (
            <mesh
              key={`debris-${index}`}
              position={[x, y, z]}
              rotation={[0.04 * index, index * 0.8, 0.12]}
              castShadow
            >
              <boxGeometry args={[width, height, depth]} />
              <meshStandardMaterial color="#76654e" roughness={0.94} />
            </mesh>
          ))}
        </>
      )}
      <UrbanRescueBlock
        selectedLandingSiteId={selectedLandingSiteId}
        onSelectLandingSite={onSelectLandingSite}
      />
      <mesh receiveShadow position={[20, 0.28, -22]}>
        <cylinderGeometry args={[5, 5, 0.55, 24]} />
        <meshStandardMaterial color="#797b6b" roughness={0.9} />
      </mesh>
      <mesh position={[20, 0.58, -22]}>
        <cylinderGeometry args={[1.1, 1.1, 0.08, 24]} />
        <meshStandardMaterial color="#d5c9a8" roughness={0.84} />
      </mesh>
      {showRestricted && (
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[20, 0.08, -20]}>
          <ringGeometry args={[8, 9, 48]} />
          <meshBasicMaterial color="#c66d66" transparent opacity={0.82} />
        </mesh>
      )}
    </group>
  );
}

function ProceduralDrone({
  drone,
  selected,
  onSelect,
}: {
  drone: Drone;
  selected: boolean;
  onSelect: () => void;
}) {
  const group = React.useRef<THREE.Group>(null);
  const target = React.useRef(scenePosition(drone));
  const propellers = React.useRef<THREE.Group[]>([]);
  const previousPosition = React.useRef({
    x: drone.position.x,
    y: drone.position.y,
  });
  const movementDirection = React.useRef({ x: 0, y: 0 });
  const heading = React.useRef(0);
  const targetVelocity = new THREE.Vector3(
    drone.position.x,
    drone.position.z,
    -drone.position.y,
  );

  React.useEffect(() => {
    const deltaX = drone.position.x - previousPosition.current.x;
    const deltaY = drone.position.y - previousPosition.current.y;
    const distance = Math.hypot(deltaX, deltaY);
    if (distance > 0.001) {
      movementDirection.current = {
        x: deltaX / distance,
        y: deltaY / distance,
      };
      heading.current = Math.atan2(deltaX, -deltaY);
    }
    previousPosition.current = { x: drone.position.x, y: drone.position.y };
  }, [drone.position.x, drone.position.y]);

  useFrame((state, delta) => {
    if (!group.current) return;
    target.current.copy(targetVelocity);
    group.current.position.lerp(target.current, 1 - Math.exp(-delta * 4));
    const inFlight = ["flying", "returning", "landing"].includes(drone.status);
    const roll = inFlight
      ? THREE.MathUtils.clamp(
          movementDirection.current.x * drone.speed_mps * -0.025,
          -0.22,
          0.22,
        )
      : 0;
    const pitch = inFlight
      ? THREE.MathUtils.clamp(
          movementDirection.current.y * drone.speed_mps * 0.025,
          -0.22,
          0.22,
        )
      : 0;
    group.current.rotation.z = THREE.MathUtils.lerp(group.current.rotation.z, roll, 0.08);
    group.current.rotation.x = THREE.MathUtils.lerp(group.current.rotation.x, pitch, 0.08);
    group.current.rotation.y = THREE.MathUtils.lerp(
      group.current.rotation.y,
      heading.current,
      0.08,
    );
    propellers.current.forEach((propeller) => {
      if (propeller) propeller.rotation.y += delta * (inFlight ? 70 : 3);
    });
  });

  const emergency = drone.status === "emergency";
  const lowBattery = drone.battery_percent < 15;
  const accent = emergency ? "#ef7777" : lowBattery ? "#dda95f" : "#55d9d3";

  return (
    <group
      ref={group}
      position={targetVelocity}
      onClick={(event) => {
        event.stopPropagation();
        onSelect();
      }}
    >
      {selected && (
        <mesh position={[0, -drone.position.z + 0.08, 0]} rotation={[-Math.PI / 2, 0, 0]}>
          <ringGeometry args={[1.7, 1.9, 32]} />
          <meshBasicMaterial color={accent} transparent opacity={0.9} />
        </mesh>
      )}
      <mesh position={[0, -0.04, 0]} castShadow receiveShadow>
        <boxGeometry args={[1.18, 0.3, 1.56]} />
        <meshPhysicalMaterial
          color="#1b2428"
          roughness={0.32}
          metalness={0.72}
          clearcoat={0.45}
          clearcoatRoughness={0.3}
        />
      </mesh>
      <mesh position={[0, 0.17, -0.04]} castShadow>
        <boxGeometry args={[0.84, 0.2, 0.92]} />
        <meshPhysicalMaterial
          color="#bd7730"
          roughness={0.35}
          metalness={0.38}
          clearcoat={0.7}
        />
      </mesh>
      <mesh position={[0, 0.285, -0.02]}>
        <boxGeometry args={[0.62, 0.035, 0.68]} />
        <meshStandardMaterial color="#242e31" metalness={0.8} roughness={0.28} />
      </mesh>
      {[-0.31, 0.31].map((x) => (
        <mesh key={`battery-strap-${x}`} position={[x, 0.31, -0.05]}>
          <boxGeometry args={[0.055, 0.02, 0.78]} />
          <meshStandardMaterial color="#111719" metalness={0.35} roughness={0.48} />
        </mesh>
      ))}
      <mesh position={[0, 0.16, 0.67]} castShadow>
        <boxGeometry args={[0.74, 0.32, 0.52]} />
        <meshPhysicalMaterial color="#172126" roughness={0.24} metalness={0.76} clearcoat={0.8} />
      </mesh>
      {[[-1.7, 1.7], [1.7, 1.7], [-1.7, -1.7], [1.7, -1.7]].map(([x, z], index) => (
        <group key={index}>
          <mesh position={[x * 0.49, 0, z * 0.49]} rotation={[0, Math.atan2(x, z), 0]} castShadow>
            <boxGeometry args={[0.12, 0.14, 2.48]} />
            <meshPhysicalMaterial color="#151c20" metalness={0.82} roughness={0.28} clearcoat={0.3} />
          </mesh>
          <mesh position={[x, 0.12, z]} castShadow>
            <cylinderGeometry args={[0.24, 0.29, 0.3, 24]} />
            <meshPhysicalMaterial color="#20292d" metalness={0.82} roughness={0.22} clearcoat={0.45} />
          </mesh>
          <mesh position={[x, 0.285, z]}>
            <cylinderGeometry args={[0.14, 0.19, 0.08, 20]} />
            <meshStandardMaterial color="#303a3e" metalness={0.92} roughness={0.18} />
          </mesh>
          <group
            ref={(node) => {
              if (node) propellers.current[index] = node;
            }}
            position={[x, 0.34, z]}
          >
            <mesh rotation={[-Math.PI / 2, 0, 0]}>
              <circleGeometry args={[0.78, 40]} />
              <meshBasicMaterial color="#b7e7e2" transparent opacity={0.055} side={THREE.DoubleSide} />
            </mesh>
            <mesh>
              <boxGeometry args={[0.12, 0.022, 1.42]} />
              <meshPhysicalMaterial color="#252e31" metalness={0.58} roughness={0.3} clearcoat={0.35} />
            </mesh>
            <mesh position={[0, 0.012, 0]}>
              <cylinderGeometry args={[0.09, 0.09, 0.035, 16]} />
              <meshStandardMaterial color="#a6b8b8" metalness={0.88} roughness={0.2} />
            </mesh>
          </group>
        </group>
      ))}
      {[-0.58, 0.58].map((x) => (
        <group key={`landing-skid-${x}`}>
          <mesh position={[x, -0.61, 0]} castShadow>
            <boxGeometry args={[0.095, 0.09, 1.78]} />
            <meshStandardMaterial color="#161e21" metalness={0.72} roughness={0.3} />
          </mesh>
          {[-0.58, 0.58].map((z) => (
            <mesh key={`landing-leg-${z}`} position={[x * 0.82, -0.37, z]} castShadow>
              <boxGeometry args={[0.075, 0.58, 0.075]} />
              <meshStandardMaterial color="#242d30" metalness={0.78} roughness={0.3} />
            </mesh>
          ))}
        </group>
      ))}
      <mesh position={[0, -0.28, 0.77]} castShadow>
        <cylinderGeometry args={[0.17, 0.2, 0.34, 20]} />
        <meshPhysicalMaterial color="#222a2e" metalness={0.72} roughness={0.24} />
      </mesh>
      <mesh position={[0, -0.43, 0.93]}>
        <sphereGeometry args={[0.23, 24, 18]} />
        <meshPhysicalMaterial color="#101619" metalness={0.72} roughness={0.18} clearcoat={0.9} />
      </mesh>
      <mesh position={[0, -0.43, 1.13]}>
        <sphereGeometry args={[0.12, 24, 16]} />
        <meshPhysicalMaterial
          color="#c5f8f2"
          emissive="#36c8c1"
          emissiveIntensity={0.75}
          metalness={0.2}
          roughness={0.12}
          transmission={0.15}
        />
      </mesh>
      <mesh position={[0, 0.39, -0.72]} castShadow>
        <cylinderGeometry args={[0.035, 0.055, 0.58, 10]} />
        <meshStandardMaterial color="#222a2d" metalness={0.65} roughness={0.38} />
      </mesh>
      <mesh position={[-0.58, 0.02, -0.62]}>
        <sphereGeometry args={[0.075, 16, 12]} />
        <meshBasicMaterial color="#f2514f" toneMapped={false} />
      </mesh>
      <mesh position={[0.58, 0.02, -0.62]}>
        <sphereGeometry args={[0.075, 16, 12]} />
        <meshBasicMaterial color={accent} toneMapped={false} />
      </mesh>
    </group>
  );
}

function CameraRig({ selectedDrone }: { selectedDrone: Drone | undefined }) {
  const { camera } = useThree();
  const mode = useViewStore((state) => state.cameraMode);

  useFrame((_, delta) => {
    if (mode === "follow" && selectedDrone) {
      const target = scenePosition(selectedDrone);
      const desired = target.clone().add(new THREE.Vector3(12, 9, 12));
      camera.position.lerp(desired, 1 - Math.exp(-delta * 2.5));
      camera.lookAt(target);
    }
    if (mode === "top") {
      camera.position.lerp(new THREE.Vector3(50, 92, -50), 1 - Math.exp(-delta * 2));
      camera.lookAt(50, 0, -50);
    }
    if (mode === "overview") {
      camera.position.lerp(new THREE.Vector3(105, 100, -105), 1 - Math.exp(-delta * 2));
      camera.lookAt(50, 0, -50);
    }
  });
  return null;
}

function TargetBeacon({ target, active }: { target: Mission["target"]; active: boolean }) {
  const marker = React.useRef<THREE.Group>(null);

  useFrame(({ clock }) => {
    if (!marker.current) return;
    const pulse = 1 + Math.sin(clock.elapsedTime * 3.2) * 0.1;
    marker.current.scale.set(pulse, 1, pulse);
  });

  return (
    <group ref={marker} position={[target.x, 0.08, -target.y]}>
      <mesh rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[1.8, 2.15, 40]} />
        <meshBasicMaterial
          color={active ? "#f0b963" : "#91aaa0"}
          transparent
          opacity={active ? 0.9 : 0.58}
          side={THREE.DoubleSide}
        />
      </mesh>
      <mesh position={[0, 1.6, 0]}>
        <cylinderGeometry args={[0.035, 0.035, 3.1, 8]} />
        <meshBasicMaterial
          color={active ? "#f0b963" : "#91aaa0"}
          transparent
          opacity={0.45}
        />
      </mesh>
      <mesh position={[0, 3.2, 0]}>
        <sphereGeometry args={[0.16, 12, 8]} />
        <meshBasicMaterial color={active ? "#f0b963" : "#91aaa0"} />
      </mesh>
    </group>
  );
}

function Rainfall({ weather }: { weather: WeatherState }) {
  const geometry = React.useMemo(() => {
    const positions = new Float32Array(450 * 3);
    for (let index = 0; index < 450; index += 1) {
      positions[index * 3] = (index * 37) % 100;
      positions[index * 3 + 1] = 15 + ((index * 19) % 35);
      positions[index * 3 + 2] = -((index * 53) % 100);
    }
    const bufferGeometry = new THREE.BufferGeometry();
    bufferGeometry.setAttribute("position", new THREE.BufferAttribute(positions, 3));
    return bufferGeometry;
  }, []);

  React.useEffect(() => () => geometry.dispose(), [geometry]);
  useFrame((_, delta) => {
    const positions = geometry.attributes.position.array as Float32Array;
    const windAngle = THREE.MathUtils.degToRad(weather.wind_direction_deg);
    const windX = Math.sin(windAngle) * weather.wind_speed_mps;
    const windZ = Math.cos(windAngle) * weather.wind_speed_mps;

    for (let index = 0; index < positions.length; index += 3) {
      positions[index] += windX * delta;
      positions[index + 1] -= (28 + weather.wind_speed_mps) * delta;
      positions[index + 2] += windZ * delta;
      if (positions[index + 1] < 0) {
        positions[index] = (positions[index] + 47) % 100;
        positions[index + 1] = 45;
        positions[index + 2] = -((index * 53 + 31) % 100);
      }
    }
    geometry.attributes.position.needsUpdate = true;
  });

  if (weather.rainfall_mm_per_hour <= 0) return null;
  return (
    <points geometry={geometry}>
      <pointsMaterial color="#b4ced8" size={0.12} transparent opacity={0.62} sizeAttenuation />
    </points>
  );
}

export function World3D({
  drones,
  missions,
  weather,
  selectedLandingSiteId,
  onSelectLandingSite,
}: {
  drones: Drone[];
  missions: Mission[];
  weather: WeatherState;
  selectedLandingSiteId: string | null;
  onSelectLandingSite: (siteId: string) => void;
}) {
  const selectedDroneId = useViewStore((state) => state.selectedDroneId);
  const setSelectedDrone = useViewStore((state) => state.setSelectedDrone);
  const showFlood = useViewStore((state) => state.showFlood);
  const showRoutes = useViewStore((state) => state.showRoutes);
  const showRestricted = useViewStore((state) => state.showRestricted);
  const quality = useViewStore((state) => state.quality);
  const selectedDrone = drones.find((drone) => drone.drone_id === selectedDroneId);
  const fogFar = THREE.MathUtils.clamp(weather.visibility_m / 20, 45, 220);

  return (
    <Canvas
      shadows={quality !== "low"}
      dpr={quality === "high" ? [1, 1.8] : [1, 1.35]}
      camera={{ position: [91, 34, -101], fov: 46, near: 0.1, far: 1000 }}
      gl={{ antialias: quality !== "low", preserveDrawingBuffer: false }}
      onPointerMissed={() => setSelectedDrone(null)}
    >
      <color attach="background" args={["#a5b9b3"]} />
      <fog attach="fog" args={["#a5b9b3", fogFar * 0.48, fogFar]} />
      <Sky
        distance={900}
        sunPosition={[-90, 75, 35]}
        turbidity={8}
        rayleigh={1.6}
        mieCoefficient={0.005}
        mieDirectionalG={0.82}
      />
      <ProceduralEnvironment />
      <hemisphereLight args={["#e2efe2", "#283a2e", 1.25]} />
      <ambientLight intensity={0.22} />
      <directionalLight
        color="#fff0d2"
        position={[-55, 88, 42]}
        intensity={2.8}
        castShadow={quality !== "low"}
        shadow-mapSize-width={quality === "low" ? 512 : 2048}
        shadow-mapSize-height={quality === "low" ? 512 : 2048}
      />
      <directionalLight color="#9dd8df" position={[35, 38, -92]} intensity={0.65} />
      <Terrain
        showFlood={showFlood}
        showRestricted={showRestricted}
        selectedLandingSiteId={selectedLandingSiteId}
        onSelectLandingSite={onSelectLandingSite}
      />
      <Rainfall weather={weather} />
      {drones.map((drone) => (
        <ProceduralDrone
          key={drone.drone_id}
          drone={drone}
          selected={selectedDroneId === drone.drone_id}
          onSelect={() => setSelectedDrone(drone.drone_id)}
        />
      ))}
      {showRoutes &&
        missions
          .filter((mission) => mission.assigned_drone_id)
          .map((mission) => {
            const drone = drones.find((item) => item.drone_id === mission.assigned_drone_id);
            const start = drone ? scenePosition(drone) : null;
            const end = new THREE.Vector3(mission.target.x, mission.target.z, -mission.target.y);
            return (
              <React.Fragment key={mission.mission_id}>
                <TargetBeacon
                  target={mission.target}
                  active={mission.status === "in_progress"}
                />
                {start && (
                  <Line
                    points={[start, end]}
                    color={mission.status === "in_progress" ? "#7ab7a4" : "#8d9d98"}
                    lineWidth={1.4}
                    dashed
                    dashSize={1.2}
                    gapSize={0.8}
                  />
                )}
              </React.Fragment>
            );
          })}
      <CameraRig selectedDrone={selectedDrone} />
      <OrbitControls
        makeDefault
        target={[50, 6, -50]}
        enableDamping
        dampingFactor={0.08}
        minDistance={8}
        maxDistance={180}
        maxPolarAngle={Math.PI * 0.49}
      />
    </Canvas>
  );
}
