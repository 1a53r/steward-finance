"""Validated CSV imports and illustrative debt-payoff calculations."""
import csv
import hashlib
import io
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

CENT = Decimal("0.01")

def money(value):
    clean = str(value).strip().replace("$", "").replace(",", "")
    if clean.startswith("(") and clean.endswith(")"):
        clean = "-" + clean[1:-1]
    try:
        result = Decimal(clean)
        if not result.is_finite() or abs(result) > Decimal("1000000000"):
            raise ValueError("Amount out of range")
        return result.quantize(CENT, rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError) as exc:
        raise ValueError("Invalid amount") from exc

def parse_date(value):
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y"):
        try:
            return datetime.strptime(str(value).strip(), fmt).date().isoformat()
        except ValueError:
            continue
    raise ValueError("Invalid date")

@dataclass(frozen=True)
class Batch:
    digest: str
    rows: tuple
    skipped: int

def parse_transactions(raw):
    if not raw or len(raw) > 5_000_000:
        raise ValueError("Provide a nonempty CSV under 5 MB.")
    try:
        body = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        body = raw.decode("latin-1")
    try:
        reader = csv.DictReader(io.StringIO(body), strict=True)
        keys = {key.strip().casefold(): key for key in reader.fieldnames or []}
        desc_key = next((keys[k] for k in ("merchant", "description", "memo") if k in keys), None)
        if "date" not in keys or "amount" not in keys or not desc_key:
            raise ValueError("CSV requires Date, Amount and Merchant or Description headers.")
        rows, skipped, accounts = [], 0, set()
        for n, row in enumerate(reader):
            if n >= 20_000:
                raise ValueError("Limit each import to 20,000 rows.")
            if "account" in keys:
                name = (row.get(keys["account"]) or "").strip()
                if name:
                    accounts.add(name)
            try:
                day = parse_date(row.get(keys["date"]))
                amount = money(row.get(keys["amount"]))
                memo = (row.get(desc_key) or "").strip()[:300]
                category = ((row.get(keys["category"]) or "").strip() if "category" in keys else "")
                category = (category or ("Income" if amount > 0 else "Expense"))[:80]
                rows.append((day, float(amount), category, memo))
            except ValueError:
                skipped += 1
        if len(accounts) > 1:
            raise ValueError("Filter the CSV to one source account before importing.")
        return Batch(hashlib.sha256(raw).hexdigest(), tuple(rows), skipped)
    except csv.Error as exc:
        raise ValueError("Malformed CSV.") from exc

def import_batch(conn, account_id, batch):
    if not batch.rows:
        return 0
    with conn:
        if not conn.execute("SELECT 1 FROM accounts WHERE id=?", (account_id,)).fetchone():
            raise ValueError("Unknown account")
        cursor = conn.execute("INSERT OR IGNORE INTO imports(account_id,digest) VALUES (?,?)",(account_id,batch.digest))
        if not cursor.rowcount:
            return 0
        conn.executemany("INSERT INTO transactions(account_id,date,amount,category,memo) VALUES(?,?,?,?,?)",
                         ((account_id,*row) for row in batch.rows))
    return len(batch.rows)

def safe_csv_text(value):
    if value is None:
        return ""
    s = str(value)
    return "'" + s if s.lstrip().startswith(("=", "+", "-", "@")) or s.startswith(("\t","\r","\n")) else s

def simulate_payoff(debts, extra_monthly, method):
    """Monthly APR/12 approximation with minimum-payment rollover, capped at 600 months."""
    extra = money(extra_monthly)
    if extra < 0 or not method.startswith(("Snowball","Avalanche")):
        raise ValueError("Invalid payoff inputs")
    ds = []
    for item in debts:
        bal, minimum, rate = money(item["balance"]), money(item["min_payment"]), money(item["rate"])
        if bal < 0 or minimum < 0 or not 0 <= rate <= 100:
            raise ValueError("Invalid debt inputs")
        ds.append({"balance": bal, "minimum": minimum, "rate": rate})
    budget = extra + sum((d["minimum"] for d in ds), Decimal(0))
    records = []
    for month in range(1, 601):
        active = [d for d in ds if d["balance"] > 0]
        if not active:
            break
        for d in active:
            d["balance"] += (d["balance"] * d["rate"] / 1200).quantize(CENT, rounding=ROUND_HALF_UP)
        pool = budget
        for d in active:
            payment = min(d["balance"], d["minimum"])
            d["balance"] -= payment
            pool -= payment
        active.sort(key=(lambda d: d["balance"]) if method.startswith("Snowball") else (lambda d: -d["rate"]))
        for d in active:
            payment = min(d["balance"], max(pool, Decimal(0)))
            d["balance"] -= payment
            pool -= payment
        records.append({"month": month, "total_payment": float(budget-pool),
                        "remaining_total": float(sum((d["balance"] for d in ds), Decimal(0)))})
    return records
