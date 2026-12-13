from typing import Literal
from pydantic import BaseModel, Field, field_validator


class RegisterSchema(BaseModel):
    username: str = Field(min_length=4, max_length=20, pattern=r"^[a-z0-9_]{4,20}$")
    name: str = Field(min_length=2, max_length=100)
    dept: str = Field(min_length=1, max_length=60)
    year: Literal["1", "2", "3", "4"]
    level: Literal["Beginner", "Intermediate", "Advanced"]
    password: str = Field(min_length=8, max_length=128)
    skills: list[str] = Field(default_factory=list, max_length=20)
    interests: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("username", mode="before")
    @classmethod
    def _lower_username(cls, v):
        return str(v or "").strip().lower()


class LoginSchema(BaseModel):
    username: str = Field(min_length=1, max_length=40)
    password: str = Field(min_length=1, max_length=128)
    login_as: Literal["user", "admin"] | None = None

    @field_validator("username", mode="before")
    @classmethod
    def _lower_username(cls, v):
        return str(v or "").strip().lower()


class UpdateMeSchema(BaseModel):
    bio: str | None = Field(default=None, max_length=200)
    interests: list[str] | None = Field(default=None, max_length=20)
    goals: list[str] | None = Field(default=None, max_length=20)
    skills: list[str] | None = Field(default=None, max_length=20)
    looking_for: list[str] | None = Field(default=None, max_length=20)
    profile_vis: Literal["all", "conn"] | None = None
    allow_requests: bool | None = None
    who_can_message: Literal["conn", "nobody"] | None = None
    alias_mode: bool | None = None
    hidden: bool | None = None
    hide_online: bool | None = None
    bio_vis: Literal["all", "conn"] | None = None
    goals_vis: Literal["all", "conn"] | None = None
    skills_vis: Literal["all", "conn"] | None = None


class ChangePasswordSchema(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class DeleteAccountSchema(BaseModel):
    password: str = Field(min_length=1, max_length=128)


class SendMessageSchema(BaseModel):
    body: str = Field(min_length=1, max_length=500)
    confirm: bool = False


class RatingSchema(BaseModel):
    stars: int = Field(ge=1, le=5)


class CreateGroupSchema(BaseModel):
    name: str = Field(min_length=3, max_length=60)
    description: str = Field(default="", max_length=200)
    official: bool = False


class GroupRequestSchema(BaseModel):
    name: str = Field(min_length=3, max_length=60)
    description: str = Field(min_length=3, max_length=200)
    why: str = Field(min_length=5, max_length=200)


class PostBodySchema(BaseModel):
    body: str = Field(min_length=1, max_length=500)


class CreateCircleSchema(BaseModel):
    title: str = Field(min_length=3, max_length=80)
    target_date: str = Field(default="", max_length=20)


class CircleProgressSchema(BaseModel):
    progress: int = Field(ge=0, le=100)


class CreateHighlightSchema(BaseModel):
    body: str = Field(min_length=1, max_length=300)
    audience: Literal["all", "conn"] = "all"


class CreatePlanSchema(BaseModel):
    title: str = Field(min_length=3, max_length=80)
    description: str = Field(min_length=10, max_length=300)
    price: int = Field(ge=0, le=5000)


class CreateContentSchema(BaseModel):
    type: Literal["Paper", "Presentation", "Video"]
    title: str = Field(min_length=3, max_length=80)
    description: str = Field(min_length=10, max_length=300)
    https_link: str = Field(default="", max_length=500)


class CreateReportSchema(BaseModel):
    target_type: Literal["user", "post", "highlight", "message", "content", "plan"]
    target_id: int = Field(ge=1)
    reason: str = Field(min_length=2, max_length=120)


class AdminDecisionSchema(BaseModel):
    action: Literal["approve", "reject"]


class AdminReportActionSchema(BaseModel):
    action: Literal["dismiss", "remove_content", "suspend"]


class AdminWarnSchema(BaseModel):
    reason: str = Field(min_length=5, max_length=200)
