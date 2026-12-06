import { esc } from '../../lib/escape.js';

export function tag(label, tone = '') {
  const cls = tone ? `tag ${tone}` : 'tag';
  return `<span class="${cls}">${esc(label)}</span>`;
}
