from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from app.modules.feedBack.feedBack_model import FeedBackType, StatusTpye


class GetFeedBackSchema(BaseModel):
    feed_back_id: Optional[int] = None
    name : Optional[str] = None 
    email : Optional[str] = None 
    feed_back_type : Optional[FeedBackType] = None
    message : Optional[str] = None
    feed_back_status : Optional[StatusTpye] = None
    comment: Optional[str] = None

    is_active: Optional[bool] = None
    is_deleted: Optional[bool] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    created_by_name: Optional[str] = None
    updated_by_name: Optional[str] = None
    resolved_by_name: Optional[str] = None
    created_by: Optional[int] = None
    updated_by: Optional[int] = None
    resolved_by: Optional[int] = None


class CreateFeedBackSchema(BaseModel):
    name : Optional[str] 
    email : Optional[str]
    feed_back_type : Optional[FeedBackType]
    message : Optional[str]
    feed_back_status : Optional[StatusTpye]


class UpdateFeedBackSchema(BaseModel):
    name : Optional[str] 
    email : Optional[str]
    feed_back_type : Optional[FeedBackType]
    message : Optional[str]
    feed_back_status : Optional[StatusTpye]

class UpdateStatusSchema(BaseModel):
    feed_back_status : Optional[StatusTpye]
    comment: Optional[str]

class DeleteFeedBackSchema(BaseModel):
    message : Optional[str]


class Config:
    orm_mode = True
    from_attributes = True