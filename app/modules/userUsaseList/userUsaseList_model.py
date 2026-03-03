from sqlalchemy import Column, Integer, Boolean, DateTime, ForeignKey
from datetime import datetime
from app.db.base import Base



class UserUsaseListModel(Base):
    __tablename__ = 'userUsaseList'

    user_usase_list_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=True)
    file_id = Column(Integer, nullable=True)
    subscription_plan_id = Column(Integer, nullable=True)
    is_plan_renew = Column(Boolean, default=False)

    is_active = Column(Boolean, default=False)
    is_deleted = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by = Column(Integer)
    updated_by = Column(Integer)


