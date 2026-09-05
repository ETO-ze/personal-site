import { CANVAS } from "./tokens.js";

export type Point = Readonly<{ x: number; y: number }>;

export function formatNumber(value: number): string {
  return Number(value.toFixed(3)).toString();
}

export function polarPoint(radius: number, angleDegrees: number): Point {
  const radians = (angleDegrees * Math.PI) / 180;

  return {
    x: CANVAS.centerX + radius * Math.cos(radians),
    y: CANVAS.centerY + radius * Math.sin(radians)
  };
}

export function pointText(point: Point): string {
  return `${formatNumber(point.x)} ${formatNumber(point.y)}`;
}

export function arcPath(radius: number, startAngle: number, endAngle: number): string {
  const sweep = endAngle - startAngle;
  if (sweep <= 0 || sweep >= 360) {
    throw new Error(`Arc sweep must be between 0 and 360 degrees; received ${sweep}.`);
  }

  const start = polarPoint(radius, startAngle);
  const end = polarPoint(radius, endAngle);
  const largeArcFlag = sweep > 180 ? 1 : 0;

  return `M ${pointText(start)} A ${formatNumber(radius)} ${formatNumber(radius)} 0 ${largeArcFlag} 1 ${pointText(end)}`;
}

export function radialLinePath(innerRadius: number, outerRadius: number, angleDegrees: number): string {
  return `M ${pointText(polarPoint(innerRadius, angleDegrees))} L ${pointText(polarPoint(outerRadius, angleDegrees))}`;
}
