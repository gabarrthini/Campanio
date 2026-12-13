export const PERMISSIONS = {
  admin_owner: new Set(['*']),
  admin_moderator: new Set([
    'view_queue',
    'handle_reports',
    'decide_group_requests',
    'warn_user',
    'ban_user',
    'restore_user',
    'view_user_warnings',
    'view_user_ratings',
  ]),
  admin_publisher: new Set([
    'view_queue',
    'decide_plans',
    'decide_content',
    'manage_official_group',
  ]),
};

const ROLE_LABELS = {
  admin_owner: 'Owner',
  admin_moderator: 'Moderator',
  admin_publisher: 'Publisher',
};

export function isAdmin(user) {
  return Boolean(user && typeof user.role === 'string' && user.role.startsWith('admin_'));
}

export function can(user, perm) {
  if (!isAdmin(user)) return false;
  const allowed = PERMISSIONS[user.role];
  if (!allowed) return false;
  return allowed.has('*') || allowed.has(perm);
}

export function roleLabel(role) {
  return ROLE_LABELS[role] || 'Admin';
}
