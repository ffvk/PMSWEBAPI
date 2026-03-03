from fastapi import APIRouter, HTTPException, Depends, status, Form
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.utils.auth import get_current_user
from app.modules.user.user_model import UserModel
from app.modules.menu.menu_model import MenuModel
from app.modules.menu.menu_service import get_all_menus
from app.utils.logger_config import logger


router = APIRouter()


@router.get("/", status_code=status.HTTP_200_OK)
def get_all_menus_endpoint(
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
    ):
   
   logger.info(f"API call: GET /menus by user_id={current_user.user_id}")
   all_menus = get_all_menus(db=db, current_user=current_user)
   logger.info("Successfully fetched menus in endpoint")
   return all_menus
