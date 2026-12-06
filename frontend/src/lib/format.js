import { esc } from './escape.js';

export function initials(name) {
  return esc(((name || '').trim()[0] || '?').toUpperCase());
}

export function formatDate(iso) {
  if (!iso) return '';
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return String(iso);
  }
}

export function profileCompleteness(me) {
  if (!me) return { pct: 0, missing: [] };
  const checks = [
    ['Add a short bio', Boolean(me.bio && me.bio.trim())],
    ['Pick at least 3 interests', (me.interests || []).length >= 3],
    ['Add at least 1 goal', (me.goals || []).length >= 1],
    ['Add at least 1 skill', (me.skills || []).length >= 1],
    ['Choose what you are looking for', (me.looking_for || []).length >= 1],
  ];
  const done = checks.filter((c) => c[1]).length;
  return {
    pct: Math.round((done / checks.length) * 100),
    missing: checks.filter((c) => !c[1]).map((c) => c[0]),
  };
}
