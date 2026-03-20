# models/cart.py (unchanged)
from sqlmodel import SQLModel, Field, Relationship
from typing import Optional, List
import json
class CartItem(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    cart_id: int = Field(foreign_key="cart.id")
    item_type: str  # 'motherboard', 'processor', 'graphics_card', 'computer'
    item_id: int
    quantity: int = Field(default=1)
    price: float = Field(default=0.0)
    cart: Optional["Cart"] = Relationship(back_populates="items")
class Cart(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", unique=True)
    total_price: float = Field(default=0.0)
    item_count: int = Field(default=0)
    items: List[CartItem] = Relationship(back_populates="cart")
class CartItemAdd(SQLModel):
    item_type: str
    item_id: int
    quantity: int = 1
class CartUpdate(SQLModel):
    item_id: int
    quantity: int