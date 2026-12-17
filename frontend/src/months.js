// "2027-05" -> "May 2027". Kept in its own small module so pages in the
// main bundle (application preparation) can format months without
// loading the whole profile workspace module.
export const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export const MONTH_RE = /^(\d{4})-(0[1-9]|1[0-2])$/;

export function monthLabel(value) {
  const match = MONTH_RE.exec(value || "");
  return match ? `${MONTHS[Number(match[2]) - 1]} ${match[1]}` : "";
}
