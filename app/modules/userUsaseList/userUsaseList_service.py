from sqlalchemy.orm import Session
import json
from fastapi import HTTPException,status
from app.modules.user.user_model import UserModel
from app.modules.userUsaseList.userUsaseList_model import UserUsaseListModel
from app.utils.logger_config import logger

def get_all_userUsaseLists(db: Session , current_user:UserModel):

    try:
        logger.info("Fetching all user usage lists.")
        query = db.query(UserUsaseListModel).filter(UserUsaseListModel.is_deleted == False)

        userUsase_data = query.all()

        if not userUsase_data:
            logger.warning("No User Usase List found.")
            raise HTTPException(
                status_code = status.HTTP_404_NOT_FOUND ,
                detail = "No User Usase List found"
            )
        
        logger.info(f"{len(userUsase_data)} user usage lists retrieved successfully.")
        return {
        "message": "User Usase Lists retrieved successfully",
        "total": len(userUsase_data),
        "user_usase_lists": userUsase_data
        }
    
    except Exception as e:
        logger.error(f"Error retrieving user usage lists: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))
    

def get_userUsaseList_by_id(db: Session, user_id: int, current_user: UserModel):
    logger.info(f"Fetching user usage list by user ID: {user_id}")
    query = db.query(UserUsaseListModel).filter(UserUsaseListModel.user_id == user_id, UserUsaseListModel.is_deleted == False)

    getUserUsase = query.all()
    
    if not getUserUsase:
        logger.warning(f"User usage list not found for user ID: {user_id}")  
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User usase list not found"
        )

    logger.info(f"User usage list retrieved successfully for user ID: {user_id}")
    return {
        "message": "User usase list retrieved successfully",
        "total": len(getUserUsase),
        "user_usase_list": getUserUsase
    }


def get_userUsaseList_by_subscription_id(db: Session, subscription_plan_id: int, current_user: UserModel):
    logger.info(f"Fetching user usage list by subscription plan ID: {subscription_plan_id}")
    query = db.query(UserUsaseListModel).filter(
        UserUsaseListModel.subscription_plan_id == subscription_plan_id,
        UserUsaseListModel.user_id == current_user.user_id,
        UserUsaseListModel.is_plan_renew == True,  
        UserUsaseListModel.is_deleted == False)

    getUserUsaseSubs = query.all()

    if not getUserUsaseSubs:
        logger.warning(f"User usage list not found for subscription plan ID: {subscription_plan_id}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User usase list not found"
        )

    logger.info(f"User usage list retrieved successfully for subscription plan ID: {subscription_plan_id}")
    return {
        "message": "User usase list retrieved successfully",
        "total": len(getUserUsaseSubs),
        "user_usase_subs_list": getUserUsaseSubs
    }
