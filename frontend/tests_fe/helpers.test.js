import { describe, expect, it, vi, beforeEach } from 'vitest';
import { esc, safeHttpsUrl, toIntId } from '../src/lib/escape.js';
import { passwordChecks, unsafeHint } from '../src/lib/safety.js';
import { profileCompleteness } from '../src/lib/format.js';
import { api, mapStatusError, setCsrf } from '../src/services/api.js';

describe('escape & validation helpers', () => {
  it('escapes HTML special characters', () => {
    expect(esc('<script>"alert(\'x\')&</script>')).toBe(
      '&lt;script&gt;&quot;alert(&#39;x&#39;)&amp;&lt;/script&gt;'
    );
  });

  it('allows only https:// URLs', () => {
    expect(safeHttpsUrl('https://example.com/a.pdf')).toBe('https://example.com/a.pdf');
    expect(safeHttpsUrl('http://example.com/a.pdf')).toBe('');
    expect(safeHttpsUrl('javascript:alert(1)')).toBe('');
  });

  it('validates positive integer ids', () => {
    expect(toIntId('42')).toBe(42);
    expect(toIntId('0')).toBeNull();
    expect(toIntId('abc')).toBeNull();
  });
});

describe('safety & profile completeness helpers', () => {
  it('detects abusive words and links', () => {
    expect(unsafeHint('hello idiot')).toContain('abusive');
    expect(unsafeHint('visit https://evil.com')).toContain('Links');
    expect(unsafeHint('clean study message')).toBe('');
  });

  it('checks password strength rules', () => {
    const weak = passwordChecks('Priya@12', 'priya01', 'Priya Sharma');
    expect(weak.every((x) => x[1])).toBe(false);
    const strong = passwordChecks('Strong@99', 'priya01', 'Priya Sharma');
    expect(strong.every((x) => x[1])).toBe(true);
  });

  it('computes profile completeness', () => {
    const res = profileCompleteness({
      bio: 'Hi',
      interests: ['AI', 'ML', 'Code'],
      goals: ['GATE'],
      skills: [],
      looking_for: [],
    });
    expect(res.pct).toBe(60);
    expect(res.missing.length).toBe(2);
  });
});

describe('api.js status error mapping & headers', () => {
  beforeEach(() => {
    setCsrf('test-csrf-123');
    vi.restoreAllMocks();
  });

  it('maps HTTP status codes to clear messages', () => {
    expect(mapStatusError(401)).toContain('expired');
    expect(mapStatusError(403)).toContain('Not allowed');
    expect(mapStatusError(429)).toContain('wait');
    expect(mapStatusError(500)).toContain('Something went wrong');
    expect(mapStatusError(400, 'Custom server error')).toBe('Custom server error');
  });

  it('sends X-Campanio and X-CSRF-Token on POST and surfaces 409 needs_confirm', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: false,
      status: 409,
      json: async () => ({ needs_confirm: true, error: 'Looks like PII' }),
    });
    globalThis.fetch = fetchMock;

    await expect(api.sendMessage(5, { body: 'my otp 1234' })).rejects.toMatchObject({
      status: 409,
      data: { needs_confirm: true },
      message: 'Looks like PII',
    });

    const [, opts] = fetchMock.mock.calls[0];
    expect(opts.headers['X-Campanio']).toBe('1');
    expect(opts.headers['X-CSRF-Token']).toBe('test-csrf-123');
    expect(opts.credentials).toBe('include');
  });
});
