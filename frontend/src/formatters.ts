export function displayDroneName(droneId: string): string {
  return droneId.replace(/^RESQ-DEMO-/i, "RESQ-");
}
