from sqlalchemy.orm import Session
from fastapi import HTTPException,status
from app.modules.state.state_model import StateModel
from app.modules.city.city_model import CityModel
from typing import Optional
from app.modules.user.user_model import UserModel
# from app.modules.country.country_model import CountryModel
from app.modules.city.city_schema import CreateCitySchema 
from app.utils.logger_config import logger


def get_all_city(db: Session , city_id: int, city_name:str, state_name:str, state_id: int):

    try:
        query = db.query(CityModel)\
         .join(StateModel, CityModel.state_id == StateModel.state_id, isouter=True)
        

        if city_id:
            query = query.filter(CityModel.city_id == city_id)

        if city_name:
            query = query.filter(CityModel.city_name == city_name)

        if state_name:
            query = query.filter(StateModel.state_name == state_name)

        if state_id:
            query = query.filter(CityModel.state_id == state_id)


        city_data = query.filter(CityModel.is_deleted == False).all()

        if not city_data:
            logger.warning("No cities found with the provided filters.")
            
            raise HTTPException(
                status_code = status.HTTP_404_NOT_FOUND ,
                detail = "No city found"
            )
        
        # user_dict = {user.user_id: user.first_name for user in db.query(UserModel).all()}
        user_dict = {user.user_id: f"{user.first_name} {user.last_name}" for user in db.query(UserModel).all()}


        for city in city_data:
            city.state_name = db.query(StateModel.state_name).filter(StateModel.state_id == city.state_id).scalar()  
            city.created_by_name = user_dict.get(city.created_by, 'Unknown')
            city.updated_by_name = user_dict.get(city.updated_by, 'Unknown')

        logger.info(f"Retrieved {len(city_data)} cities successfully.")
        return {
        "message": "City retrieved successfully",
        "total": len(city_data),
        "city": city_data
        }
    
    except Exception as e:
        logger.error(f"Error retrieving cities: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    
def create_city(db: Session, city_service: CreateCitySchema, current_user: UserModel):
    
    city_data = city_service.dict()
    city_data["created_by"] = current_user.user_id  # Add created_by manually

    new_city = CityModel(**city_data)

    db.add(new_city)
    db.commit()
    db.refresh(new_city)
    
    logger.info(f"City created by user {current_user.user_id}: {new_city.city_name}")
    return {
        "message": "City created successfully",
        "city": new_city
    }
    

def update_city(db: Session, city_id: int, city_service: CreateCitySchema, current_user: UserModel):
    
    db_city = db.query(CityModel).filter(CityModel.city_id == city_id, CityModel.is_deleted == False).first()

    if not db_city:
        logger.warning(f"City not found for update: ID {city_id}")   
        raise HTTPException(status_code=404, detail="City not found ")

    update_data = city_service.dict(exclude_unset=True)
    update_data["updated_by"] = current_user.user_id
    
    for key, value in city_service.dict(exclude_unset=True).items():
            setattr(db_city, key, value)

    db.commit()  
    db.refresh(db_city)  
    logger.info(f"City with ID {city_id} updated by user {current_user.user_id}")

    return {
        "message": "City updated successfully",
        "city": db_city
    }



def delete_city(db: Session, city_id: int):
   
    delete_city = db.query(CityModel).filter(CityModel.city_id == city_id, CityModel.is_deleted == False).first()
    
    if not delete_city:
        logger.warning(f"Attempted to delete non-existing or already deleted city: ID {city_id}")    
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail="City not found or already deleted"
            )
        
    delete_city.is_deleted = True  # Mark as deleted (soft delete)
    delete_city.is_active = False
    db.commit() 
    db.refresh(delete_city)

    logger.info(f"City with ID {city_id} soft deleted.")
    return delete_city


