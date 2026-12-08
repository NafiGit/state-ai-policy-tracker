export const inr = (n) => {
  if (n == null) return "";
  if (n >= 1e7) return `₹${(n / 1e7).toLocaleString("en-IN", { maximumFractionDigits: 1 })} crore`;
  if (n >= 1e5) return `₹${(n / 1e5).toLocaleString("en-IN", { maximumFractionDigits: 1 })} lakh`;
  return `₹${n.toLocaleString("en-IN")}`;
};

export const fmtDate = (d, p) => {
  if (!d) return "no date";
  const dt = new Date(d + "T00:00:00");
  return dt.toLocaleDateString("en-GB", p === "month" ? { month: "short", year: "numeric" } : { day: "numeric", month: "short", year: "numeric" });
};

export const shortDay = (d) =>
  d ? new Date(d + "T00:00:00").toLocaleDateString("en-GB", { day: "numeric", month: "short" }) : "";

export const monthLabel = (m) =>
  new Date(m + "-01T00:00:00").toLocaleDateString("en-GB", { month: "short", year: "2-digit" });
