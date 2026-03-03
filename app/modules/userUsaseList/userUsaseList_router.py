from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.utils.auth import get_current_user
from app.modules.user.user_model import UserModel
from app.modules.userUsaseList.userUsaseList_service import get_all_userUsaseLists, get_userUsaseList_by_id, get_userUsaseList_by_subscription_id
from app.utils.logger_config import logger  

router = APIRouter()


@router.get("/", status_code=status.HTTP_200_OK)
def get_all_userUsaseLists_endpoint(db: Session = Depends(get_db),current_user: UserModel = Depends(get_current_user)):
    logger.info(f"User {current_user.user_id} is requesting all user usage lists.")
    userUsases_data = get_all_userUsaseLists(db=db, current_user=current_user)
    logger.info("All user usage lists fetched successfully.")
    return userUsases_data



@router.get("/{user_id}",status_code=status.HTTP_200_OK)
def get_userUsaseList_by_id_endpoint (user_id:int, db:Session = Depends(get_db),current_user: UserModel = Depends(get_current_user)):
    logger.info(f"User {current_user.user_id} is requesting usage list for user ID: {user_id}")
    get_userUsase_data = get_userUsaseList_by_id(db=db, user_id=user_id, current_user=current_user)
    logger.info(f"Usage list for user ID {user_id} fetched successfully.")

    return get_userUsase_data


@router.get("/subscription/{subscription_plan_id}",status_code=status.HTTP_200_OK)
def get_userUsaseList_by_subscription_id_endpoint (subscription_plan_id:int, db:Session = Depends(get_db),current_user: UserModel = Depends(get_current_user)):
    logger.info(f"User {current_user.user_id} is requesting usage list for subscription plan ID: {subscription_plan_id}")

    get_userUsaseSubs_data = get_userUsaseList_by_subscription_id(db=db, subscription_plan_id=subscription_plan_id, current_user=current_user)
    logger.info(f"Usage list for subscription plan ID {subscription_plan_id} fetched successfully.")

    return get_userUsaseSubs_data