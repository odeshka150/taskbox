from typing import Literal
from pydantic import BaseModel
from app.schemas import Input, Password, Username


class LoginRequest(Input):
    username: Username
    password: Password


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int = 86400
