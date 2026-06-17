from pydantic import BaseModel


class LocalLoginRequest(BaseModel):
    username: str
    password: str


class ChangePasswordRequest(BaseModel):
    new_password: str


class TokenResponse(BaseModel):
    access_token: str
    must_change_password: bool = False
