from sqlalchemy import Column, Integer, String, Boolean, DateTime,ForeignKey
from datetime import datetime
from app.db.base import Base
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import INET
from sqlalchemy import JSON
from sqlalchemy.ext.mutable import MutableList


class UserModel(Base):
    __tablename__ = 'users'

    user_id = Column(Integer, primary_key=True, autoincrement=True)
    email = Column(String(255), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=True)
    user_name = Column(String(255), nullable=True)
    phone_number = Column(String(20), nullable=True)
    ip_address = Column(String(39), nullable=True)

    first_name = Column(String(255), nullable=True)
    last_name = Column(String(255), nullable=True)
    address = Column(String(255), nullable=True)
    pincode = Column(String(10), nullable=True)
    
    # trial_period_days = Column(Integer, nullable=True)
    # is_plan_renew = Column(Boolean, default=False)
    subscription_start_date = Column(DateTime, nullable=True)
    subscription_end_date = Column(DateTime, nullable=True)
    end_notification_sent  = Column(Boolean, default=False)
    reminder_notification_sent = Column(Boolean, default=False)

    # upcoming_plan_ids = Column(JSON, nullable=True, default=None)
    upcoming_plan_ids = Column(MutableList.as_mutable(JSON), nullable=True, default=list)

    is_active = Column(Boolean, default=False)
    is_deleted = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by = Column(Integer)
    updated_by = Column(Integer)

    role_id = Column(Integer, ForeignKey("roles.role_id"))
    city_id = Column(String(255), nullable=True)
    state_id = Column(String(255), nullable=True)
    country_id = Column(String(255), nullable=True)
    subscription_plan_id = Column(Integer, ForeignKey("subscription_plan.subscription_plan_id"), nullable=True)




    roles = relationship("RoleModel", back_populates="users")
    # city = relationship("CityModel", back_populates="users")
    # state = relationship("StateModel", back_populates="users")
    # country = relationship("CountryModel", back_populates="users")
    subscriptionPlans = relationship("SubscriptionPlanModel", back_populates="users")




