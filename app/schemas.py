import datetime as dt
import uuid

from pydantic import BaseModel, ConfigDict, EmailStr


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: dt.datetime


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    display_name: str


class AuthMeResponse(BaseModel):
    user: UserResponse
    household_id: uuid.UUID
    household_name: str
    role: str


class HouseholdMemberResponse(BaseModel):
    user_id: uuid.UUID
    email: str
    display_name: str
    role: str
    joined_at: dt.datetime


class HealthResponse(BaseModel):
    status: str
