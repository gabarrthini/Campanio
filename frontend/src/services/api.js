const API_BASE = (import.meta.env?.VITE_API_BASE || '').replace(/\/+$/, '');
const apiUrl = (path) => `${API_BASE}${path}`;

let csrfToken = null;
const inFlightGets = new Map();
let onUnauthorized = null;

export function setUnauthorizedHandler(fn) {
  onUnauthorized = fn;
}

export function mapStatusError(status, serverMsg) {
  if (serverMsg) return serverMsg;
  if (status === 400) return 'Please check your input and try again.';
  if (status === 401) return 'Your session has expired. Please log in again.';
  if (status === 403) return 'Not allowed.';
  if (status === 404) return 'Not found.';
  if (status === 409) return 'This action conflicts with existing data.';
  if (status === 423 || status === 429) return 'Too many requests. Please wait a moment and try again.';
  if (status >= 500) return 'Something went wrong, try again.';
  return `Request failed (${status})`;
}

export async function ensureCsrf() {
  if (csrfToken) return csrfToken;
  const res = await fetch(apiUrl('/api/csrf'), { credentials: 'include' });
  const data = await res.json().catch(() => ({}));
  csrfToken = data.csrf_token || null;
  return csrfToken;
}

export function setCsrf(token) {
  csrfToken = token || null;
}

async function req(method, path, body) {
  const upper = method.toUpperCase();
  if (upper === 'GET' && inFlightGets.has(path)) {
    return inFlightGets.get(path);
  }

  const run = async () => {
    const headers = {};
    if (upper !== 'GET' && upper !== 'HEAD') {
      await ensureCsrf();
      headers['X-Campanio'] = '1';
      if (csrfToken) headers['X-CSRF-Token'] = csrfToken;
    }
    const opts = { method: upper, headers, credentials: 'include' };
    if (body !== undefined) {
      headers['Content-Type'] = 'application/json';
      opts.body = JSON.stringify(body);
    }

    let res = await fetch(apiUrl(path), opts);
    let data = await res.json().catch(() => ({}));

    if (res.status === 403 && data.error && data.error.includes('CSRF') && upper !== 'GET') {
      csrfToken = null;
      await ensureCsrf();
      headers['X-CSRF-Token'] = csrfToken;
      res = await fetch(apiUrl(path), opts);
      data = await res.json().catch(() => ({}));
    }

    if (!res.ok) {
      if (res.status === 401 && path !== '/api/login' && path !== '/api/me' && onUnauthorized) {
        onUnauthorized();
      }
      const err = new Error(mapStatusError(res.status, data.error));
      err.status = res.status;
      err.data = data;
      throw err;
    }

    if (data && data.csrf_token) csrfToken = data.csrf_token;
    return data;
  };

  if (upper === 'GET') {
    const p = run().finally(() => inFlightGets.delete(path));
    inFlightGets.set(path, p);
    return p;
  }
  return run();
}

const qs = (params = {}) => {
  const s = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') s.set(k, String(v));
  });
  const str = s.toString();
  return str ? `?${str}` : '';
};

export const api = {
  ensureCsrf,
  setCsrf,
  // Auth & Account
  register: (payload) => req('POST', '/api/register', payload),
  login: (payload) => req('POST', '/api/login', payload),
  logout: () => req('POST', '/api/logout'),
  getMe: () => req('GET', '/api/me'),
  patchMe: (payload) => req('PATCH', '/api/me', payload),
  deleteMe: (password) => req('DELETE', '/api/me', { password }),
  changePassword: (payload) => req('POST', '/api/me/password', payload),
  panic: () => req('POST', '/api/me/panic'),
  // People
  getPeople: (params) => req('GET', `/api/people${qs(params)}`),
  getPerson: (id) => req('GET', `/api/people/${Number(id)}`),
  getPersonByUsername: (username) =>
    req('GET', `/api/people/by-username/${encodeURIComponent(username)}`),
  // Connections & Blocks
  connect: (id) => req('POST', `/api/connect/${Number(id)}`),
  acceptConnect: (id) => req('POST', `/api/connect/${Number(id)}/accept`),
  declineConnect: (id) => req('POST', `/api/connect/${Number(id)}/decline`),
  removeConnection: (id) => req('DELETE', `/api/connect/${Number(id)}`),
  getRequests: (params) => req('GET', `/api/requests${qs(params)}`),
  getConnections: (params) => req('GET', `/api/connections${qs(params)}`),
  blockUser: (id) => req('POST', `/api/block/${Number(id)}`),
  unblockUser: (id) => req('DELETE', `/api/block/${Number(id)}`),
  getBlocks: (params) => req('GET', `/api/blocks${qs(params)}`),
  getSafety: () => req('GET', '/api/safety'),
  // Messages, Notifications, Ratings
  getMessages: (id, params) => req('GET', `/api/messages/${Number(id)}${qs(params)}`),
  sendMessage: (id, payload) => req('POST', `/api/messages/${Number(id)}`, payload),
  getNotifications: (params) => req('GET', `/api/notifications${qs(params)}`),
  markNotificationsRead: () => req('POST', '/api/notifications/read'),
  rateUser: (id, stars) => req('POST', `/api/ratings/${Number(id)}`, { stars: Number(stars) }),
  // Groups & Circles & Feed
  getGroups: (params) => req('GET', `/api/groups${qs(params)}`),
  createGroup: (payload) => req('POST', '/api/groups', payload),
  joinGroup: (id) => req('POST', `/api/groups/${Number(id)}/join`),
  leaveGroup: (id) => req('POST', `/api/groups/${Number(id)}/leave`),
  getGroupPosts: (id, params) => req('GET', `/api/groups/${Number(id)}/posts${qs(params)}`),
  createGroupPost: (id, body) => req('POST', `/api/groups/${Number(id)}/posts`, { body }),
  createGroupRequest: (payload) => req('POST', '/api/group-requests', payload),
  getCircles: (params) => req('GET', `/api/circles${qs(params)}`),
  createCircle: (payload) => req('POST', '/api/circles', payload),
  joinCircle: (id) => req('POST', `/api/circles/${Number(id)}/join`),
  getCirclePosts: (id, params) => req('GET', `/api/circles/${Number(id)}/posts${qs(params)}`),
  createCirclePost: (id, body) => req('POST', `/api/circles/${Number(id)}/posts`, { body }),
  updateCircleProgress: (id, progress) =>
    req('PATCH', `/api/circles/${Number(id)}/progress`, { progress: Number(progress) }),
  createHighlight: (payload) => req('POST', '/api/highlights', payload),
  deleteHighlight: (id) => req('DELETE', `/api/highlights/${Number(id)}`),
  getFeed: () => req('GET', '/api/feed'),
  // Plans, Content, Reports
  getPlans: (params) => req('GET', `/api/plans${qs(params)}`),
  createPlan: (payload) => req('POST', '/api/plans', payload),
  subscribePlan: (id) => req('POST', `/api/plans/${Number(id)}/subscribe`),
  getContent: (params) => req('GET', `/api/content${qs(params)}`),
  createContent: (payload) => req('POST', '/api/content', payload),
  createReport: (payload) => req('POST', '/api/reports', payload),
  // Admin
  adminSummary: () => req('GET', '/api/admin/summary'),
  adminQueue: () => req('GET', '/api/admin/queue'),
  adminUsers: (params) => req('GET', `/api/admin/users${qs(params)}`),
  adminUserWarnings: (id) => req('GET', `/api/admin/users/${Number(id)}/warnings`),
  adminUserRatings: (id) => req('GET', `/api/admin/users/${Number(id)}/ratings`),
  adminAuditLog: (params) => req('GET', `/api/admin/audit-log${qs(params)}`),
  adminDecidePlan: (id, action) => req('POST', `/api/admin/plans/${Number(id)}`, { action }),
  adminDecideContent: (id, action) => req('POST', `/api/admin/content/${Number(id)}`, { action }),
  adminDecideGroupReq: (id, action) =>
    req('POST', `/api/admin/group-requests/${Number(id)}`, { action }),
  adminHandleReport: (id, action) => req('POST', `/api/admin/reports/${Number(id)}`, { action }),
  adminWarnUser: (id, reason) => req('POST', `/api/admin/users/${Number(id)}/warn`, { reason }),
  adminBanUser: (id) => req('POST', `/api/admin/users/${Number(id)}/ban`),
  adminRestoreUser: (id) => req('POST', `/api/admin/users/${Number(id)}/restore`),
  adminRemoveUser: (id) => req('DELETE', `/api/admin/users/${Number(id)}`),
  adminDeleteGroup: (id) => req('DELETE', `/api/admin/groups/${Number(id)}`),
};
