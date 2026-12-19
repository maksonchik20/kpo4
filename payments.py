from fastapi import FastAPI, HTTPException

from contracts import MAX_AMOUNT, Account, PaymentRequested, PaymentResult, TopUp, UserId
from database import connect, enqueue, initialize
from messaging import REQUESTS, RESULTS, run

DB_PATH = initialize("payments.db", """
    CREATE TABLE IF NOT EXISTS accounts (
        user_id INTEGER PRIMARY KEY,
        balance INTEGER NOT NULL DEFAULT 0 CHECK (balance >= 0)
    );
    CREATE TABLE IF NOT EXISTS inbox (order_id TEXT PRIMARY KEY);
""")

app = FastAPI(title="ВышМаркет — Payments")


@app.post("/accounts", status_code=201)
def create_account(user_id: UserId) -> Account:
    with connect(DB_PATH) as db:
        created = db.execute("INSERT OR IGNORE INTO accounts (user_id) VALUES (?)", (user_id,))
        if not created.rowcount:
            raise HTTPException(409, "Счёт уже существует")
    return Account(user_id=user_id, balance=0)


@app.get("/accounts")
def get_account(user_id: UserId) -> Account:
    with connect(DB_PATH) as db:
        row = db.execute("SELECT balance FROM accounts WHERE user_id = ?", (user_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Счёт не найден")
    return Account(user_id=user_id, balance=row["balance"])


@app.post("/accounts/top-up")
def top_up(user_id: UserId, payment: TopUp) -> Account:
    with connect(DB_PATH) as db:
        row = db.execute(
            "UPDATE accounts SET balance = balance + ? "
            "WHERE user_id = ? AND balance <= ? RETURNING balance",
            (payment.amount, user_id, MAX_AMOUNT - payment.amount),
        ).fetchone()
        if row is None:
            if not db.execute("SELECT 1 FROM accounts WHERE user_id = ?", (user_id,)).fetchone():
                raise HTTPException(404, "Счёт не найден")
            raise HTTPException(409, "Превышен максимальный баланс")
    return Account(user_id=user_id, balance=row["balance"])


def handle_payment(event: PaymentRequested) -> None:
    with connect(DB_PATH) as db:
        inserted = db.execute("INSERT OR IGNORE INTO inbox (order_id) VALUES (?)", (str(event.order_id),))
        if not inserted.rowcount:
            return
        debit = db.execute(
            "UPDATE accounts SET balance = balance - ? WHERE user_id = ? AND balance >= ?",
            (event.amount, event.user_id, event.amount),
        )
        enqueue(db, PaymentResult(order_id=event.order_id, success=debit.rowcount == 1))


if __name__ == "__main__":
    run(DB_PATH, RESULTS, REQUESTS, PaymentRequested, handle_payment)
