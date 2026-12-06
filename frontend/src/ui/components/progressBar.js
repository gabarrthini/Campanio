export function progressBar(pct) {
  const n = Math.max(0, Math.min(100, Number(pct) || 0));
  return `<div style="background:var(--pale);border-radius:99px;height:8px;margin:8px 0"><div style="background:var(--p);height:8px;border-radius:99px;width:${n}%"></div></div>`;
}
