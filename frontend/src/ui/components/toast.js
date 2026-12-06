import { esc } from '../../lib/escape.js';

export function showToast(message, kind = 'info') {
  const host = document.getElementById('toasts');
  if (!host) return;
  const el = document.createElement('div');
  el.className = `toast ${kind === 'err' ? 'err' : kind === 'ok' ? 'ok' : ''}`;
  el.innerHTML = esc(message);
  host.appendChild(el);
  setTimeout(() => {
    el.remove();
  }, 3600);
}
