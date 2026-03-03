# from fastapi import APIRouter, Depends, HTTPException,status
# from sqlalchemy.orm import Session
# from app.modules.city.city_schema import CreateCitySchema, DeleteCitySchema
# from app.db.session import get_db
# from app.modules.state.state_model import StateModel
# from app.modules.user.user_model import UserModel
# from app.modules.city.city_model import CityModel
# from app.utils.auth import get_current_user
# from app.modules.city.city_service import get_all_city, create_city, update_city, delete_city
# from typing import Optional


# router = APIRouter()

# @router.get("/", status_code=status.HTTP_200_OK)
# def get_all_city_endpoint(
#     db: Session = Depends(get_db),
#     city_id: int = None,
#     city_name:str = None,
#     state_name:str = None,
#     state_id: int = None,

#     ):
    
#     city_data = get_all_city(db=db, city_id=city_id, city_name=city_name , state_name=state_name, state_id=state_id)
#     return city_data


# @router.post("/", status_code=status.HTTP_200_OK)
# def create_city_endpoint(city_create: CreateCitySchema, db: Session = Depends(get_db), current_user: UserModel = Depends(get_current_user)):
    
#     new_city = create_city(db=db, city_service=city_create, current_user=current_user)
#     return new_city


# @router.put("/{city_id}", status_code=status.HTTP_200_OK)
# def update_city_route(city_id: int, city_update: CreateCitySchema, db: Session = Depends(get_db), current_user: UserModel = Depends(get_current_user)):
    
#     db_city = update_city(db=db, city_id=city_id, city_service=city_update, current_user=current_user)

#     if db_city is None:
#         raise HTTPException(status_code=404, detail="City not found")
#     return db_city

# @router.delete("/{city_id}",  response_model= DeleteCitySchema)
# def delete_city_endpoint(
#     city_id: int,
#     db: Session = Depends(get_db),
#     current_user: UserModel = Depends(get_current_user)
#     ):
#     """
#     Soft delete a city by ID.
#     """
   
#     delete_city(db, city_id)
    
    
#     return {"message" : "City deleted successfully",}


