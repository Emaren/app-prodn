// Chat uses the viewer's local calendar day, not the server's UTC date.
export function sameCalendarDay(left: string | null, right: string | null) {
  if (!left || !right) return false;
  const a = new Date(left);
  const b = new Date(right);
  return Number.isFinite(a.getTime()) && Number.isFinite(b.getTime()) &&
    a.getFullYear() === b.getFullYear() &&
    a.getMonth() === b.getMonth() &&
    a.getDate() === b.getDate();
}

export function formatDateDivider(value: string) {
  const date = new Date(value);
  if (!Number.isFinite(date.getTime())) return "Unknown date";
  return date.toLocaleDateString([], {
    weekday: "short",
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}
