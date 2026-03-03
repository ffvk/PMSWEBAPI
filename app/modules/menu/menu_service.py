from sqlalchemy.orm import Session
import json
from fastapi import HTTPException,status
from app.modules.menu.menu_model import MenuModel
from app.modules.user.user_model import UserModel
from app.utils.logger_config import logger


def get_all_menus(db: Session , current_user:UserModel):

    try:
        logger.info(f"Fetching all menus by user_id={current_user.user_id}")
        menu_data = db.query(MenuModel).filter(MenuModel.is_deleted == False).all()

        if not menu_data:
            logger.warning("No menu data found")
            raise HTTPException(
                status_code = status.HTTP_404_NOT_FOUND ,
                detail = "No Menu  found"
            )
            
            
        logger.info(f"{len(menu_data)} menus retrieved successfully")
        return {
        "message": "Menu  retrieved successfully",
        "total": len(menu_data),
        "menu": menu_data
        }
    
    except Exception as e:
        logger.error(f"Error retrieving menus: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))
