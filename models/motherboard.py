from sqlmodel import SQLModel, Field
from typing import Optional
import json

class Motherboard(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True)
    brand: str
    chipset: str
    socket: str
    form_factor: str
    memory_slots: int
    max_memory: int
    price: float = Field(default=0.0)
    in_stock: bool = True
    stock_quantity: int = Field(default=0)
    specifications: str  # JSON строка с дополнительными спецификациями
    image_url: str

class MotherboardCreate(SQLModel):
    name: str
    brand: str
    chipset: str
    socket: str
    form_factor: str
    memory_slots: int
    max_memory: int
    price: float
    stock_quantity: int
    specifications: dict
    image_url: str

class MotherboardUpdate(SQLModel):
    name: Optional[str] = None
    price: Optional[float] = None
    stock_quantity: Optional[int] = None
    in_stock: Optional[bool] = None