# from sqlalchemy import Column, Integer, String, Boolean, DateTime
# from sqlalchemy.orm import relationship
# from sqlalchemy.sql import func
# from app.db.base import Base


# class CountryModel(Base):
#     __tablename__ = "country"
    
#     country_id = Column(Integer, primary_key=True, index=True)
#     country_name = Column(String(255), nullable=False, index=True)
#     country_code = Column(String(10), nullable=False, index=True)
#     created_at = Column(DateTime, default=func.now())
#     created_by = Column(Integer, nullable=True)
#     updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
#     updated_by = Column(Integer, nullable=True)
#     is_active = Column(Boolean, default=True)
#     is_deleted = Column(Boolean, default=False)

#     state = relationship("StateModel", back_populates="country")
#     users = relationship("UserModel", back_populates="country")



