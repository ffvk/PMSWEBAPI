from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, Enum
from datetime import datetime
from app.db.base import Base
import enum


class FeedBackType(enum.Enum):
    GENERAL = "GENERAL"
    BUG = "BUG"
    FEATURE_REQUEST = "FEATURE_REQUEST"
    COMPLAINT = "COMPLAINT"
    PRAISE = "PRAISE"

class StatusTpye(enum.Enum):
    NEW = "NEW"
    INPROGRESS = "INPROGRESS"
    CLOSED = "CLOSED"


class FeedBackModel(Base):
    __tablename__ = 'feed_back'

    feed_back_id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=True)
    email = Column(String(255), nullable=True)
    feed_back_type = Column(Enum(FeedBackType), nullable=True)
    message = Column(Text, nullable=True)
    feed_back_status = Column(Enum(StatusTpye), nullable=True)
    comment = Column(String(255), nullable=True )


    is_active = Column(Boolean, default=False)
    is_deleted = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by = Column(Integer)
    updated_by = Column(Integer)
    resolved_by = Column(Integer)


