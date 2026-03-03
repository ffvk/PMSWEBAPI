from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime


class GetCitySchema(BaseModel):
    city_id: Optional[int] = None 
    city_name: Optional[str] = None
    state_id: Optional[int] = None 
    state_name: Optional[str] = None 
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

class CreateCitySchema(BaseModel):
    city_name: Optional[str]
    state_id: Optional[int]


class DeleteCitySchema(BaseModel):
    message: str

class Config:
    orm_mode = True




