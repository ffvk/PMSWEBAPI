# from sqlalchemy import Column, Integer, String, Boolean, ForeignKey, DateTime
# from sqlalchemy.sql import func
# from sqlalchemy.orm import relationship
# from app.db.base import Base

# class CityModel(Base):
#     __tablename__ = 'city'
    
#     city_id = Column(Integer, primary_key=True, index=True)
#     city_name = Column(String(255), index=True)
#     state_id = Column(Integer, ForeignKey('state.state_id'))
#     created_at = Column(DateTime, default=func.now())
#     created_by = Column(Integer)
#     updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
#     updated_by = Column(Integer)
#     is_active = Column(Boolean, default=True)
#     is_deleted = Column(Boolean, default=False)


#     state = relationship('StateModel', back_populates='city')
#     users = relationship("UserModel", back_populates="city")


