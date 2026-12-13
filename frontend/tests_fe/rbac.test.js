import { describe, expect, it } from 'vitest';
import { isAdmin, roleLabel } from '../src/lib/rbac.js';

describe('admin RBAC helpers', () => {
  it('identifies admin role vs regular user', () => {
    expect(isAdmin({ role: 'admin' })).toBe(true);
    expect(isAdmin({ role: 'admin_owner' })).toBe(true);
    expect(isAdmin({ role: 'user' })).toBe(false);
    expect(isAdmin(null)).toBe(false);
  });

  it('returns Admin label', () => {
    expect(roleLabel('admin')).toBe('Admin');
  });
});
