# Steward Finance

**Author:** Louis Maldonado · [ORCID iD: 0009-0004-7708-6356](https://orcid.org/0009-0004-7708-6356)

**Local-first personal budgeting and financial stewardship · Python · Streamlit · SQLite**

A sanitized public edition of a private desktop budgeting application originally developed in October 2025. This AI-assisted release adapts the original application's account ledger, transaction import, cash-flow dashboard, recurring bill tracker and illustrative debt payoff planner. The private database, personal financial information, and account identifiers were not included.

## Design

- Local web dashboard bound to `127.0.0.1`; no banking APIs, credential collection, payment execution, or outbound financial-data integration.
- SQLite persistence with parameterized queries, per-connection foreign keys, and exact-import replay prevention.
- CSV preview and explicit confirmation; select one account per file. Import date, sign, category, and merchant/description with malformed rows counted. A synthetic sample appears in `examples/`.
- Debt snowball and avalanche estimates with minimum-payment rollover and a 600-month limit. The model is illustrative, using APR/12 and not lender-specific interest or minimum-payment rules.
- Local export with spreadsheet-formula guards for text fields. Database files, CSV exports, virtual environments, and credentials are excluded from source control by default.

## Run locally

Use Python 3.10 or newer. In a fresh virtual environment:

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address 127.0.0.1
```

Open the local URL displayed by Streamlit. Start with an empty ledger; add a fictitious account and import the provided synthetic CSV. No account sync is needed. Typical finance exports may be filtered to a single account before import.

```sh
python -m unittest -v test_core test_app
```

The tests use synthetic fixtures and a disposable SQLite database.

## Privacy and limits

Only synthetic values are committed. Exports stay on your machine; never commit real statements, database files, or screenshots. Loopback binding is not authentication or encryption, and the database is not encrypted by this application. Protect the host and backups. The exact-byte import fingerprint rejects repeat files, not overlapping transactions from differently exported files; preview carefully and reconcile. Regular entries use SQLite REAL for compatibility with the original prototype; this is not an accounting-grade ledger. The bill reminder marker does not authorize or perform payments. This portfolio project is for education and personal experimentation, not financial advice.

## Faith and stewardship

My faith in the Father and the teachings of His Son inform this project's purpose: keep an honest account of entrusted resources, plan diligently, exercise restraint, and use technology to serve people (Luke 16:10; Proverbs 21:5). Privacy and human decision authority are practical expressions of stewardship.

## Other engineering work

- [Cybersecurity Engineering Portfolio](https://github.com/1a53r/cybersecurity-engineering-portfolio)
- [AI Agent Security Assessment](https://github.com/1a53r/ai-agent-security-assessment)
