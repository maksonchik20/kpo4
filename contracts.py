from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints

MAX_AMOUNT = 2**63 - 1
UserId = Annotated[int, Field(gt=0, le=MAX_AMOUNT, examples=[1])]
Amount = Annotated[int, Field(strict=True, gt=0, le=MAX_AMOUNT)]


class TopUp(BaseModel):
    amount: Amount = Field(examples=[10000])


class Account(BaseModel):
    user_id: int
    balance: int


class OrderRequest(BaseModel):
    amount: Amount = Field(examples=[3500])
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Order(OrderRequest):
    id: UUID
    user_id: int
    status: Literal["NEW", "FINISHED", "CANCELLED"]


class PaymentRequested(BaseModel):
    order_id: UUID
    user_id: UserId
    amount: Amount


class PaymentResult(BaseModel):
    order_id: UUID
    success: bool
