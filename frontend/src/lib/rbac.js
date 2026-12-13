export function isAdmin(user) {
  const role = user && typeof user.role === 'string' ? user.role : '';
  return role === 'admin' || role.startsWith('admin_');
}

export function roleLabel() {
  return 'Admin';
}
