const CORE_ENGINEERING_RE =
  /\b(mechanical|vlsi|rtl|asic|fpga|embedded|firmware|pcb|cad|solidworks|autocad|ansys|fea|robotics|mechatronics|civil|structural|aerospace|chemical|thermal|hvac|electrical|power electronics|control systems|hardware|manufacturing|process engineer|automotive|ev)\b/i;

export function getFreshnessBadge(
  postedDate: string | null | undefined,
): { label: string; tone: "success" | "warn" | "danger" | "neutral" } | null {
  if (!postedDate) return null;
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const posted = new Date(`${postedDate}T00:00:00`);
  const diffDays = Math.round((today.getTime() - posted.getTime()) / 86_400_000);

  if (diffDays <= 2) {
    return { label: "New (<48h)", tone: "success" };
  }
  if (diffDays <= 7) {
    return { label: "Posted this week", tone: "neutral" };
  }
  if (diffDays > 60) {
    return { label: `Ghost Risk (${diffDays}d)`, tone: "danger" };
  }
  if (diffDays > 30) {
    return { label: `Aging (${diffDays}d)`, tone: "warn" };
  }
  return null;
}

export function isCoreEngineeringRole(title: string): boolean {
  return CORE_ENGINEERING_RE.test(title);
}
