import { initials } from '../../lib/format.js';

export function avatar(name) {
  return `<div class="av" aria-hidden="true">${initials(name)}</div>`;
}
