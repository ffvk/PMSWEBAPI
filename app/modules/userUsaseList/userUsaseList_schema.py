from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class GetUserUsaseListSchema(BaseModel):
    user_usase_list_id: Optional[int] = None
    user_id: Optional[int] = None
    file_id: Optional[int] = None
    subscription_plan_id: Optional[int] = None
    is_plan_renew: Optional[bool] = None

    is_active: Optional[bool] = None
    is_deleted: Optional[bool] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    created_by_name: Optional[str] = None
    updated_by_name: Optional[str] = None
    created_by: Optional[int] = None
    updated_by: Optional[int] = None


class CreateUserUsaseListSchema(BaseModel):
    # trial_img_limit: Optional[int]
    user_id: Optional[int]
    file_id: Optional[int]
    subscription_plan_id: Optional[int] = None
    is_plan_renew: Optional[bool] = None



class Config:
    orm_mode = True
    # from_attributes = Trues