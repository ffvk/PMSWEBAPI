from pydantic import BaseModel
from typing import Optional,Dict, Any
from datetime import datetime
from fastapi import HTTPException, status
from sqlalchemy.orm import Session


class GetUserSchema(BaseModel):
    user_id: Optional[int] = None
    # user_name: Optional[str] = None
    email: Optional[str] = None
    password_hash: Optional[str] = None
    phone_number: Optional[str] = None

    first_name: Optional[str] = None
    last_name: Optional[str] = None
    address: Optional[str] = None
    pincode: Optional[str] = None

    trial_period_days: Optional[int] = None
    # is_plan_renew: Optional[bool] = None


    is_active: Optional[bool] = None
    is_deleted: Optional[bool] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    created_by_name: Optional[str] = None
    updated_by_name: Optional[str] = None
    created_by: Optional[int] = None
    updated_by: Optional[int] = None

    role_id: Optional[int] = None
    city_id: Optional[str] = None
    state_id: Optional[str] = None
    country_id: Optional[str] = None
    subscription_plan_id: Optional[int] = None
    


class RegisterUserSchema(BaseModel):
  
    email: Optional[str]
    phone_number: Optional[str]
    first_name: Optional[str]
    last_name: Optional[str]
    address: Optional[str]
    pincode: Optional[str]
    is_active: Optional[bool] = False

    role_id : Optional[int]
    city_id: Optional[str] 
    state_id: Optional[str]
    country_id: Optional[str]



class CreateUserSchema(BaseModel):
  
    email: Optional[str]
    password_hash: Optional[str]
    phone_number: Optional[str]
    first_name: Optional[str]
    last_name: Optional[str]
    address: Optional[str]
    pincode: Optional[str]
    is_active: Optional[bool] = False

    role_id : Optional[int]
    city_id: Optional[str] 
    state_id: Optional[str]
    country_id: Optional[str]


class UpdateUserSchema(BaseModel):
    # user_name: Optional[str]
    
    email: Optional[str]
    phone_number: Optional[str]
    is_active: Optional[bool]
    first_name: Optional[str]
    last_name: Optional[str]
    role_id : Optional[int]
    address: Optional[str]
    pincode: Optional[str]

    city_id: Optional[str] 
    state_id: Optional[str]
    country_id: Optional[str]

    # role_id : Optional[int]


class AssignFreeTrailSchema(BaseModel):
    trial_period_days: Optional[int] = None
    subscription_plan_id: Optional[int]


class SubscribePlanSchema(BaseModel):
    subscription_plan_id: Optional[int]
    transaction_id: str
    payment_status: Optional[str]
    transaction_amount: Optional[str]
    currency_code:Optional[str]
    # transaction_data: Optional[dict]
    transaction_data: Optional[Dict[str, Any]]



class CreatePasswordSchema(BaseModel):
    password_hash: Optional[str]


class DeleteUserSchema(BaseModel):
    message : str


class UpdateUserRoleSchema(BaseModel):
    role_id : Optional[int]

class UpdateUserEmailSchema(BaseModel):
    email: Optional[str]

class Config:
    orm_mode = True
    from_attributes = True