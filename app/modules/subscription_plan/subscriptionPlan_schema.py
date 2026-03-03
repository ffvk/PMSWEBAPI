from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from app.modules.subscription_plan.subscriptionPlan_model import BillingTypeEnum


class GetSubscriptionPlanSchema(BaseModel):
    subscription_plan_id: Optional[int] = None
    subscription_plan_name: Optional[str] = None
    description: Optional[str] = None
    price: Optional[float] = None
    currency: Optional[str] = None
    billing_cycle: Optional[BillingTypeEnum] = None
    imageProcessingLimit: Optional[int] = None

    is_active: Optional[bool] = None
    is_deleted: Optional[bool] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    created_by_name: Optional[str] = None
    updated_by_name: Optional[str] = None
    created_by: Optional[int] = None
    updated_by: Optional[int] = None


class CreateSubscriptionPlanSchema(BaseModel):
    subscription_plan_name: Optional[str]
    description: Optional[str]
    price: Optional[float]
    currency: Optional[str]
    billing_cycle: Optional[BillingTypeEnum]
    imageProcessingLimit: Optional[int]
    
    is_active: Optional[bool] = True



class UpdateSubscriptionPlanSchema(BaseModel):
    subscription_plan_name: Optional[str]
    description: Optional[str]
    price: Optional[float]
    currency: Optional[str]
    billing_cycle: Optional[BillingTypeEnum]
    imageProcessingLimit: Optional[int]
    
    is_active: Optional[bool]



class DeleteSubscriptionPlanSchema(BaseModel):
    message : str


class Config:
    orm_mode = True
    from_attributes = True