import Database from 'better-sqlite3';
import path from 'path';

const db = new Database(path.join(process.cwd(), 'demo.db'));

db.exec(`
  CREATE TABLE IF NOT EXISTS studies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT
  );
  CREATE TABLE IF NOT EXISTS sites (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    study_id INTEGER,
    name TEXT,
    pi_name TEXT,
    pi_email TEXT,
    module2_status TEXT DEFAULT 'pending'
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
    tmf_path TEXT
  );
`);

// Seed demo data
db.prepare('INSERT OR IGNORE INTO studies (id, name) VALUES (1, ?)').run('Phoenix Trial 001');
db.prepare(`
  INSERT OR IGNORE INTO sites (id, study_id, name, pi_name, pi_email)
  VALUES (1, 1, ?, ?, ?)
`).run('General Hospital Site A', 'Dr. Jane Smith', 'jane@hospital.com');

export default db;