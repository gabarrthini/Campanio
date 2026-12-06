import { esc } from '../../lib/escape.js';

export function chips(group, baseList, selected = [], customList = []) {
  const all = [...new Set([...baseList, ...customList])];
  return all
    .map(
      (x) =>
        `<button type="button" class="chip ${selected.includes(x) ? 'on' : ''}" data-a="chip" data-g="${esc(group)}" data-v="${esc(x)}">${esc(x)}</button>`
    )
    .join('');
}
