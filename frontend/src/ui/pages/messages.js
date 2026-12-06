import { esc } from '../../lib/escape.js';
import { formatDate } from '../../lib/format.js';
import { api } from '../../services/api.js';
import { store } from '../../state/store.js';
import { emptyState } from '../components/card.js';

export async function renderMessages() {
  const me = store.me;
  const conns = (await api.getConnections({ limit: 50, offset: 0 })).items || [];
  if (!store.activeChatId || !conns.some((u) => u.id === store.activeChatId)) {
    store.activeChatId = conns[0] ? conns[0].id : null;
  }
  const chat = store.activeChatId;
  const peer = conns.find((u) => u.id === chat);
  let thread = [];
  if (chat) {
    thread = (await api.getMessages(chat, { limit: 50, offset: 0 })).items || [];
  }

  return `<div class="card">
    <h2>💬 Private messages</h2>
    <p class="mut sm">You can only message accepted connections.</p>
    <div class="row">
      ${
        conns
          .map(
            (u) =>
              `<button type="button" class="b ${u.id === chat ? '' : 's'}" data-a="chat" data-v="${u.id}">${esc(u.name)} <span class="sm">(@${esc(u.username)})</span></button>`
          )
          .join('') || emptyState('Connect with someone first from People.')
      }
    </div>
  </div>
  ${
    chat
      ? `<div class="card">
          <div class="row sp" style="margin-bottom:8px">
            <h3>${esc(peer ? peer.name : 'Conversation')}</h3>
            <span class="sm mut">Online status unavailable</span>
          </div>
          <div class="thread" id="msgThread">
            ${
              thread
                .map((m) => {
                  const mine = m.sender_id === me.id;
                  return `<div class="bubble ${mine ? 'mine' : ''}">
                    <div class="sm mut row sp">
                      <span>${mine ? 'You' : esc(peer ? peer.name : 'Peer')} · ${esc(formatDate(m.created_at))}</span>
                      ${!mine ? `<button type="button" class="b d" data-a="rep" data-t="message" data-v="${m.id}">⚑</button>` : ''}
                    </div>
                    <div>${esc(m.body)}</div>
                  </div>`;
                })
                .join('') || emptyState('Say hi 👋')
            }
          </div>
          <p class="sm mut" style="margin:8px 0 4px">🔒 Safety reminder: never share OTPs, passwords, or PINs.</p>
          <label class="sr-only" for="mt">Message</label>
          <input id="mt" maxlength="500" placeholder="Type a message…">
          <div class="err" id="me2" role="alert"></div>
          <button type="button" class="b" id="sendBtn" data-a="send">Send</button>
        </div>`
      : ''
  }`;
}
