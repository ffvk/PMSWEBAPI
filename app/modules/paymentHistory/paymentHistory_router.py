from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.utils.auth import get_current_user
from typing import Optional
from datetime import datetime
from app.modules.user.user_model import UserModel
from app.modules.paymentHistory.paymentHistory_service import get_payment_history , get_total_revenue
from app.utils.logger_config import logger


router = APIRouter()


@router.get("/",status_code=status.HTTP_200_OK)
def get_payment_history_endpoint ( 
    db:Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    user_id: Optional[int]= None,
    user_name: Optional[str] = None,
    subscription_plan_id: Optional[str] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    payment_status: Optional[str] = None,
    ):

    logger.info(
        f"Fetching payment history for user_id={user_id}, "
        f"user_name={user_name}, subscription_plan_id={subscription_plan_id}, "
        f"start_date={start_date}, end_date={end_date}, page={page}, page_size={page_size}"
    )
    get_paymentHistory_data = get_payment_history(db=db, current_user=current_user, user_id=user_id, user_name=user_name, subscription_plan_id=subscription_plan_id, start_date=start_date, end_date=end_date, payment_status=payment_status, page=page, page_size=page_size)

    logger.info(f"Payment history retrieved successfully: {get_paymentHistory_data}")
    return get_paymentHistory_data


@router.get("/monthly/revenue", status_code=status.HTTP_200_OK)
def get_monthly_revenue_endpoint(
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
    month: Optional[str] = Query(None, description="Filter revenue by month name e.g. Jan, Feb"),
):
    logger.info(f"Fetching monthly revenue for month={month}")
    revenue_data = get_total_revenue(
        db=db,
        current_user=current_user,
        month=month
    )

    logger.info(f"Monthly revenue retrieved successfully: {revenue_data}")
    return revenue_data




