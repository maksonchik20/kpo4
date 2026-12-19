from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException

from contracts import Order, OrderRequest, PaymentRequested, PaymentResult, UserId
from database import connect, enqueue, initialize
from messaging import REQUESTS, RESULTS, run

DB_PATH = initialize("orders.db", """
    CREATE TABLE IF NOT EXISTS orders (
        id TEXT PRIMARY KEY,
        user_id INTEGER NOT NULL,
        amount INTEGER NOT NULL,
        description TEXT NOT NULL,
        status TEXT NOT NULL
    );
""")

app = FastAPI(title="ВышМаркет — Orders")


@app.post("/orders", status_code=201)
def create_order(user_id: UserId, request: OrderRequest) -> Order:
    order = Order(id=uuid4(), user_id=user_id, status="NEW", **request.model_dump())
    with connect(DB_PATH) as db:
        db.execute(
            "INSERT INTO orders VALUES (:id, :user_id, :amount, :description, :status)",
            order.model_dump(mode="json"),
        )
        enqueue(db, PaymentRequested(order_id=order.id, user_id=user_id, amount=order.amount))
    return order


@app.get("/orders")
def list_orders(user_id: UserId) -> list[Order]:
    with connect(DB_PATH) as db:
        rows = db.execute("SELECT * FROM orders WHERE user_id = ? ORDER BY rowid", (user_id,))
        return [Order(**row) for row in rows]


@app.get("/orders/{order_id}")
def get_order(user_id: UserId, order_id: UUID) -> Order:
    with connect(DB_PATH) as db:
        row = db.execute(
            "SELECT * FROM orders WHERE id = ? AND user_id = ?", (str(order_id), user_id),
        ).fetchone()
    if row is None:
        raise HTTPException(404, "Заказ не найден")
    return Order(**row)


def handle_result(event: PaymentResult) -> None:
    status = "FINISHED" if event.success else "CANCELLED"
    with connect(DB_PATH) as db:
        db.execute(
            "UPDATE orders SET status = ? WHERE id = ? AND status = 'NEW'",
            (status, str(event.order_id)),
        )


if __name__ == "__main__":
    run(DB_PATH, REQUESTS, RESULTS, PaymentResult, handle_result)
