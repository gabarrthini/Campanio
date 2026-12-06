import { esc } from '../../lib/escape.js';
import { formatDate } from '../../lib/format.js';
import { api } from '../../services/api.js';
import { store } from '../../state/store.js';
import { emptyState } from '../components/card.js';

export function notifDeepLink(type) {
  if (type === 'conn_request' || type === 'conn_accepted') return '#/people';
  if (type === 'message') return '#/msgs';
  if (type && type.startsWith('group_request')) return '#/groups';
  if (type && (type.startsWith('plan_') || type.startsWith('content_'))) return '#/subs';
  return '#/home';
}

export async function renderNotifications() {
  const data = await api.getNotifications({ limit: 40, offset: 0 });
  if (store.me) store.me.unread_notifications = data.unread || 0;
  const items = data.items || [];

  return `<div class="card">
    <div class="row sp">
      <h2>🔔 Notifications</h2>
      <button type="button" class="b s" data-a="readAll">Mark all read</button>
    </div>
    ${
      items
        .map(
          (x) => `<div class="msg row sp" style="${x.read ? '' : 'border-left:3px solid var(--p);padding-left:8px'}">
            <div>
              <div>${esc(x.payload)}</div>
              <div class="sm mut">${esc(formatDate(x.created_at))}</div>
            </div>
            <a class="b s sm-btn" href="${notifDeepLink(x.type)}">Open</a>
          </div>`
        )
        .join('') || emptyState('Nothing yet.')
    }
  </div>`;
}
