from datetime import datetime

from pydantic import BaseModel, Field

from app.models import UserRole
from app.schemas.inputs import InputModel


class SignInRequest(InputModel):
    email: str = Field(min_length=3, max_length=254)
    # Capped so a huge password cannot make hashing slow on purpose.
    password: str = Field(min_length=1, max_length=1024)


class UserSummary(BaseModel):
    email: str
    role: UserRole


class SessionResponse(BaseModel):
    user: UserSummary
    expires_at: datetime
