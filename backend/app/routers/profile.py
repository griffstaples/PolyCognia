"""The learner's profile: free text about their background, goals and how they like to
learn. llm.with_about_me adds it to every prompt, and the Claude connector passes it on."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.auth import get_current_user, get_setting, set_setting

router = APIRouter(prefix="/api/profile", tags=["profile"], dependencies=[Depends(get_current_user)])


class Profile(BaseModel):
    about_me: str = Field(default="", max_length=4000)  # it goes into every prompt, so keep it bounded


@router.get("", response_model=Profile)
def get_profile():
    return Profile(about_me=get_setting("about_me") or "")


@router.put("", response_model=Profile)
def save_profile(profile: Profile):
    set_setting("about_me", profile.about_me.strip())
    return get_profile()
