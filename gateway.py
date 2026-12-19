from uuid import UUID

import httpx
from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel

from contracts import Account, Order, OrderRequest, TopUp, UserId

ORDERS = "http://orders:8000/orders"
ACCOUNTS = "http://payments:8000/accounts"
app = FastAPI(title="ВышМаркет", description="Суммы в копейках.")


def forward(method: str, url: str, user_id: int, body: BaseModel | None = None):
    try:
        response = httpx.request(
            method, url, params={"user_id": user_id},
            json=body.model_dump() if body else None, timeout=10,
        )
    except httpx.TimeoutException as error:
        raise HTTPException(504, "Сервис не ответил вовремя") from error
    except httpx.RequestError as error:
        raise HTTPException(503, "Сервис недоступен") from error
    return Response(response.content, response.status_code, media_type=response.headers.get("content-type"))


@app.post("/accounts", tags=["Счёт"], response_model=Account, status_code=201)
def create_account(user_id: UserId):
    return forward("POST", ACCOUNTS, user_id)


@app.post("/accounts/top-up", tags=["Счёт"], response_model=Account)
def top_up(user_id: UserId, payment: TopUp):
    return forward("POST", f"{ACCOUNTS}/top-up", user_id, payment)


@app.get("/accounts", tags=["Счёт"], response_model=Account)
def get_account(user_id: UserId):
    return forward("GET", ACCOUNTS, user_id)


@app.post("/orders", tags=["Заказы"], response_model=Order, status_code=201)
def create_order(user_id: UserId, order: OrderRequest):
    return forward("POST", ORDERS, user_id, order)


@app.get("/orders", tags=["Заказы"], response_model=list[Order])
def list_orders(user_id: UserId):
    return forward("GET", ORDERS, user_id)


@app.get("/orders/{order_id}", tags=["Заказы"], response_model=Order)
def get_order(user_id: UserId, order_id: UUID):
    return forward("GET", f"{ORDERS}/{order_id}", user_id)
