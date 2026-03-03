from sqlalchemy import Column, Integer, String, Boolean,Float, DateTime,ForeignKey,Enum
from datetime import datetime
from app.db.base import Base
import enum
from sqlalchemy.orm import relationship


class BillingTypeEnum(enum.Enum):
    MONTHLY = "MONTHLY"
    YEARLY = "YEARLY"
    WEEKLY = "WEEKLY"
    DAILY = "DAILY"

class SubscriptionPlanModel(Base):
    __tablename__ = 'subscription_plan'

    subscription_plan_id = Column(Integer, primary_key=True, autoincrement=True)
    subscription_plan_name = Column(String(255), nullable=True)
    description = Column(String(255), nullable=True)
    price  = Column(Float, nullable=True)
    currency = Column(String(255), nullable=True)
    billing_cycle = Column(Enum(BillingTypeEnum), nullable=True)
    imageProcessingLimit = Column(Integer, nullable=True)

    is_active = Column(Boolean, default=False)
    is_deleted = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by = Column(Integer)
    updated_by = Column(Integer)


    users = relationship("UserModel", back_populates="subscriptionPlans")

