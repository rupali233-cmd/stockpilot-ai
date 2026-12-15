"""Pydantic schemas for request validation and JSON API responses."""

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str
    password: str


class UserOut(BaseModel):
    id: int
    username: str
    email: str
    full_name: str
    role: str
    is_active: bool

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ProductCreate(BaseModel):
    sku: str = Field(..., min_length=2, max_length=32)
    name: str = Field(..., min_length=2, max_length=150)
    category: str = Field(..., min_length=2, max_length=64)
    size: str = Field(default="M", max_length=16)
    color: str = Field(default="Black", max_length=40)
    price: float = Field(..., gt=0)
    cost_price: float = Field(default=0.0, ge=0)
    stock_quantity: int = Field(default=0, ge=0)
    reorder_level: int = Field(default=15, ge=0)
    supplier: str = Field(default="UrbanCart Studio", max_length=100)


class ProductUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    category: Optional[str] = Field(default=None, min_length=2, max_length=64)
    size: Optional[str] = Field(default=None, max_length=16)
    color: Optional[str] = Field(default=None, max_length=40)
    price: Optional[float] = Field(default=None, gt=0)
    cost_price: Optional[float] = Field(default=None, ge=0)
    stock_quantity: Optional[int] = Field(default=None, ge=0)
    reorder_level: Optional[int] = Field(default=None, ge=0)
    supplier: Optional[str] = Field(default=None, max_length=100)


class StockUpdateRequest(BaseModel):
    stock_quantity: int = Field(..., ge=0)


class AgentStockUpdateRequest(BaseModel):
    sku: str = Field(..., min_length=2, max_length=32)
    stock_quantity: Optional[int] = Field(default=None, ge=0)
    delta: Optional[int] = Field(default=None)


class ProductOut(BaseModel):
    id: int
    sku: str
    name: str
    category: str
    size: str
    color: str
    price: float
    cost_price: float
    stock_quantity: int
    reorder_level: int
    supplier: str
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class SaleOut(BaseModel):
    id: int
    order_id: str
    product_id: int
    sku: str
    quantity: int
    unit_price: float
    total_amount: float
    channel: str
    sale_date: datetime

    model_config = {"from_attributes": True}


class PromptRequest(BaseModel):
    prompt: str = Field(..., min_length=1, max_length=1000)


class PromptResponse(BaseModel):
    intent: str
    engine: str
    message: str
    data: Optional[Any] = None
    chart_type: Optional[str] = None


class ActivityLogOut(BaseModel):
    id: int
    actor_type: str
    actor_name: str
    action: str
    target: Optional[str]
    details: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}
