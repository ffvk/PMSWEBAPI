from sqlalchemy.orm import Session
from fastapi import HTTPException,status
from app.modules.state.state_model import StateModel
# from app.modules.city.city_model import City
from app.modules.state.state_schema import CreateStateSchema, UpdateStateSchema
# from app.services.common_validate_data import get_user_name
from typing import Optional
from app.modules.user.user_model import UserModel
from app.modules.country.country_model import CountryModel
from app.utils.logger_config import logger



def get_all_state(db: Session , state_id: int, country_id:int):

    try:
        query = db.query(StateModel)\
         .join(CountryModel, StateModel.country_id == CountryModel.country_id, isouter=True)
        

        if state_id:
            query = query.filter(StateModel.state_id == state_id)

        if country_id:
            query = query.filter(CountryModel.country_id == country_id)

        if country_id:
            query = query.filter(StateModel.country_id == country_id)


        state_data = query.filter(StateModel.is_deleted == False).all()

        if not state_data:
            logger.warning(f"GET /state - No states found with filters: state_id={state_id}, country_id={country_id}")
            raise HTTPException(
                status_code = status.HTTP_404_NOT_FOUND ,
                detail = "No state found"
            )
        
        # user_dict = {user.user_id: user.first_name for user in db.query(UserModel).all()}
        user_dict = {user.user_id: f"{user.first_name} {user.last_name}" for user in db.query(UserModel).all()}


        for state in state_data:
            state.country_name = db.query(CountryModel.country_name).filter(CountryModel.country_id == state.country_id).scalar()  
            state.created_by_name = user_dict.get(state.created_by, 'Unknown')
            state.updated_by_name = user_dict.get(state.updated_by, 'Unknown')

        logger.info(f"GET /state - Retrieved {len(state_data)} state(s)")
        return {
        "message": "State retrieved successfully",
        "total": len(state_data),
        "state": state_data
        }
    
    except Exception as e:
        logger.error(f"GET /state - Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


def create_state(db: Session, state_service: CreateStateSchema, current_user: UserModel):
    
    state_data = state_service.dict()
    state_data["created_by"] = current_user.user_id  # Add created_by manually

    new_state = StateModel(**state_data)

    db.add(new_state)
    db.commit()
    db.refresh(new_state)
    
    logger.info(f"POST /state - State created by user_id={current_user.user_id}")
    return {
        "message": "State created successfully",
        "state": new_state
    }
    


def update_state(db: Session, state_id: int, state_service: UpdateStateSchema, current_user: UserModel):
    
    db_state = db.query(StateModel).filter(StateModel.state_id == state_id, StateModel.is_deleted == False).first()

    if not db_state:
        logger.warning(f"PUT /state/{state_id} - State not found") 
        raise HTTPException(status_code=404, detail="City not found ")

    update_data = state_service.dict(exclude_unset=True)
    update_data["updated_by"] = current_user.user_id
    
    for key, value in state_service.dict(exclude_unset=True).items():
            setattr(db_state, key, value)

    db.commit()  
    db.refresh(db_state)  
    
    logger.info(f"PUT /state/{state_id} - State updated by user_id={current_user.user_id}")
    return {
        "message": "State updated successfully",
        "state": db_state
    }



def delete_state(db: Session, state_id: int):
   
    delete_state = db.query(StateModel).filter(StateModel.state_id == state_id, StateModel.is_deleted == False).first()
    
    if not delete_state:
        logger.warning(f"DELETE /state/{state_id} - State not found or already deleted")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail="State not found or already deleted"
            )
        
    delete_state.is_deleted = True  # Mark as deleted (soft delete)
    delete_state.is_active = False
    db.commit()  # Commit the changes
    db.refresh(delete_state)  # Refresh to update the state
    
    logger.info(f"DELETE /state/{state_id} - State soft deleted")
    return delete_state
