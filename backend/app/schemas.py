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
