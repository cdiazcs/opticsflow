// Vista previa exacta en céntimos. El servidor valida y calcula con Decimal.
export function amount(raw: string) {
  const match = /^(\d{1,10})(?:[.,](\d{1,2}))?$/.exec(raw.trim());
  return match
    ? BigInt(match[1]) * 100n + BigInt((match[2] || "").padEnd(2, "0"))
    : null;
}
export function pen(value: bigint | null) {
  if (value === null) return "—";
  const abs = value < 0n ? -value : value;
  return (
    (value < 0n ? "−" : "") +
    "S/ " +
    (abs / 100n).toLocaleString("es-PE") +
    "." +
    String(abs % 100n).padStart(2, "0")
  );
}
export function estimate(price: string, cost: string, count: string) {
  const sale = amount(price),
    unit = amount(cost),
    qty = /^\d{1,9}$/.test(count) ? BigInt(count) : null;
  const gain = sale !== null && unit !== null ? sale - unit : null;
  let margin = "—";
  if (sale && gain !== null) {
    const pct = ((gain < 0n ? -gain : gain) * 10000n + sale / 2n) / sale;
    margin =
      (gain < 0n ? "−" : "") +
      String(pct / 100n) +
      "." +
      String(pct % 100n).padStart(2, "0") +
      " %";
  }
  return {
    profit: pen(gain),
    totalProfit: pen(qty !== null && gain !== null ? qty * gain : null),
    margin,
    investment: pen(qty !== null && unit !== null ? qty * unit : null),
    potential: pen(qty !== null && sale !== null ? qty * sale : null),
  };
}
