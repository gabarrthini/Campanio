import { esc } from '../../lib/escape.js';
import { api } from '../../services/api.js';
import { emptyState } from '../components/card.js';
import { progressBar } from '../components/progressBar.js';

export async function renderCircles() {
  const list = (await api.getCircles({ limit: 50, offset: 0 })).items || [];
  return `<div class="row sp" style="margin-bottom:12px">
      <h2 style="margin:0">🎯 Goal Circles</h2>
      <button type="button" class="b" data-a="newc">＋ Create a circle</button>
    </div>
    <div class="grid">
      ${
        list
          .map(
            (c) => `<div class="card">
              <h3>${esc(c.title)}</h3>
              <div class="sm mut">Target: ${esc(c.target_date || 'open')} · ${c.member_count} members</div>
              ${progressBar(c.avg_progress)}
              <div class="sm mut">${c.avg_progress}% average progress</div>
              ${
                c.is_member
                  ? `<label class="sm" for="pc_${c.id}">My progress: ${c.my_progress}%</label>
                     <input id="pc_${c.id}" type="range" min="0" max="100" value="${c.my_progress}" data-pc="${c.id}">
                     <button type="button" class="b s" data-a="cposts" data-v="${c.id}">💬 Discussion</button>`
                  : `<button type="button" class="b" data-a="joinc" data-v="${c.id}">Join</button>`
              }
            </div>`
          )
          .join('') || emptyState('No circles yet.')
      }
    </div>`;
}
