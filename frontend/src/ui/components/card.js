import { esc } from '../../lib/escape.js';

export function skeletonCards(count = 3) {
  return Array.from({ length: count })
    .map(
      () =>
        '<div class="card"><div class="skel" style="width:45%"></div><div class="skel" style="width:85%"></div><div class="skel" style="width:60%"></div></div>'
    )
    .join('');
}

export function emptyState(message) {
  return `<div class="mut sm">${esc(message)}</div>`;
}
