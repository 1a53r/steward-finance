-- SQLite schema for local budgeting app

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS accounts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  type TEXT DEFAULT 'cash', -- cash, checking, credit
  starting_balance REAL DEFAULT 0.0
);

CREATE TABLE IF NOT EXISTS transactions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  account_id INTEGER,
  date TEXT NOT NULL,
  amount REAL NOT NULL,
  category TEXT,
  memo TEXT,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY(account_id) REFERENCES accounts(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS bills (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  amount REAL NOT NULL,
  due_day INTEGER, -- day of month 1-31, or null for date-based
  next_due TEXT, -- ISO date for next due
  recurring TEXT, -- e.g., 'monthly','weekly','yearly', or NULL
  pay_account_id INTEGER,
  autopay INTEGER DEFAULT 0, -- 0 = off, 1 = record-only marker
  notes TEXT,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY(pay_account_id) REFERENCES accounts(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS debts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  balance REAL NOT NULL,
  rate REAL DEFAULT 0.0, -- APR as percent
  min_payment REAL DEFAULT 0,
  account_id INTEGER,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY(account_id) REFERENCES accounts(id) ON DELETE SET NULL
);
CREATE TABLE IF NOT EXISTS imports (
  account_id INTEGER NOT NULL REFERENCES accounts(id),
  digest TEXT NOT NULL,
  PRIMARY KEY (account_id, digest)
);
