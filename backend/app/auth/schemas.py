from typing import Annotated

from pydantic import BaseModel, EmailStr, Field, StringConstraints

Password = Annotated[str, Field(min_length=10, max_length=128)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class Register(BaseModel):
    email: EmailStr
    password: Password
    full_name: Name


class Login(BaseModel):
    email: EmailStr
    password: Annotated[str, Field(max_length=128)]


class EmailOnly(BaseModel):
    email: EmailStr


class TokenOnly(BaseModel):
    token: Annotated[str, Field(min_length=20, max_length=200)]


class ResetPassword(TokenOnly):
    password: Password


class AccessToken(BaseModel):
    access_token: str
    token_type: str = "bearer"


class Message(BaseModel):
    message: str
