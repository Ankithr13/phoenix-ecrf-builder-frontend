/**
 * Database Layer (better-sqlite3)
 * --------------------------------
 * Ported from phoenix-demo/db.js → TypeScript singleton
 *
 * Tables:
 *  - studies        — clinical trials
 *  - sites          — clinical sites (matched)
 *  - documents      — uploaded docs, tracked through DocuSign lifecycle
 *  - delegations    — when a site delegates signing to another person
 */

import Database from 'better-sqlite3';
import path from 'path';

// Store the DB in the project root (gitignored in production)
const DB_PATH = path.resolve(process.cwd(), 'phoenix.db');

// Singleton — only one connection per process
let _db: Database.Database | null = null;

export function getDb(): Database.Database {
  if (!_db) {
    _db = new Database(DB_PATH);
    _db.pragma('journal_mode = WAL');
    bootstrap(_db);
  }
  return _db;
}

// ── Schema ───────────────────────────────────────────────────────────────────

function bootstrap(db: Database.Database) {
  db.exec(`
    CREATE TABLE IF NOT EXISTS studies (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      name TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS sites (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      study_id INTEGER,
      name TEXT NOT NULL,
      pi_name TEXT,
      pi_email TEXT,
      location TEXT DEFAULT '',
      match_score INTEGER DEFAULT 0,
      cda_status TEXT DEFAULT 'pending',
      questionnaire_status TEXT DEFAULT 'pending',
      module2_status TEXT DEFAULT 'pending',
      FOREIGN KEY (study_id) REFERENCES studies(id)
    );

    CREATE TABLE IF NOT EXISTS documents (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      study_id INTEGER,
      site_id INTEGER,
      file_name TEXT,
      file_path TEXT,
      doc_type TEXT DEFAULT 'general',
      envelope_id TEXT,
      status TEXT DEFAULT 'pending',
      tmf_path TEXT,
      created_at TEXT DEFAULT (datetime('now')),
      updated_at TEXT DEFAULT (datetime('now')),
      FOREIGN KEY (study_id) REFERENCES studies(id),
      FOREIGN KEY (site_id) REFERENCES sites(id)
    );

    CREATE TABLE IF NOT EXISTS delegations (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      document_id INTEGER,
      delegate_name TEXT,
      delegate_email TEXT,
      role TEXT,
      created_at TEXT DEFAULT (datetime('now')),
      FOREIGN KEY (document_id) REFERENCES documents(id)
    );
  `);

  // ── Seed data (matches the mock data currently in page.tsx) ──────────────
  const hasStudy = db.prepare('SELECT id FROM studies WHERE id = 1').get();
  if (!hasStudy) {
    db.prepare('INSERT INTO studies (id, name) VALUES (?, ?)').run(1, 'Protocol PX-2026');

    const insertSite = db.prepare(`
      INSERT OR IGNORE INTO sites (id, study_id, name, pi_name, pi_email, location, match_score)
      VALUES (?, ?, ?, ?, ?, ?, ?)
    `);
    insertSite.run(1, 1, 'Mayo Clinic', 'Dr. Sarah Jenkins', 'sarah.jenkins@mayo.edu', 'Rochester, MN', 94);
    insertSite.run(2, 1, 'MD Anderson', 'Dr. James Aris', 'james.aris@mdanderson.org', 'Houston, TX', 88);
    insertSite.run(3, 1, 'Johns Hopkins', 'Dr. Linda Wu', 'linda.wu@jhmi.edu', 'Baltimore, MD', 82);
  }
}

// ── Typed helpers ────────────────────────────────────────────────────────────

export interface SiteRow {
  id: number;
  study_id: number;
  name: string;
  pi_name: string;
  pi_email: string;
  location: string;
  match_score: number;
  cda_status: string;
  questionnaire_status: string;
  module2_status: string;
}

export interface DocumentRow {
  id: number;
  study_id: number;
  site_id: number;
  file_name: string;
  file_path: string;
  doc_type: string;
  envelope_id: string | null;
  status: string;
  tmf_path: string | null;
  created_at: string;
  updated_at: string;
}

export function getSite(siteId: number): SiteRow | undefined {
  return getDb().prepare('SELECT * FROM sites WHERE id = ?').get(siteId) as SiteRow | undefined;
}

export function getSiteDocuments(siteId: number): DocumentRow[] {
  return getDb().prepare('SELECT * FROM documents WHERE site_id = ?').all(siteId) as DocumentRow[];
}

export function getDocumentByEnvelopeId(envelopeId: string): DocumentRow | undefined {
  return getDb()
    .prepare('SELECT * FROM documents WHERE envelope_id = ?')
    .get(envelopeId) as DocumentRow | undefined;
}

export function insertDocument(params: {
  studyId: number;
  siteId: number;
  fileName: string;
  filePath: string;
  docType: string;
}): number {
  const result = getDb()
    .prepare(
      'INSERT INTO documents (study_id, site_id, file_name, file_path, doc_type) VALUES (?, ?, ?, ?, ?)',
    )
    .run(params.studyId, params.siteId, params.fileName, params.filePath, params.docType);
  return Number(result.lastInsertRowid);
}

export function updateDocumentEnvelope(docId: number, envelopeId: string) {
  getDb()
    .prepare("UPDATE documents SET envelope_id = ?, status = 'sent', updated_at = datetime('now') WHERE id = ?")
    .run(envelopeId, docId);
}

export function markDocumentCompleted(docId: number, tmfPath: string) {
  getDb()
    .prepare("UPDATE documents SET status = 'completed', tmf_path = ?, updated_at = datetime('now') WHERE id = ?")
    .run(tmfPath, docId);
}

export function updateSiteCdaStatus(siteId: number, status: string) {
  getDb()
    .prepare('UPDATE sites SET cda_status = ? WHERE id = ?')
    .run(status, siteId);
}

export function updateSiteModule2Status(siteId: number, status: string) {
  getDb().prepare('UPDATE sites SET module2_status = ? WHERE id = ?').run(status, siteId);
}
