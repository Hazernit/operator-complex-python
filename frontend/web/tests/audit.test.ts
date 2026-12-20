import { describe, expect, it } from 'vitest';
import { parseAudit, parseCatalog } from '../src/data/recordings';

const report = {
  schemaVersion: 1, storage: 'mcap', sha256: 'a'.repeat(64), consistent: false,
  readMessages: 420, metadataMessages: 420, topicMessages: 420, fileMessages: 840,
};

describe('reconciliation of rosbag2 messages', () => {
  it('distinguishes read, topic and file counts without rewriting them', () => {
    const catalog = parseCatalog({ schemaVersion: 1, recordings: [], audits: [report] });
    expect(catalog.audits).toEqual([report]);
    expect(parseAudit({ ...report, storage: 'sqlite3', fileMessages: 420, consistent: true }).consistent).toBe(true);
  });

  it.each([{ consistent: true }, { readMessages: false }, { readMessages: -1 }, { topicMessages: '420' },
    { fileMessages: 2 ** 53 }, { sha256: 'x' }, { schemaVersion: true }, { path: '/private' }])(
    'rejects invalid counts, new fields and inconsistent status %j', change => {
      expect(() => parseAudit({ ...report, ...change })).toThrow();
    });
});
