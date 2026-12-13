import { esc } from '../../lib/escape.js';
import { can, isAdmin } from '../../lib/rbac.js';
import { api } from '../../services/api.js';
import { store } from '../../state/store.js';
import { emptyState } from '../components/card.js';
import { tag } from '../components/tag.js';

export async function renderGroups() {
  const me = store.me;
  const canOfficial = can(me, 'manage_official_group');
  const canCreateGroup = can(me, 'decide_group_requests');
  const list = (await api.getGroups({ limit: 50, offset: 0 })).items || [];
  if (!list.length) return `<div class="card">${emptyState('No groups yet.')}</div>`;

  const targetId = store.routeParams.id ? Number(store.routeParams.id) : store.activeGroupId;
  const g = list.find((x) => x.id === targetId) || list[0];
  store.activeGroupId = g.id;

  const posts = (await api.getGroupPosts(g.id, { limit: 50, offset: 0 })).items || [];
  const canPost = g.official ? canOfficial : g.is_member;

  return `<div class="row" style="margin-bottom:12px">
    ${list.map((x) => `<button type="button" class="b ${x.id === g.id ? '' : 's'}" data-a="g" data-v="${x.id}">${esc(x.name)}</button>`).join('')}
    <button type="button" class="b s" data-a="newg">${canCreateGroup ? '＋ Create group' : '＋ Register a group'}</button>
  </div>
  <div class="card">
    <div class="row sp">
      <div>
        <h2>${esc(g.name)}</h2>
        <div class="mut sm">${esc(g.description)} ${g.official ? '' : '· ' + g.member_count + ' members'}</div>
      </div>
      ${
        g.official
          ? tag('Official', 'g')
          : g.is_member
            ? `<button type="button" class="b s" data-a="leave" data-v="${g.id}">Leave</button>`
            : `<button type="button" class="b" data-a="join" data-v="${g.id}">Join</button>`
      }
    </div>
    ${
      canPost
        ? `<label class="sr-only" for="gp">Group post</label>
           <textarea id="gp" rows="2" maxlength="500" placeholder="${g.official ? 'Post an official announcement…' : 'Share something with the group…'}"></textarea>
           <button type="button" class="b" data-a="post" data-v="${g.id}">Post</button>
           <div class="err" id="ge" role="alert"></div>`
        : `<div class="sm mut" style="margin-top:10px">${g.official ? 'Only college authorities can post here.' : 'Join this group to post.'}</div>`
    }
  </div>
  <div class="card">
    ${posts
      .map(
        (p) => `<div class="msg">
          <div class="row sp">
            <b>${esc(p.author_name)}${isAdmin({ role: p.author_role }) ? ' ' + tag('Admin', 'g') : ''}</b>
            ${p.author_id !== me.id ? `<button type="button" class="b d" data-a="rep" data-t="post" data-v="${p.id}">⚑ Report</button>` : ''}
          </div>
          <div>${esc(p.body)}</div>
        </div>`
      )
      .join('') || emptyState('No posts yet.')}
  </div>`;
}
