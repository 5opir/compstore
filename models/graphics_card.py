from sqlmodel import SQLModel, Field
from typing import Optional
import json

class GraphicsCard(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True)
    brand: str
    memory_size: int
    memory_type: str
    core_clock: int
    boost_clock: int
    power_consumption: int
    length: float
    price: float = Field(default=0.0)
    in_stock: bool = True
    stock_quantity: int = Field(default=0)
    specifications: str  # JSON строка
    image_url: str

class GraphicsCardCreate(SQLModel):
    name: str
    brand: str
    memory_size: int
    memory_type: str
    core_clock: int
    boost_clock: int
    power_consumption: int
    length: float
    price: float
    stock_quantity: int
    specifications: dict
    image_url: str