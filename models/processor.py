from sqlmodel import SQLModel, Field
from typing import Optional
import json

class Processor(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True)
    brand: str
    socket: str
    cores: int
    threads: int
    base_clock: float  # Измените на float
    boost_clock: float  # Измените на float
    cache: int
    tdp: int
    price: float = Field(default=0.0)
    in_stock: bool = True
    stock_quantity: int = Field(default=0)
    specifications: str  # JSON строка
    image_url: str

class ProcessorCreate(SQLModel):
    name: str
    brand: str
    socket: str
    cores: int
    threads: int
    base_clock: float  # Измените на float
    boost_clock: float  # Измените на float
    cache: int
    tdp: int
    price: float
    stock_quantity: int
    specifications: dict  # Принимаем dict
    image_url: str