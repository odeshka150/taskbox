from pydantic import BaseModel, ConfigDict
from app.schemas import Input, Password, Username, UTCDateTime


class RegisterRequest(Input):
    username: Username
    password: Password


class ProfileUpdate(Input):
    username: Username


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    created_at: UTCDateTime
