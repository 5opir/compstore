# models/rating.py (new)
from sqlmodel import SQLModel, Field
from typing import Optional
class UserItemRating(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int
    item_type: str
    item_id: int
    rating: float