import streamlit as st
import pandas as pd
import sqlite3
from datetime import datetime, date, timedelta
import matplotlib.pyplot as plt
from pathlib import Path
from contextlib import closing
from core import parse_transactions, import_batch, simulate_payoff, safe_csv_text

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "data" / "steward_finance.db"

# ---------- DB helpers ----------
def get_conn():
    conn = sqlite3.connect(DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES|sqlite3.PARSE_COLNAMES)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with closing(get_conn()) as conn, conn:
        conn.executescript((ROOT / "schema.sql").read_text(encoding="utf-8"))

def query_df(sql, params=()):
    conn = get_conn()
    df = pd.read_sql_query(sql, conn, params=params)
    conn.close()
    return df

def execute(sql, params=()):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(sql, params)
    conn.commit()
    last = cur.lastrowid
    conn.close()
    return last

def load_transactions_view():
    st.subheader("Add transaction")
    accounts = query_df("SELECT * FROM accounts")
    if accounts.empty:
        st.warning("Add an account first in Accounts.")
        return

    acct_map = {row['name']: int(row['id']) for _, row in accounts.iterrows()}

    with st.form("add_tx"):
        acct_name = st.selectbox("Account", list(acct_map.keys()))
        date_input = st.date_input("Date", value=date.today())
        amt = st.number_input("Amount (positive = deposit, negative = spend)", value=0.0, step=1.0)
        cat = st.text_input("Category (e.g., groceries, rent)")
        memo = st.text_input("Memo")
        if st.form_submit_button("Add Transaction"):
            execute("INSERT INTO transactions (account_id, date, amount, category, memo) VALUES (?, ?, ?, ?, ?)",
                    (acct_map[acct_name], date_input.isoformat(), amt, cat, memo))
            st.success("Transaction added")

    st.markdown("---")
    st.subheader("Import Transactions (CSV)")

    st.caption("Import a CSV with Date, Amount and Merchant (or Description). Optional Account and Category headers support filtered exports. Select one destination account; do not mix source accounts.")
    up = st.file_uploader("Choose CSV file", type=["csv"])
    if up is not None:
        try:
            batch = parse_transactions(up.getvalue())
        except ValueError as exc:
            st.error(str(exc))
            batch = None
        if batch is not None:
            st.info(f"{len(batch.rows)} valid rows; {batch.skipped} rejected rows.")
            st.dataframe(pd.DataFrame(batch.rows, columns=["Date", "Amount", "Category", "Memo"]).head(15))
            acct_name_imp = st.selectbox("Import into account", list(acct_map.keys()), key="acct_import")
            if st.button("Confirm import", disabled=not batch.rows):
                with closing(get_conn()) as conn:
                    inserted = import_batch(conn, int(acct_map[acct_name_imp]), batch)
                if inserted == 0:
                    st.warning("This exact file was already imported into this account.")
                else:
                    st.success(f"Imported {inserted} transactions.")
    st.markdown("---")
    st.subheader("Transactions (recent)")
    txs = query_df("SELECT t.id, a.name as account, date, amount, category, memo FROM transactions t LEFT JOIN accounts a ON t.account_id = a.id ORDER BY date DESC LIMIT 200")
    st.dataframe(txs)

    if not txs.empty:
        export = txs.copy()
        for col in ("account", "category", "memo"):
            export[col] = export[col].map(safe_csv_text)
        st.download_button("Export recent transactions CSV", export.to_csv(index=False).encode("utf-8"), "transactions.csv", "text/csv")


# ---------- App layout ----------
st.set_page_config(page_title="Steward Finance", layout="wide")
init_db()

st.title("Steward Finance")
st.caption("Local-first budgeting and financial stewardship | No bank connectivity or payments")

menu = st.sidebar.selectbox("Menu", ["Overview", "Accounts", "Transactions", "Bills", "Debts & Payoff", "Settings"])

# ---------- Overview ----------
if menu == "Overview":
    st.header("Overview")
    accounts = query_df("SELECT * FROM accounts")
    if accounts.empty:
        st.info("No accounts yet. Go to Accounts to add one.")
    else:
        st.subheader("Accounts and Balances")
        balances = []
        for _, a in accounts.iterrows():
            tx = query_df("SELECT COALESCE(SUM(amount),0) as bal FROM transactions WHERE account_id = ?", (a["id"],))
            bal = float(tx.loc[0, "bal"]) + float(a["starting_balance"])
            balances.append({"account": a["name"], "type": a["type"], "balance": bal})
        bal_df = pd.DataFrame(balances).set_index("account")
        st.table(bal_df.style.format({"balance":"${:,.2f}"}))

        # Cashflow last 90 days
        st.subheader("Cashflow (last 90 days)")
        txs = query_df("SELECT date, amount, category FROM transactions WHERE date >= ? ORDER BY date ASC", ((date.today() - timedelta(days=90)).isoformat(),))
        if txs.empty:
            st.write("No transactions in the last 90 days.")
        else:
            txs['date'] = pd.to_datetime(txs['date'])
            agg = txs.groupby(txs['date'].dt.to_period("W"))["amount"].sum().to_frame()
            fig, ax = plt.subplots()
            agg['amount'].plot(kind='bar', ax=ax)
            ax.set_ylabel("Net amount ($)")
            st.pyplot(fig)
            plt.close(fig)

# ---------- Accounts ----------
if menu == "Accounts":
    st.header("Accounts")
    st.subheader("Add account")
    with st.form("add_account"):
        name = st.text_input("Account name")
        a_type = st.selectbox("Type", ["checking", "savings", "credit", "cash"])
        start_bal = st.number_input("Starting balance", value=0.0, step=1.0)
        if st.form_submit_button("Add"):
            if not name.strip():
                st.warning("Enter an account name.")
            elif not query_df("SELECT id FROM accounts WHERE name = ?", (name.strip(),)).empty:
                st.warning("Choose a unique account name.")
            else:
                execute("INSERT INTO accounts (name, type, starting_balance) VALUES (?, ?, ?)", (name.strip(), a_type, start_bal))
                st.success("Account added")
    st.subheader("Existing accounts")
    accounts = query_df("SELECT * FROM accounts")
    st.table(accounts)

# ---------- Transactions ----------
if menu == "Transactions":
    st.header("Transactions")
    load_transactions_view()

# ---------- Bills ----------
if menu == "Bills":
    st.header("Bills & Reminders")
    st.subheader("Add bill")
    accounts = query_df("SELECT * FROM accounts")
    acct_opts = ["(none)"] + list(accounts['name'])
    with st.form("add_bill"):
        bname = st.text_input("Bill name (e.g., internet)")
        bamount = st.number_input("Amount", value=0.0, step=1.0)
        due_day = st.number_input("Due day of month (1-31, optional)", min_value=1, max_value=31, value=1)
        recurring = st.selectbox("Recurring", ["monthly", "weekly", "yearly", "none"])
        pay_acc = st.selectbox("Pay from account", acct_opts)
        autopay = st.checkbox("Mark as autopay (no actual payments will be processed by this app)")
        next_due = st.date_input("Next due date", value=date.today())
        notes = st.text_area("Notes")
        if st.form_submit_button("Add bill"):
            pay_id = None if pay_acc == "(none)" else int(accounts[accounts['name'] == pay_acc]['id'].iloc[0])
            execute("INSERT INTO bills (name, amount, due_day, next_due, recurring, pay_account_id, autopay, notes) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (bname, bamount, int(due_day), next_due.isoformat(), (recurring if recurring != "none" else None), pay_id, int(autopay), notes))
            st.success("Bill added")

    st.subheader("Upcoming bills (next 30 days)")
    bills = query_df("SELECT b.*, a.name as account_name FROM bills b LEFT JOIN accounts a ON b.pay_account_id = a.id")
    if bills.empty:
        st.write("No bills set up.")
    else:
        bills['next_due'] = pd.to_datetime(bills['next_due'])
        upcoming = bills[bills['next_due'] <= pd.Timestamp(date.today() + timedelta(days=30))]
        st.table(upcoming[['name', 'amount', 'next_due', 'recurring', 'account_name', 'notes']])

# ---------- Debts & Payoff ----------
if menu == "Debts & Payoff":
    st.header("Debts and Payoff Planner")
    st.subheader("Add debt")
    with st.form("add_debt"):
        dname = st.text_input("Debt name (e.g., credit card)")
        dbal = st.number_input("Balance", min_value=0.0, value=0.0, step=1.0)
        drate = st.number_input("APR (%)", min_value=0.0, max_value=100.0, value=0.0, step=0.01)
        dmin = st.number_input("Minimum payment", min_value=0.0, value=0.0, step=1.0)
        if st.form_submit_button("Add debt"):
            execute("INSERT INTO debts (name, balance, rate, min_payment) VALUES (?, ?, ?, ?)", (dname, dbal, drate, dmin))
            st.success("Debt added")

    debts = query_df("SELECT * FROM debts")
    st.subheader("Your debts")
    st.table(debts[['name', 'balance', 'rate', 'min_payment']])

    if not debts.empty:
        st.subheader("Payoff simulation")
        extra = st.number_input("Extra monthly budget available for debt payoff (beyond min payments)", min_value=0.0, value=0.0, step=10.0)
        method = st.selectbox("Method", ["Snowball (smallest balance first)", "Avalanche (highest APR first)"])
        st.caption("Illustrative monthly-interest model; excludes fees, new spending, and lender-specific payment rules.")
        sim = pd.DataFrame(simulate_payoff(debts.to_dict(orient="records"), extra, method))
        if sim.empty:
            st.write("Already paid off or no debts.")
        else:
            st.line_chart(sim.set_index('month')['remaining_total'])
            if sim["remaining_total"].iloc[-1] > 0:
                st.warning("Not paid off within the 600-month model horizon; review payment assumptions.")
            else:
                st.write("Estimated months to payoff:", sim["month"].iloc[-1])
            st.table(sim.tail(5))

# ---------- Settings ----------
if menu == "Settings":
    st.header("Settings & Export")
    st.subheader("Database")
    st.write("Local DB:", DB_PATH)
    st.warning("The database contains any financial information you enter. Keep backups private.")
    st.download_button("Download local database backup", DB_PATH.read_bytes(), "steward_finance.db")
    st.caption("The app does not delete data. Back up your local database outside this repository. Never commit it.")
