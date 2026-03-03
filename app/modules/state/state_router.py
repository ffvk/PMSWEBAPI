# from fastapi import APIRouter, Depends, HTTPException,status
# from sqlalchemy.orm import Session
# from app.modules.state.state_schema import CreateStateSchema, UpdateStateSchema, DeleteStateSchema
# from app.db.session import get_db
# from app.modules.state.state_model import StateModel
# from app.modules.state.state_service import create_state, update_state, get_all_state, delete_state
# from app.modules.user.user_model import UserModel
# # from app.modules.city.city_model import City
# from app.utils.auth import get_current_user
# from typing import Optional


# router = APIRouter()

# @router.get("/", status_code=status.HTTP_200_OK)
# def get_all_state_endpoint(
#     db: Session = Depends(get_db),
   
#     state_id: int = None,
#     country_id:int = None
#     ):
    
#     state_data = get_all_state(db=db, state_id=state_id, country_id=country_id )
#     return state_data

# @router.post("/", status_code=status.HTTP_200_OK)
# def create_state_route(state_create: CreateStateSchema, db: Session = Depends(get_db), current_user: UserModel = Depends(get_current_user)):
    
#     new_state = create_state(db=db, state_service=state_create, current_user=current_user)
#     return new_state

# @router.put("/{state_id}", status_code=status.HTTP_200_OK)
# def update_state_route(state_id: int, state_update: UpdateStateSchema, db: Session = Depends(get_db), current_user: UserModel = Depends(get_current_user)):
    
#     db_state = update_state(db=db, state_id=state_id, state_service=state_update, current_user=current_user)

#     if db_state is None:
#         raise HTTPException(status_code=404, detail="State not found")
#     return db_state

# @router.delete("/{state_id}",  response_model= DeleteStateSchema)
# def delete_state_endpoint(
#     state_id: int,
#     db: Session = Depends(get_db),
#     current_user: UserModel = Depends(get_current_user)
#     ):
#     """
#     Soft delete a state by ID.
#     """
   
#     delete_state(db, state_id)
    
    
#     return {"message" : "State deleted successfully",}
