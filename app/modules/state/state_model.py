# from sqlalchemy import Column, Integer, String, Boolean, ForeignKey, DateTime
# from sqlalchemy.orm import relationship
# from sqlalchemy.sql import func
# from app.db.base import Base

# class StateModel(Base):
#     __tablename__ = "state"
    
#     state_id = Column(Integer, primary_key=True, index=True)
#     state_name = Column(String(255), nullable=False, index=True)
#     country_id = Column(Integer, ForeignKey("country.country_id"), nullable=False)
#     state_code = Column(String(10), nullable=True, index=True)
#     created_at = Column(DateTime, default=func.now())
#     created_by = Column(Integer, nullable=True)
#     updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
#     updated_by = Column(Integer, nullable=True)
#     is_active = Column(Boolean, default=True)
#     is_deleted = Column(Boolean, default=False)

#     country = relationship("CountryModel", back_populates="state")
#     city = relationship("CityModel", back_populates="state")
#     users = relationship("UserModel", back_populates="state")


