from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.utils.auth import get_current_user
from typing import Optional
from app.modules.user.user_model import UserModel
from app.modules.menu_privilege.menuPrivilege_service import get_all_menuPrivilegeService,get_all_menuList, create_menuPrivilegeService,update_menu_privileges,delete_menu_privilege
from app.modules.menu_privilege.menuPrivilege_schema import CreateMenuPrivilegeSchema,DeleteMenuPrivilegeSchema,UpdateMenuPrivilegeSchema
from app.utils.logger_config import logger


router = APIRouter()

@router.get("/", status_code=status.HTTP_200_OK)
def get_list_menu_privilege_endpoint(
    db: Session = Depends(get_db),current_user: UserModel = Depends(get_current_user), menu_privilege_id:Optional[int] = Query(None, description="Filter by id"),
    role_name: Optional[str] = Query(None, description="Filter by role name"),
    menu_name: Optional[str] = Query(None, description="Filter by menu name"),):
    
    logger.info("Fetching menu privileges. Filters - ID: %s, Role: %s, Menu: %s", menu_privilege_id, role_name, menu_name)
    
    menu_privilege_data = get_all_menuPrivilegeService(db=db, current_user=current_user, menu_privilege_id=menu_privilege_id, role_name=role_name, menu_name=menu_name )
    logger.info("Fetched %d menu privileges", len(menu_privilege_data))
    return menu_privilege_data



@router.get("/menu-list", status_code=status.HTTP_200_OK)
def get_list_menu_list_endpoint(db: Session = Depends(get_db),current_user: UserModel = Depends(get_current_user), role_id:Optional[int] = Query(None, description="Filter by role id"),):
    
    # logger.info("Fetching menu list for Role ID: %s", role_id)
    
    menu_privilege_data = get_all_menuList(db=db, current_user=current_user, role_id=role_id)
    logger.info("Fetched %d menus for role", len(menu_privilege_data))
    return menu_privilege_data


@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_new_menu_privilege_endpoint(
    menuPrivilege:CreateMenuPrivilegeSchema,
    db: Session=Depends(get_db),
    current_user: UserModel= Depends(get_current_user)
    
    ):

    try:
        logger.info("Creating new menu privilege: %s", menuPrivilege)
        new_menu_privilege = create_menuPrivilegeService(db=db,menuPrivilege_service=menuPrivilege,current_user=current_user)
        logger.info("Menu privilege created with ID(s): %s", new_menu_privilege)
        
    except  Exception as e:
        logger.error("Error creating menu privilege: %s", str(e))
        raise HTTPException(
            status_code=400,
            detail=f"Error creating menu privilege:{str(e)}"
        )
        
    return{
        "menuPrivileges": new_menu_privilege
        }


@router.put("/{role_id}", status_code=status.HTTP_200_OK)
def update_existing_menuPrivilege_endpoint(
    role_id: int,
    menuPrivilege:UpdateMenuPrivilegeSchema,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
    
):
    logger.info("Updating menu privileges for Role ID: %s", role_id)
    updated_data = update_menu_privileges(db=db, menu_privilege_service=menuPrivilege, current_user=current_user, role_id=role_id)
    logger.info("Updated menu privileges for Role ID: %s", role_id)
    

    return updated_data


@router.delete("/{menu_privilege_id}",  response_model= DeleteMenuPrivilegeSchema)
def delete_menuPrivilege_endpoint(
    menu_privilege_id: int,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
    ):
    """
    Soft delete a menu privilege by ID.
    """
    logger.info("Deleting menu privilege with ID: %s", menu_privilege_id)
    delete_menu_privilege(db, menu_privilege_id, current_user)
    logger.info("Menu privilege with ID %s deleted successfully", menu_privilege_id)
    
    
    
    return {"message" : "Menu privilege deleted successfully",}


    