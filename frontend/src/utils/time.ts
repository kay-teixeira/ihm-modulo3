const TZ = "America/Sao_Paulo";

export function formatLocal(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return new Intl.DateTimeFormat("pt-BR", {
    timeZone: TZ,
    dateStyle: "short",
    timeStyle: "medium",
  }).format(d);
}

export function formatClock(now: Date): string {
  return new Intl.DateTimeFormat("pt-BR", {
    timeZone: TZ,
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  }).format(now);
}

export function ageSeconds(sinceMs: number | null, nowMs: number): string {
  if (sinceMs == null) return "—";
  const s = Math.max(0, Math.floor((nowMs - sinceMs) / 1000));
  return `${s} s`;
}
