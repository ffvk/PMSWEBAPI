# app/schemas/country.py
from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List


class GetCountrySchema(BaseModel):
    country_id: Optional[int] = None
    country_name: Optional[str] = None
    country_code: Optional[str] = None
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


class CreateCountrySchema(BaseModel):
    country_name: Optional[str] = None
    country_code: Optional[str] = None
    is_active: Optional[bool] = True


class DeleteCountrySchema(BaseModel):
    message: str


class Config:
        orm_mode = True
