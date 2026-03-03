from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.utils.auth import get_current_user
from typing import Optional
from app.modules.user.user_model import UserModel
from app.modules.menuPermissions.menuPermission_service import get_all_menuPermission
from app.utils.logger_config import logger

router = APIRouter()

@router.get("/", status_code=status.HTTP_200_OK)
def get_list_menu_permission_endpoint(
    db: Session = Depends(get_db),current_user: UserModel = Depends(get_current_user),
    # permission_name: Optional[str] = Query(None, description="Filter by permission name"),
    menu_name: Optional[str] = Query(None, description="Filter by menu name"),):
    logger.info(f"User {current_user.user_id} requested menu permissions. Filter - menu_name: {menu_name}")
    
    menu_permission_data = get_all_menuPermission(db=db, current_user=current_user, menu_name=menu_name )
    logger.info("Menu permissions successfully retrieved and returned.")
    
    return menu_permission_data