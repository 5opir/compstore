# models/interaction.py (new)
from sqlmodel import SQLModel, Field
from typing import Optional
from datetime import datetime
class UserInteraction(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id")
    item_type: str
    item_id: int
    interaction_type: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)