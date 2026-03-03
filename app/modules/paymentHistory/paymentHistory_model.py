from sqlalchemy import Column, Integer, String, Boolean, DateTime,JSON,ForeignKey,Float,Enum
from datetime import datetime
from app.db.base import Base



class PaymentHistoryModel(Base):
    __tablename__ = 'paymentHistory'

    payment_history_id = Column(Integer, primary_key=True, autoincrement=True)
    subscription_plan_id = Column(Integer, nullable=True )
    subscription_plan_name = Column(String(255), nullable=True )
    user_id = Column(Integer, nullable=True)
    payment_status = Column(String(255), default=False)
    transaction_id = Column(String(255), nullable=True)
    transaction_data = Column(JSON, nullable=True)
    transaction_amount = Column(String(255), nullable=True)
    currency_code = Column(String(255), nullable=True)

    upcomming_plan = Column(Boolean, default=False)



    is_active = Column(Boolean, default=False)
    is_deleted = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by = Column(Integer)
    updated_by = Column(Integer)

