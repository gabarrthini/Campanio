import { esc } from '../../lib/escape.js';
import { api } from '../../services/api.js';
import { emptyState } from '../components/card.js';

export async function renderTeach() {
  const mine = (await api.getConnections({ limit: 50, offset: 0 })).items || [];
  return `<div class="card">
      <h2>🎓 Teach Me</h2>
      <p class="mut sm">Search any topic and watch learning videos.</p>
      <div class="row">
        <label class="sr-only" for="tq">Search topic</label>
        <input id="tq" placeholder="e.g. Python loops, UPSC polity, Arduino…" style="flex:1;min-width:200px">
        <button type="button" class="b" data-a="tsearch">Search videos</button>
      </div>
      <div>${['Python', 'Data Structures', 'Indian Polity', 'Physics JEE', 'Digital Electronics', 'Public Speaking']
        .map((t) => `<button type="button" class="b s" style="margin:3px" data-a="tchip" data-v="${esc(t)}">${esc(t)}</button>`)
        .join('')}</div>
    </div>
    <div class="card">
      <h2>📹 Live &amp; video calls</h2>
      <p class="mut sm">Calls are only possible with people you are connected to.</p>
      ${
        mine
          .map(
            (u) => `<div class="row sp msg">
              <span><b>${esc(u.name)}</b> <span class="sm mut">@${esc(u.username)}</span></span>
              <button type="button" class="b" data-a="call" data-v="${u.id}" data-name="${esc(u.name)}">Video call</button>
            </div>`
          )
          .join('') || emptyState('Connect with someone first from the People tab.')
      }
      ${mine.length ? '<br><button type="button" class="b s" data-a="call" data-v="live">Go live to connections</button>' : ''}
    </div>`;
}
