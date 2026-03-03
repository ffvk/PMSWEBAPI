from sqlalchemy.orm import Session
import json
from typing import Optional
from fastapi import HTTPException,status
from app.modules.user.user_model import UserModel
from app.modules.role.role_model import RoleModel
from app.modules.role.role_schema import CreateRoleSchema, UpdateRoleSchema
from app.utils.logger_config import logger


def get_all_roles(
        db: Session , 
        current_user:UserModel,
        page: int = 1,
        page_size: int =100,
        role_name: Optional[str] = None,
        role_id: Optional[int] = None,
        is_active: Optional[bool] = None,
        ):

    skip = (page - 1) * page_size
    limit = page_size

    try:
        query = db.query(RoleModel).filter(RoleModel.is_deleted == False)


        if role_name:
            query = query.filter(RoleModel.role_name == role_name)

        if role_id:
            query = query.filter(RoleModel.role_id == role_id)

        if is_active is not None:
            query = query.filter(RoleModel.is_active == is_active)

        role_data = query.offset(skip).limit(limit).all()

        if not role_data:
            logger.info("No roles found for filters: role_name=%s, role_id=%s", role_name, role_id)
            raise HTTPException(
                status_code = status.HTTP_404_NOT_FOUND ,
                detail = "No Role found"
            )
        
        logger.info("Roles retrieved successfully by user_id=%s", current_user.user_id)
        return {
        "message": "Roles retrieved successfully",
        "total": len(role_data),
        "page": page,
        "page_size": page_size,
        "roles": role_data
        }
    
    except Exception as e:
        logger.error("Error retrieving roles: %s", str(e))
        raise HTTPException(status_code=500, detail=str(e))
    

def get_role_by_id(db: Session, role_id: int, current_user: UserModel):
   
    get_role = db.query(RoleModel).filter(RoleModel.role_id == role_id, RoleModel.is_deleted == False).first()

    if not get_role:
        logger.warning("Role ID %s not found", role_id)
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Role not found"
        )
    
    # user_dict = {user.user_id: user.first_name for user in db.query(UserModel).all()}
    user_dict = {user.user_id: f"{user.first_name} {user.last_name}" for user in db.query(UserModel).all()}

    get_role.created_by_name = user_dict.get(get_role.created_by, 'Unknown')
    get_role.updated_by_name = user_dict.get(get_role.updated_by, 'Unknown')


    logger.info("Role ID %s retrieved by user_id=%s", role_id, current_user.user_id)

    return {
        "message": "Role retrieved successfully",
        "role": get_role
    }


def create_role(db: Session, role_service_data: CreateRoleSchema, current_user: UserModel):
    
    try:
        existing_role = db.query(RoleModel).filter(
            RoleModel.role_name == role_service_data.role_name).first()
        
        if existing_role:
            raise HTTPException(status_code=400, detail="Role already exists")
        
        role_dict = role_service_data.dict(exclude_unset=True)
        role_dict["created_by"] = current_user.user_id
        new_role = RoleModel(**role_dict)
    
    # Add the new order_item to the database session and commit the changes
        db.add(new_role)
        db.commit()
        db.refresh(new_role)
        
        # Return the newly created order_item
        logger.info("Role created successfully by user_id=%s", current_user.user_id)
        
        return {
            "message": "Role created successfully",
            "role": new_role
        }
    
    except Exception as e:
        db.rollback()
        logger.error("Error creating role: %s", str(e))
        raise HTTPException(status_code=400, detail=f"{str(e)}")



def update_role(
    db: Session, role_id: int, role_service_data: UpdateRoleSchema, current_user: UserModel
):
    try:
        # Fetch existing order item
        get_update_role = db.query(RoleModel).filter(
            RoleModel.role_id == role_id, RoleModel.is_deleted == False
        ).first()

        if not get_update_role:
            logger.warning("Role ID %s not found for update", role_id)
            raise HTTPException(status_code=404, detail="Role not found")


        # Convert schema to dictionary and update only provided fields
        update_data = role_service_data.dict(exclude_unset=True)
        update_data["updated_by"] = current_user.user_id

        for key, value in update_data.items():
        #     if key == 'dimention_type' and value:
        #         value = DimentionTypeEnum(value)
            setattr(get_update_role, key, value)

        # Commit changes to the database
        db.commit()
        db.refresh(get_update_role)
        logger.info("Role ID %s updated successfully by user_id=%s", role_id, current_user.user_id)

        return {
        "message": "Role updated successfully",
        "role": get_update_role
        }

    except Exception as e:
        logger.error("Error updating role ID %s: %s", role_id, str(e))
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail=f"Error updating role: {str(e)}")


def delete_existing_role(db: Session, role_id: int, current_user: UserModel):
   
    deleted_role = db.query(RoleModel).filter(RoleModel.role_id == role_id, RoleModel.is_deleted == False).first()
    
    if not deleted_role:
        logger.warning("Role ID %s not found or already deleted", role_id)
        
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail="Role not found or already deleted"
            )
        
    
    
    deleted_role.is_deleted = True  # Mark as deleted (soft delete)
    deleted_role.is_active = False
    db.commit()  # Commit the changes
    db.refresh(deleted_role)  # Refresh to update the state
    
    logger.info("Role ID %s soft-deleted by user_id=%s", role_id, current_user.user_id)
    return deleted_role
