from typing import Literal
from pydantic import BaseModel, Field, field_validator
from datetime import date
class Auth(BaseModel):
    email:str=Field(min_length=3,max_length=254)
    password:str=Field(min_length=5,max_length=128)
    name:str=Field(default='宠物家长',min_length=1,max_length=80)
    @field_validator('email')
    @classmethod
    def email_valid(cls,v):
        v=v.strip().lower()
        if v == 'admin': return v
        if '@' not in v or '.' not in v.split('@')[-1]: raise ValueError('请输入有效邮箱或管理员账号 admin')
        return v
class PetInput(BaseModel):
    name:str=Field(min_length=1,max_length=80)
    species:Literal['cat','dog']
    color:str=Field(default='奶油色',max_length=60)
    personality:str=Field(default='',max_length=200)
    birthday:str=''
    @field_validator('birthday')
    @classmethod
    def birthday_valid(cls,v):
        if v and date.fromisoformat(v)>date.today(): raise ValueError('生日不能在未来')
        return v
class NoteInput(BaseModel):
    title:str=Field(min_length=1,max_length=120)
    content:str=Field(default='',max_length=10000)
class ActionInput(BaseModel):
    action:Literal['pet','play','feed','rest']
class AppearanceInput(BaseModel):
    description:str=Field(min_length=1,max_length=2000)

from datetime import datetime, timezone
from pydantic import model_validator
class ChallengeInput(BaseModel):
    title: str = Field(min_length=2,max_length=100)
    description: str = Field(default='',max_length=2000)
    rules: str = Field(default='',max_length=5000)
    starts_at: str = Field(min_length=10,max_length=40)
    ends_at: str = Field(min_length=10,max_length=40)
    pageant_group: str = Field(default='mixed',pattern='^(cat|dog|mixed)$')
    jury_weight: int = Field(default=70,ge=0,le=100)
    public_vote_weight: int = Field(default=30,ge=0,le=100)
    @model_validator(mode='after')
    def validate_window(self):
        try:
            start=datetime.fromisoformat(self.starts_at.replace('Z','+00:00'))
            end=datetime.fromisoformat(self.ends_at.replace('Z','+00:00'))
        except ValueError:
            raise ValueError('活动时间必须使用 ISO 8601 格式')
        if start.tzinfo is None: start=start.replace(tzinfo=timezone.utc)
        if end.tzinfo is None: end=end.replace(tzinfo=timezone.utc)
        if end <= start:
            raise ValueError('活动结束时间必须晚于开始时间')
        if self.jury_weight + self.public_vote_weight != 100:
            raise ValueError('评委分与大众票权重之和必须为 100%')
        return self

class ChallengeEntryInput(BaseModel):
    pet_id: str = Field(min_length=1,max_length=36)
    work_id: str = Field(min_length=1,max_length=36)
    caption: str = Field(default='',max_length=500)

class ChallengeVoteInput(BaseModel):
    entry_id: str = Field(min_length=1,max_length=36)

class PageantScoreInput(BaseModel):
    entry_id: str = Field(min_length=1,max_length=36)
    score: int = Field(ge=0,le=100)
    comment: str = Field(default='',max_length=500)

class ChallengeAwardInput(BaseModel):
    entry_id: str = Field(min_length=1,max_length=36)
    award_label: str = Field(min_length=1,max_length=80)


class PasswordChangeInput(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)

class PasswordForgotInput(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    @field_validator('email')
    @classmethod
    def normalize_email(cls, value):
        value=value.strip().lower()
        if '@' not in value or '.' not in value.split('@')[-1]:
            raise ValueError('请输入有效邮箱')
        return value

class PasswordResetInput(BaseModel):
    token: str = Field(min_length=32, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)
)
    jury_weight: int = Field(default=70,ge=0,le=100)
    public_vote_weight: int = Field(default=30,ge=0,le=100)
    @model_validator(mode='after')
    def validate_window(self):
        try:
            start=datetime.fromisoformat(self.starts_at.replace('Z','+00:00'))
            end=datetime.fromisoformat(self.ends_at.replace('Z','+00:00'))
        except ValueError:
            raise ValueError('活动时间必须使用 ISO 8601 格式')
        if start.tzinfo is None: start=start.replace(tzinfo=timezone.utc)
        if end.tzinfo is None: end=end.replace(tzinfo=timezone.utc)
        if end <= start:
            raise ValueError('活动结束时间必须晚于开始时间')
        return self

class ChallengeEntryInput(BaseModel):
    pet_id: str = Field(min_length=1,max_length=36)
    work_id: str = Field(min_length=1,max_length=36)
    caption: str = Field(default='',max_length=500)

class ChallengeVoteInput(BaseModel):
    entry_id: str = Field(min_length=1,max_length=36)

class ChallengeAwardInput(BaseModel):
    entry_id: str = Field(min_length=1,max_length=36)
    award_label: str = Field(min_length=1,max_length=80)


class PasswordChangeInput(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)

class PasswordForgotInput(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    @field_validator('email')
    @classmethod
    def normalize_email(cls, value):
        value=value.strip().lower()
        if '@' not in value or '.' not in value.split('@')[-1]:
            raise ValueError('请输入有效邮箱')
        return value

class PasswordResetInput(BaseModel):
    token: str = Field(min_length=32, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)
