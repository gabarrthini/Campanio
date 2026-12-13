import { describe, expect, it } from 'vitest';
import { can, isAdmin, roleLabel } from '../src/lib/rbac.js';

describe('admin tier RBAC helpers', () => {
  it('identifies admin roles vs regular user', () => {
    expect(isAdmin({ role: 'admin_owner' })).toBe(true);
    expect(isAdmin({ role: 'admin_moderator' })).toBe(true);
    expect(isAdmin({ role: 'admin_publisher' })).toBe(true);
    expect(isAdmin({ role: 'user' })).toBe(false);
    expect(isAdmin(null)).toBe(false);
  });

  it('enforces tier permissions accurately', () => {
    const owner = { role: 'admin_owner' };
    const mod = { role: 'admin_moderator' };
    const pub = { role: 'admin_publisher' };

    expect(can(owner, 'owner_only')).toBe(true);
    expect(can(owner, 'decide_plans')).toBe(true);
    expect(can(owner, 'handle_reports')).toBe(true);

    expect(can(mod, 'handle_reports')).toBe(true);
    expect(can(mod, 'decide_group_requests')).toBe(true);
    expect(can(mod, 'decide_plans')).toBe(false);
    expect(can(mod, 'manage_official_group')).toBe(false);
    expect(can(mod, 'owner_only')).toBe(false);

    expect(can(pub, 'decide_plans')).toBe(true);
    expect(can(pub, 'decide_content')).toBe(true);
    expect(can(pub, 'manage_official_group')).toBe(true);
    expect(can(pub, 'handle_reports')).toBe(false);
    expect(can(pub, 'owner_only')).toBe(false);
  });

  it('formats role labels', () => {
    expect(roleLabel('admin_owner')).toBe('Owner');
    expect(roleLabel('admin_moderator')).toBe('Moderator');
    expect(roleLabel('admin_publisher')).toBe('Publisher');
  });
});
