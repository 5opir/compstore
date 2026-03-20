# models/computer.py (unchanged)
from sqlmodel import SQLModel, Field, Relationship
from typing import Optional, List
import json
class Computer(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True)
    description: str
    motherboard_id: Optional[int] = Field(default=None, foreign_key="motherboard.id")
    processor_id: Optional[int] = Field(default=None, foreign_key="processor.id")
    graphics_card_id: Optional[int] = Field(default=None, foreign_key="graphicscard.id")
    ram_size: int
    storage_size: int
    power_supply: int
    case: str
    price: float = Field(default=0.0)
    in_stock: bool = True
    stock_quantity: int = Field(default=0)
    specifications: str  # JSON строка
    image_url: str
    # Опциональные связи
    motherboard: Optional["Motherboard"] = Relationship()
    processor: Optional["Processor"] = Relationship()
    graphics_card: Optional["GraphicsCard"] = Relationship()
class ComputerCreate(SQLModel):
    name: str
    description: str
    motherboard_id: int
    processor_id: int
    graphics_card_id: int
    ram_size: int
    storage_size: int
    power_supply: int
    case: str
    price: float
    stock_quantity: int
    specifications: dict
    image_url: str