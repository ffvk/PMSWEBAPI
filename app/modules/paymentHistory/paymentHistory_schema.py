from pydantic import BaseModel
from typing import Optional,Dict, Any
from datetime import datetime


class GetPaymentHistorySchema(BaseModel):
    payment_history_id: Optional[int] = None
    subscription_plan_id: Optional[int] = None
    subscription_plan_name: Optional[str] = None
    user_id: Optional[int] = None
    payment_status: Optional[str] = None
    transaction_id: Optional[str] = None
    transaction_data: Optional[Dict[str, Any]] = None
    transaction_amount: Optional[str] = None
    currency_code:Optional[str] = None


    is_active: Optional[bool] = None
    is_deleted: Optional[bool] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    created_by_name: Optional[str] = None
    updated_by_name: Optional[str] = None
    created_by: Optional[int] = None
    updated_by: Optional[int] = None


class CreatePaymentHistorySchema(BaseModel):
    # trial_img_limit: Optional[int]
    user_id: Optional[int]
    subscription_plan_id: Optional[int] = None
    subscription_plan_name: Optional[str] = None
    payment_status: Optional[str] = None
    transaction_id: Optional[str] = None
    # transaction_data: Optional[dict] = None
    transaction_data: Optional[Dict[str, Any]] = None
    transaction_amount: Optional[str] = None
    currency_code:Optional[str] = None




class Config:
    orm_mode = True
    # from_attributes = Trues