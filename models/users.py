from sqlmodel import SQLModel, Field
from typing import Optional
from pydantic import EmailStr

class User(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    email: str = Field(unique=True, index=True)
    username: str
    full_name: str
    password: str
    is_active: bool = True
    is_admin: bool = False

class UserCreate(SQLModel):
    email: str
    username: str
    full_name: str
    password: str

class UserLogin(SQLModel):
    email: str
    password: str

class UserUpdate(SQLModel):
    username: Optional[str] = None
    full_name: Optional[str] = None
    password: Optional[str] = None
    is_active: Optional[bool] = None