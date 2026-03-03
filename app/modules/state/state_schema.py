from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime


class GetStateSchema(BaseModel):
    state_id: Optional[int] = None
    state_name: Optional[str] = None
    state_code: Optional[str] = None
    country_id: Optional[int] = None
    country_name: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    is_active: Optional[bool] = None
    is_deleted: Optional[bool] = None
    created_by: Optional[int] = None
    updated_by: Optional[int] = None
    created_by_name: Optional[str] = None
    updated_by_name: Optional[str] = None

    class Config:
        orm_mode = True
        from_attributes = True
    

class CreateStateSchema(BaseModel):
    state_name: Optional[str]
    country_id: Optional[int]
    state_code: Optional[str]

class UpdateStateSchema(BaseModel):
    state_name: Optional[str] = None
    country_id: Optional[int] = None
    state_code: Optional[str] = None


class DeleteStateSchema(BaseModel):
    message: str

class Config:
    orm_mode = True
