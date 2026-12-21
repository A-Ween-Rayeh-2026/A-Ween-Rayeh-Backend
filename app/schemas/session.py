from datetime import datetime

from pydantic import BaseModel, Field


class SignInRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    # Capped so a huge password cannot make hashing slow on purpose.
    password: str = Field(min_length=1, max_length=1024)


class AdminSummary(BaseModel):
    email: str


class SessionResponse(BaseModel):
    admin: AdminSummary
    expires_at: datetime
