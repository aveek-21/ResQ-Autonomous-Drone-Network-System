export type RooftopLandingSite = {
  id: string;
  name: string;
  x: number;
  y: number;
  landingAltitudeM: number;
  approachAltitudeM: number;
};

export const CITY_BUILDINGS = [
  { x: 2, z: -9, width: 23, depth: 18, height: 23, color: "#777d7c" },
  { x: 38, z: -9, width: 25, depth: 19, height: 28, color: "#686f70" },
  { x: 76, z: -9, width: 25, depth: 18, height: 22, color: "#8b6656" },
  { x: -18, z: -47, width: 18, depth: 22, height: 20, color: "#8b8b82" },
  { x: -18, z: -78, width: 18, depth: 22, height: 24, color: "#7c7b73" },
  { x: 118, z: -46, width: 19, depth: 22, height: 24, color: "#8b6656" },
  { x: 118, z: -78, width: 19, depth: 22, height: 19, color: "#777d7c" },
  { x: 4, z: -115, width: 23, depth: 18, height: 21, color: "#7c7b73" },
  { x: 40, z: -115, width: 25, depth: 18, height: 26, color: "#777d7c" },
  { x: 78, z: -115, width: 25, depth: 18, height: 22, color: "#8b6656" },
];

export function terrainElevation(x: number, z: number) {
  const distanceFromBasin = Math.max(
    Math.abs((x - 59) / 49),
    Math.abs((z + 62) / 39),
  );
  const progress = Math.max(0, Math.min(1, (distanceFromBasin - 0.68) / 0.67));
  const blend = progress * progress * (3 - 2 * progress);
  const rollingHeight =
    0.95 +
    Math.sin(x * 0.052 + z * 0.031) * 0.32 +
    Math.cos(z * 0.047 - x * 0.024) * 0.28;
  return Math.max(0, rollingHeight) * blend;
}

export const ROOFTOP_LANDING_SITES: RooftopLandingSite[] = CITY_BUILDINGS
  .filter((building) => {
    const mapY = -building.z;
    const padRadiusM = 2.3;
    return (
      building.width >= 20 &&
      building.depth >= 16 &&
      building.x - padRadiusM >= 0 &&
      building.x + padRadiusM <= 99 &&
      mapY - padRadiusM >= 0 &&
      mapY + padRadiusM <= 99
    );
  })
  .map((building, index) => {
    const landingAltitudeM = Number(
      (terrainElevation(building.x, building.z) + building.height + 0.44).toFixed(1),
    );
    return {
      id: `roof-${index + 1}`,
      name: `NORTH BLOCK ${String.fromCharCode(65 + index)} ROOFTOP`,
      x: building.x,
      y: -building.z,
      landingAltitudeM,
      approachAltitudeM: Number((landingAltitudeM + 8).toFixed(1)),
    };
  });
