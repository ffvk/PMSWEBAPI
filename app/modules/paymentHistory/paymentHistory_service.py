from sqlalchemy.orm import Session
import json
from sqlalchemy import func, or_ , and_ , cast, Float
from typing import Optional, Dict
from datetime import datetime
from fastapi import HTTPException,status
from app.modules.user.user_model import UserModel
from app.modules.paymentHistory.paymentHistory_model import PaymentHistoryModel
from app.modules.role.role_model import RoleModel
from app.modules.subscription_plan.subscriptionPlan_model import SubscriptionPlanModel
from app.utils.logger_config import logger
import re


def get_payment_history(
    db: Session, 
    current_user: UserModel, 
    page: int = 1,
    page_size: int = 100,
    user_id: int = None,
    user_name: Optional[str] = None,
    subscription_plan_id: Optional[str] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    payment_status : Optional[str] = None,
):
    
    logger.info(
        f"Fetching payment history with parameters: user_id={user_id}, "
        f"user_name={user_name}, subscription_plan_id={subscription_plan_id}, "
        f"start_date={start_date}, end_date={end_date}, page={page}, page_size={page_size}"
    )

    skip = (page - 1) * page_size
    limit = page_size

    try:

        # user = db.query(UserModel).filter(UserModel.user_id == user_id, UserModel.is_deleted == False).first()
        # Fetch role of the current user
        role = db.query(RoleModel).filter(RoleModel.role_id == current_user.role_id).first()

        if not role:
            logger.error(f"User role not found for user_id={user_id}")
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User role not found"
            )

        query = db.query(PaymentHistoryModel)\
            .join(UserModel, PaymentHistoryModel.user_id == UserModel.user_id, isouter=True)\
            .join(SubscriptionPlanModel, PaymentHistoryModel.subscription_plan_id == SubscriptionPlanModel.subscription_plan_id, isouter=True)

        # Superadmin-specific filter
        if re.sub(r'[^a-zA-Z]', '', role.role_name).lower() == "superadmin":
            if user_id:
                query = query.filter(PaymentHistoryModel.user_id == user_id)

            if user_name:
                query = query.filter(
                    or_(
                        UserModel.first_name.ilike(f"%{user_name}%"),
                        UserModel.last_name.ilike(f"%{user_name}%")
                    )
                )

        else:
            query = query.filter(PaymentHistoryModel.user_id == current_user.user_id, )

        if subscription_plan_id:
            query = query.filter(SubscriptionPlanModel.subscription_plan_id == subscription_plan_id)


        if start_date and end_date:
            query = query.filter(
                and_(
                    func.date(PaymentHistoryModel.created_at) >= start_date,
                    func.date(PaymentHistoryModel.created_at) <= end_date
                )
            )
        elif start_date:
            query = query.filter(func.date(PaymentHistoryModel.created_at) >= start_date)
        elif end_date:
            query = query.filter(func.date(PaymentHistoryModel.created_at) <= end_date)


        if payment_status:
            query = query.filter(PaymentHistoryModel.payment_status == payment_status)

        query = query.filter(PaymentHistoryModel.is_deleted == False)
        query = query.order_by(PaymentHistoryModel.created_at.desc())
        total = query.count()
        payment_history_data = query.offset(skip).limit(limit).all()


        for payment in payment_history_data:
            user_info = db.query(UserModel.first_name, UserModel.last_name)\
                          .filter(UserModel.user_id == payment.user_id).first()
            if user_info:
                first_name, last_name = user_info
                payment.user_name = f"{first_name} {last_name}"
            else:
                payment.user_name = None

            payment.price = db.query(SubscriptionPlanModel.price)\
                              .filter(SubscriptionPlanModel.subscription_plan_id == payment.subscription_plan_id)\
                              .scalar()

        if not payment_history_data:
            logger.warning(f"No payment history found for user_id={user_id}")
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No Payment History found"
            )

        logger.warning(f"Get payment history succesfully={payment_history_data}")
        return {
            "message": "Payment History retrieved successfully",
            "total":total,
            "page": page,
            "page_size": page_size,
            "payment_history": payment_history_data
        }

    except Exception as e:
        logger.error(f"Error fetching payment history: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


def get_total_revenue(
    db: Session,
    current_user: UserModel,
    month: Optional[str] = None  # Expect short month name like 'jan', 'feb', ...
) -> Dict[str, object]:
    
    logger.info(f"Fetching total revenue for month={month}")

    all_months = ["jan", "feb", "mar", "apr", "may", "jun",
                  "jul", "aug", "sep", "oct", "nov", "dec"]

    query = db.query(
        func.date_format(PaymentHistoryModel.created_at, '%Y-%m').label('month'),
        func.date_format(PaymentHistoryModel.created_at, '%b').label('month_name'),  # short month name
        func.sum(cast(PaymentHistoryModel.transaction_amount, Float)).label('monthly_revenue')
    ).filter(
        PaymentHistoryModel.is_deleted == False
    )

    if month:
        month = month.lower()[:3]
        if month not in all_months:
            logger.error(f"Invalid month format provided: {month}")
            raise HTTPException(status_code=400, detail="Invalid month format. Use Jan, Feb, etc.")

        # Filter by short month name (e.g. 'Jan', 'Feb') - using capitalized form
        query = query.filter(func.date_format(PaymentHistoryModel.created_at, '%b') == month.capitalize())

    query = query.group_by(
        func.date_format(PaymentHistoryModel.created_at, '%Y-%m'),
        func.date_format(PaymentHistoryModel.created_at, '%b')
    ).order_by(
        func.date_format(PaymentHistoryModel.created_at, '%Y-%m')
    )

    results = query.all()

    monthly_revenue_list = []
    total_revenue = 0.0

    for result in results:
        monthly_amount = result.monthly_revenue or 0.0
        total_revenue += monthly_amount
        monthly_revenue_list.append({
            "month": result.month,  # 'YYYY-MM' format
            "month_name": result.month_name,  # e.g. 'Jan'
            "monthly_revenue": round(monthly_amount, 2)
        })

    logger.info(f"Total revenue retrieved successfully: {total_revenue}")

    return {
        "monthly_revenue": monthly_revenue_list,
        "total_revenue": round(total_revenue, 2)
    }



