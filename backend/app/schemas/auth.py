"""认证 Schema"""
from typing import Optional
from datetime import datetime
from pydantic import BaseModel


class RegisterRequest(BaseModel):
    username: str
    password: str
    display_name: Optional[str] = None


class LoginRequest(BaseModel):
    username: str
    password: str


class AuthResponse(BaseModel):
    token: str
    user: dict


class UserOut(BaseModel):
    id: int
    username: str
    display_name: Optional[str] = None
    role: str = "tester"

    class Config:
        orm_mode = True
