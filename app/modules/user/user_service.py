from sqlalchemy.orm import Session
import json
from typing import Optional
from fastapi import HTTPException,status
from app.modules.user.user_model import UserModel
from app.modules.user.user_schema import CreateUserSchema, UpdateUserSchema, UpdateUserRoleSchema, UpdateUserEmailSchema, AssignFreeTrailSchema, SubscribePlanSchema
from app.modules.role.role_model import RoleModel
from app.modules.subscription_plan.subscriptionPlan_model import SubscriptionPlanModel
from app.utils.password import hash_password, generate_strong_password
from app.utils.email import  send_welcome_email
from app.modules.user.auth_service import send_confirm_subscription_email
from app.modules.userUsaseList.userUsaseList_model import UserUsaseListModel
from app.modules.subscription_plan.subscriptionPlan_model import SubscriptionPlanModel
from datetime import datetime, timedelta
import enum
from sqlalchemy.sql import func, extract, or_
from sqlalchemy import or_, and_, not_
from app.modules.imageFiles.imageFile_model import ImageFileModel
from app.modules.paymentHistory.paymentHistory_model import PaymentHistoryModel
from app.utils.logger_config import logger
import time



def get_all_user_name(
    db: Session , 
    current_user:UserModel ,
    user_name: Optional[str] = None,
    user_id: Optional[str] = None,
    ):
    try:
        query = db.query(UserModel)

        if user_name:
            query = query.filter(
                or_(
                    UserModel.first_name.ilike(f"%{user_name}%"),
                    UserModel.last_name.ilike(f"%{user_name}%")
                )
            )

        if user_id:
            query = query.filter(UserModel.user_id == user_id)

        users = query.all()

        return [
            {
                "user_id": user.user_id,
                "user_name": f"{user.first_name} {user.last_name}"
            }
            for user in users
        ]

    except Exception as e:
        # logging.exception("Error fetching user names")
        raise HTTPException(status_code=500, detail=str(e))

def get_all_users(
        db: Session , 
        current_user:UserModel ,
        page: int = 1,
        page_size: int =100,
        user_name: Optional[str] = None,
        user_id: Optional[str] = None,
        email: Optional[str] = None,
        phone_number: Optional[str] = None,
        role_name: Optional[str] = None,
        role_id: Optional[int] = None,
        subscription_plan_id: Optional[int] = None,
        is_active: Optional[bool] = None,
        month: Optional[str] = None

        ):
    
    start_time = time.perf_counter()

    skip = (page - 1) * page_size
    limit = page_size

    logger.info(f"Fetching users - page: {page}, page_size: {page_size}, filters: "
                f"user_name={user_name}, user_id={user_id}, email={email}, phone_number={phone_number}, "
                f"role_name={role_name}, role_id={role_id}, subscription_plan_id={subscription_plan_id}, month={month}")


    try:

        all_months = ["jan", "feb", "mar", "apr", "may", "jun",
                      "jul", "aug", "sep", "oct", "nov", "dec"]

        if month:
            month = month.lower()[:3]
            if month not in all_months:
                logger.warning(f"Invalid month received: {month}")
                raise HTTPException(status_code=400, detail="Invalid month format. Use Jan, Feb, etc.")

            # Hit only monthly aggregate logic if month is passed
            results = (
                db.query(
                    func.date_format(UserModel.created_at, "%b").label("month"),
                    func.date_format(UserModel.created_at, "%Y-%m").label("sort_month"),
                    func.count(UserModel.user_id).label("count")
                )
                .filter(
                    UserModel.is_deleted == False,
                    func.date_format(UserModel.created_at, "%b") == month.capitalize(),
                )
                .group_by("month", "sort_month")
                .order_by("sort_month")
                .all()
            )

            monthly_data = [{"month": row.month, "count": row.count} for row in results]
            total = sum(row.count for row in results)

            elapsed = time.perf_counter() - start_time
            logger.info(f"Monthly subscriber data retrieved - month: {month.capitalize()}, total: {total}, took {elapsed:.3f}s , {monthly_data}")

            return {
                "message": f"Subscriber data for month: {month.capitalize()} retrieved successfully",
                "total": total,
                "monthly_data": monthly_data,
            }
        
        else: 

            query = db.query(UserModel)\
            .join(RoleModel,UserModel.role_id == RoleModel.role_id, isouter=True)\
            .join(SubscriptionPlanModel,UserModel.subscription_plan_id == SubscriptionPlanModel.subscription_plan_id, isouter=True)
            
            if user_name:
                query = query.filter(
                    or_(
                        UserModel.first_name.ilike(f"%{user_name}%"),
                        UserModel.last_name.ilike(f"%{user_name}%")
                    )
                )

            if user_id:
                query = query.filter(UserModel.user_id == user_id)

            if email:
                query = query.filter(UserModel.email == email)

            if phone_number:
                query = query.filter(UserModel.phone_number == phone_number)

            if role_name:
                query = query.filter(RoleModel.role_name == role_name)

            if role_id:
                query = query.filter(RoleModel.role_id == role_id)

            if subscription_plan_id:
                query = query.filter(SubscriptionPlanModel.subscription_plan_id == subscription_plan_id)

            if is_active is not None:
                query = query.filter(UserModel.is_active == is_active)

            query = query.filter(UserModel.is_deleted == False).order_by(UserModel.created_at.desc())
            total = query.count()
            user_data = query.offset(skip).limit(limit).all()

            if not user_data:
                logger.warning(f"No users found matching the provided filters.{user_data}")
                raise HTTPException(
                    status_code = status.HTTP_404_NOT_FOUND ,
                    detail = "No User found"
                )
            

            for user in user_data:
                user.role_name = db.query(RoleModel.role_name).filter(RoleModel.role_id == user.role_id).scalar()
                user.subscription_plan_name = db.query(SubscriptionPlanModel.subscription_plan_name).filter(SubscriptionPlanModel.subscription_plan_id == user.subscription_plan_id).scalar()

            elapsed = time.perf_counter() - start_time
            logger.info(f"Users retrieved successfully - total: {total}, page: {page}, took {elapsed:.3f}s, {user}")


            return {
            "message": "Users retrieved successfully",
            "total": total,
            "page": page,
            "page_size": page_size,
            "users": user_data
            }
    
    except Exception as e:
        elapsed = time.perf_counter() - start_time
        logger.error(f"Failed to retrieve users - error: {str(e)} - took {elapsed:.3f}s")
        raise HTTPException(status_code=500, detail=str(e))
    

def get_user_by_id(db: Session, user_id: int, current_user: UserModel):
   
    start_time = time.perf_counter()
    logger.info(f"Fetching user by ID: {user_id}")

    query = db.query(UserModel).filter(UserModel.user_id == user_id, UserModel.is_deleted == False)
    
    getUser= query.first()

    if not getUser:
        logger.warning(f"User with ID {user_id} not found or has been deleted.")    
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    user_dict = {user.user_id: f"{user.first_name} {user.last_name}" for user in db.query(UserModel).all()}
    getUser.created_by_name = user_dict.get(getUser.created_by, 'Unknown')
    getUser.updated_by_name = user_dict.get(getUser.updated_by, 'Unknown')

    getUser.role_name = db.query(RoleModel.role_name).filter(RoleModel.role_id == getUser.role_id).scalar() or "No Role"

    elapsed = time.perf_counter() - start_time
    logger.info(f"User {user_id} retrieved successfully in {elapsed:.3f}s , {getUser}")

    return {
        "message": "User retrieved successfully",
        "user": getUser
    }


def create_user(db: Session, user_service_data: CreateUserSchema, current_user: UserModel):
    
    start_time = time.perf_counter()
    logger.info(f"Create user attempt by user_id: {current_user.user_id}")
    try:

        generated_password = generate_strong_password()
        hashed_password = hash_password(generated_password)

        user_dict = user_service_data.dict(exclude_unset=True)

        if "email" not in user_dict or not user_dict["email"]:
            logger.warning(f"User creation failed: email not provided, {user_dict}")
            raise HTTPException(status_code=400, detail="Email is required to create a user")
        
        user_dict["password_hash"] = hashed_password
        user_dict["created_by"] = current_user.user_id
        new_user = UserModel(**user_dict)
    
    # Add the new order_item to the database session and commit the changes
        db.add(new_user)
        db.commit()
        db.refresh(new_user)

        logger.info(f"New user created with ID: {new_user.user_id}, email: {new_user.email}")

        send_welcome_email(
        to_email=user_dict["email"],
        first_name=user_dict["first_name"],
        last_name=user_dict["last_name"],
        password=generated_password
    )
        logger.info(f"Welcome email sent to: {user_dict['email']}")
        logger.info(f"User created successfully: {new_user}")

        return {
            "message": "User created successfully",
            "user": new_user
        }
    
    except Exception as e:
        db.rollback()
        logger.exception(str(e))
        raise HTTPException(status_code=400, detail=f"Error {str(e)}")


def update_user(
    db: Session, user_id: int, user_service_data: UpdateUserSchema, current_user: UserModel
):
    start_time = time.perf_counter()
    logger.info(f"Update request for user_id: {user_id} by user_id: {current_user.user_id}")
    try:
        get_update_user = db.query(UserModel).filter(
            UserModel.user_id == user_id, UserModel.is_deleted == False
        ).first()

        if not get_update_user:
            logger.warning(f"User with ID {get_update_user} not found or already deleted.")
            raise HTTPException(status_code=404, detail="User not found")

        update_data = user_service_data.dict(exclude_unset=True)
        update_data["updated_by"] = current_user.user_id

        for key, value in update_data.items():
            setattr(get_update_user, key, value)

        elapsed = time.perf_counter() - start_time
        logger.info(f"User ID {user_id} updated successfully by user_id: {current_user.user_id} in {elapsed:.3f}s")

        # Commit changes to the database
        db.commit()
        db.refresh(get_update_user)
        logger.info(f"User updated successfully by : {get_update_user}")
        return {
        "message": "User updated successfully",
        "user": get_update_user
        }

    except Exception as e:
        elapsed = time.perf_counter() - start_time
        logger.error(f"Failed to update user_id: {user_id} - Error: {str(e)} - Duration: {elapsed:.3f}s")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail=f"Error {str(e)}")


def delete_existing_user(db: Session, user_id: int, current_user: UserModel):
    start_time = time.perf_counter()
    logger.info(f"Delete request received for user_id: {user_id} by user_id: {current_user.user_id}")

    deleted_user = db.query(UserModel).filter(UserModel.user_id == user_id, UserModel.is_deleted == False).first()
    
    if not deleted_user:
        logger.warning(f"User ID {user_id} not found or already deleted.")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail="User not found or already deleted"
            )
        
    deleted_user.is_deleted = True 
    deleted_user.is_active = False
    db.commit()  
    db.refresh(deleted_user) 
    
    elapsed = time.perf_counter() - start_time
    logger.info(f"User ID {user_id} soft deleted by user_id: {current_user.user_id} in {elapsed:.3f}s, {deleted_user}")
    
    return deleted_user


def update_user_role(db: Session, user_id: int, update_user_role_data:UpdateUserRoleSchema,  current_user: UserModel):

    start_time = time.perf_counter()
    logger.info(f"Request to update role for user_id: {user_id} by user_id: {current_user.user_id}")

    get_user = db.query(UserModel).filter(UserModel.user_id == user_id, UserModel.is_deleted == False).first()
    get_role = db.query(RoleModel).all()

    if not get_user:
        logger.warning(f"User ID {get_user} not found.")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail="User not found"
            )

    if not get_role:
        logger.warning(f"User ID {get_role} not found.")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail="Role not found"
        )

    get_user.role_id = update_user_role_data.role_id
    db.commit()
    db.refresh(get_user)

    logger.info(f"User role update successfullty: {get_user}")
    return {"message": "User role updated successfully",
            "user_role" : get_user}
    

def update_user_email(
    db: Session, 
    user_id: int, 
    update_user_email_data: UpdateUserEmailSchema, 
    current_user: UserModel 
    ):

    try:
            logger.info(f"Start updating email for user_id: {user_id}")
            get_user_data = db.query(UserModel).filter(
                UserModel.user_id == user_id, UserModel.is_deleted == False
            ).first()

            if not get_user_data:
                logger.warning(f"User with id {get_user_data} not found or deleted")
                raise HTTPException(status_code=404, detail="User not found")


            if not hasattr(update_user_email_data, "email") or not update_user_email_data.email:
                logger.warning(f"No email provided in update_user_email_data for user_id: {update_user_email_data}")
                raise HTTPException(status_code=400, detail="Email is required")

            logger.info(f"Updating email for user_id {user_id} to {update_user_email_data.email}")
            get_user_data.email = update_user_email_data.email
            get_user_data.updated_by = current_user.user_id

         
            db.commit()
            db.refresh(get_user_data)
            logger.info(f"Email updated successfully for user_id: {get_user_data    }")

            return {
                "message": "Email updated successfully",
                "user_email": get_user_data
                }

    except Exception as e:  
        logger.error(f"Error updating email for user_id: {user_id} - {str(e)}")        
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail=f"Error {str(e)}")


def assign_free_trails(db: Session, user_id: int, assign_freeTrail_service:AssignFreeTrailSchema, current_user: UserModel):
    try:
        logger.info(f"Assigning free trial for user_id: {user_id}")
        get_user = db.query(UserModel).filter(UserModel.user_id == user_id, UserModel.is_deleted == False).first()

        if not get_user:
            logger.warning(f"User not found: user_id={get_user}")
            raise HTTPException(status_code=404, detail="User not found")
        
        if not get_user.is_active:
            logger.warning(f"User not active: user_id={get_user.is_active}")
            raise HTTPException(status_code=403, detail="User is not verified")

        logger.info(f"Assigning trial_period_days={assign_freeTrail_service.trial_period_days} to user_id={user_id}")
        get_user.trial_period_days = assign_freeTrail_service.trial_period_days
        get_user.updated_by = current_user.user_id

        db.commit()
        db.refresh(get_user)

        logger.info(f"Free trial assigned successfully to user_id={user_id}")

        return {"message": "Free trial assigned successfully",
                "assigned_freeTrail": get_user}
    
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=f"Error  {str(e)}")


def get_subscription_duration(billing_cycle) -> int:
    if isinstance(billing_cycle, enum.Enum):
        billing_cycle = billing_cycle.value

    if billing_cycle == "MONTHLY":
        return 30
    elif billing_cycle == "WEEKLY":
        return 7
    elif billing_cycle == "YEARLY":
        return 360
    elif billing_cycle == "DAILY":
        return 1
    else:
        raise ValueError(f"Unsupported billing cycle: {billing_cycle}")


async def subscribe_plan(
    db: Session,
    user_id: int,
    subscription_plan_id: int,
    subscribePlan_service: SubscribePlanSchema,
    current_user: UserModel
):
    try:
        logger.info(f"Starting subscription process for user_id={user_id} with plan_id={subscription_plan_id}")
        get_user = db.query(UserModel).filter(
            UserModel.user_id == user_id,
            UserModel.is_deleted == False
        ).first()

        now = datetime.utcnow()

        if not get_user:
            logger.warning(f"User not found or deleted: user_id={user_id}")
            return {"detail": "User not found or deleted"}

        selected_plan = db.query(SubscriptionPlanModel).filter(
            SubscriptionPlanModel.subscription_plan_id == subscription_plan_id
        ).first()

        # Check if user has an active subscription
        is_active = (
            get_user.subscription_plan_id is not None
            and get_user.subscription_end_date is not None
            and get_user.subscription_end_date > now
        )

        if is_active:
            # User already has an active plan, enqueue the new one
            logger.info(f"User already has an active subscription. Adding plan_id={subscription_plan_id} to upcoming queue.")
            
            if not get_user.upcoming_plan_ids:
                get_user.upcoming_plan_ids = []

            get_user.upcoming_plan_ids.append(subscription_plan_id)

            payment_history = PaymentHistoryModel(
                user_id=get_user.user_id,
                subscription_plan_id=selected_plan.subscription_plan_id,
                subscription_plan_name=selected_plan.subscription_plan_name,
                is_active=False,  # Not active yet
                is_deleted=False,
                created_at=now,
                updated_at=now,
                created_by=current_user.user_id,
                updated_by=current_user.user_id,
                payment_status=subscribePlan_service.payment_status,
                transaction_id=subscribePlan_service.transaction_id,
                transaction_data=subscribePlan_service.transaction_data,
                transaction_amount=subscribePlan_service.transaction_amount,
                currency_code=subscribePlan_service.currency_code,
                upcomming_plan= True,
            )
            db.add(payment_history)

            db.commit()
            return {
                "message": f"Plan queued successfully. Will start after current plan ends or usage limit finishes.",
                "queued_plans": get_user.upcoming_plan_ids
            }

        # Otherwise, start the new plan immediately
        duration_days = get_subscription_duration(selected_plan.billing_cycle.value)
        end_date = now + timedelta(days=duration_days)

        logger.info(f"Subscribing user_id={user_id} to plan_id={subscription_plan_id} for {duration_days} days")

        get_user.subscription_plan_id = subscription_plan_id
        get_user.subscription_start_date = now
        get_user.subscription_end_date = end_date
        get_user.end_notification_sent = False
        get_user.reminder_notification_sent = False

        # Reset renew flag for previous usages
        current_plan_usages = db.query(UserUsaseListModel).filter(
            UserUsaseListModel.user_id == get_user.user_id,
            UserUsaseListModel.subscription_plan_id == get_user.subscription_plan_id
        ).all()

        for usage in current_plan_usages:
            if usage.is_plan_renew:
                usage.is_plan_renew = False

        # Log payment history
        payment_history = PaymentHistoryModel(
            user_id=get_user.user_id,
            subscription_plan_id=selected_plan.subscription_plan_id,
            subscription_plan_name=selected_plan.subscription_plan_name,
            is_active=True,
            is_deleted=False,
            created_at=now,
            updated_at=now,
            created_by=current_user.user_id,
            updated_by=current_user.user_id,
            payment_status=subscribePlan_service.payment_status,
            transaction_id=subscribePlan_service.transaction_id,
            transaction_data=subscribePlan_service.transaction_data,
            transaction_amount=subscribePlan_service.transaction_amount,
            currency_code=subscribePlan_service.currency_code,
            upcomming_plan = False,
        )
        db.add(payment_history)
        db.commit()
        db.refresh(get_user)

        # Send confirmation email
        await send_confirm_subscription_email(
            email=get_user.email,
            user_name=f"{get_user.first_name} {get_user.last_name}",
            plan_name=selected_plan.subscription_plan_name,
            amount_paid=selected_plan.price,
            start_date=now.strftime('%Y-%m-%d'),
            expiry_date=end_date.strftime('%Y-%m-%d')
        )

        logger.info(f"Subscription successful for user_id={user_id}")
        return {
            "message": "Subscription activated successfully",
            "subscribe_user": get_user
        }

    except Exception as e:
        db.rollback()
        logger.error(f"Error during subscription for user_id={user_id}: {str(e)}")
        raise HTTPException(status_code=400, detail=f"Error: {str(e)}")


def activate_next_queued_plan_if_due(db: Session, current_user: UserModel):
    now = datetime.utcnow()

    user = db.query(UserModel).filter(UserModel.user_id == current_user.user_id, UserModel.is_deleted == False).first()

    if not user:
        print("User not found.")
        return
    
    try:
        # ✅ Ensure there are upcoming plans
        if not user.upcoming_plan_ids or len(user.upcoming_plan_ids) == 0:
            print("No upcoming plans found.")
            return

        # ✅ FIFO: pop the first plan ID from the queue
        upcoming = user.upcoming_plan_ids.copy()
        next_plan_id = upcoming.pop(0)
        user.upcoming_plan_ids = upcoming

        next_plan = db.query(SubscriptionPlanModel).filter(
            SubscriptionPlanModel.subscription_plan_id == next_plan_id
        ).first()

        if not next_plan:
            print("Next subscription plan not found.")
            return

        # ✅ Calculate end date based on plan duration
        duration_days = get_subscription_duration(next_plan.billing_cycle.value)
        end_date = now + timedelta(days=duration_days)

        # ✅ Update user subscription info
        user.subscription_plan_id = next_plan.subscription_plan_id
        user.subscription_start_date = now
        user.subscription_end_date = end_date
        user.end_notification_sent = False
        user.reminder_notification_sent = False

        current_plan_usages = db.query(UserUsaseListModel).filter(
            UserUsaseListModel.user_id == user.user_id,
            UserUsaseListModel.subscription_plan_id == user.subscription_plan_id
        ).all()

        for usage in current_plan_usages:
            if usage.is_plan_renew:
                usage.is_plan_renew = False 

                
        payment_history_entry = db.query(PaymentHistoryModel).filter(
            PaymentHistoryModel.user_id == user.user_id,
            PaymentHistoryModel.subscription_plan_id == next_plan_id,
            PaymentHistoryModel.upcomming_plan == True,
            PaymentHistoryModel.is_active == False,
            PaymentHistoryModel.is_deleted == False,
        ).order_by(PaymentHistoryModel.created_at.desc()).first()

        if payment_history_entry:
            payment_history_entry.is_active = True
            payment_history_entry.upcomming_plan = False
            payment_history_entry.updated_at = now
            payment_history_entry.updated_by = current_user.user_id

        # ✅ Commit updates
        db.commit()
        print(f"Auto-activated queued plan for user_id={user.user_id}")

        return {
            "subscription_plan_id": user.subscription_plan_id,
            "subscription_start_date": user.subscription_start_date,
            "subscription_end_date": user.subscription_end_date,
            "end_notification_sent": user.end_notification_sent,
            "reminder_notification_sent": user.reminder_notification_sent,
        }

    except Exception as e:
        db.rollback()
        print(f"Failed to auto-activate plan for user_id={user.user_id}: {str(e)}")




def get_all_subscriber(db: Session, current_user: UserModel, month: Optional[str] = None):
    try:
        logger.info(f"Fetching subscriber data. Month filter: {month}")

        all_months = ["jan", "feb", "mar", "apr", "may", "jun",
                      "jul", "aug", "sep", "oct", "nov", "dec"]

        if month:
            month = month.lower()[:3]
            if month not in all_months:
                logger.warning(f"Invalid month input received: {month}")
                raise HTTPException(status_code=400, detail="Invalid month format. Use Jan, Feb, etc.")

            logger.info(f"Querying subscribers for month: {month.capitalize()}")
            results = (
                db.query(
                    func.date_format(UserModel.subscription_start_date, "%b").label("month"),
                    func.date_format(UserModel.subscription_start_date, "%Y-%m").label("sort_month"),
                    func.count(UserModel.user_id).label("count")
                ).join(RoleModel)
                .filter(
                    func.lower(RoleModel.role_name) == 'subscriber',
                    UserModel.subscription_start_date != None,
                    func.date_format(UserModel.subscription_start_date, "%b") == month.capitalize(),
                    UserModel.is_active == True,
                    UserModel.is_deleted == False
                )
                .group_by("month", "sort_month")
                .order_by("sort_month")
                .all()
            )

            monthly_data = [{"month": row.month, "count": row.count} for row in results]
            logger.info(f"Fetched {monthly_data} monthly subscriber entries for {month.capitalize()}")

            return {
                "message": f"Subscriber data for month: {month.capitalize()} retrieved successfully",
                "total": sum(row.count for row in results),
                "monthly_data": monthly_data,
            }

        else:
            logger.info("Querying all active subscribers")
            # Default: return all subscriber users
            query = db.query(UserModel).join(RoleModel).filter(
                func.lower(RoleModel.role_name) == 'subscriber',
                UserModel.is_active == True,
                UserModel.is_deleted == False
            )

            getUser = query.order_by(UserModel.created_at.desc()).all()
            logger.info(f"Fetched {getUser} total subscribers")

            return {
                "message": "All subscribers retrieved successfully",
                "total": len(getUser),
                "subscriber": getUser,
            }

    except Exception as e:
        logger.error(f"Error retrieving subscribers: {str(e)}")
        db.rollback()
        raise HTTPException(status_code=400, detail=f"Error: {str(e)}")
    

def get_all_free_subscriber(db: Session, current_user: UserModel):

    try:
        logger.info(f"Fetching all free subscribers initiated by user_id={current_user.user_id}")
        query = db.query(UserModel).join(RoleModel).filter(func.lower(RoleModel.role_name) == 'subscriber', UserModel.subscription_plan_id == 1,  UserModel.is_active == True, UserModel.is_deleted == False)
    
        getUser= query.all()

        logger.info(f"Total {getUser} free subscribers retrieved successfully by user_id={current_user.user_id}")


        return {
        "message": "Subscriber retrieved successfully",
        "subscriber":getUser,
        "total": len(getUser)
    }

    except Exception as e:
        logger.error(f"Error fetching free subscribers for user_id={current_user.user_id}: {str(e)}")
        db.rollback()
        raise HTTPException(status_code=400, detail=f"Error {str(e)}")
    

def get_all_pending_renewals(db: Session, current_user: UserModel, month: Optional[str] = None):
    try:
        logger.info(f"Fetching pending renewals initiated by user_id={current_user.user_id} with month={month}")
        all_months = ["jan", "feb", "mar", "apr", "may", "jun",
                      "jul", "aug", "sep", "oct", "nov", "dec"]
        now = datetime.now()

        if month:
            month = month.lower()[:3]
            if month not in all_months:
                logger.warning(f"Invalid month received: {month}")
                raise HTTPException(status_code=400, detail="Invalid month format. Use Jan, Feb, etc.")

            # Capitalize month for DB comparison (e.g., "Jan", "Feb", etc.)
            month_cap = month.capitalize()

            logger.info(f"Filtering users by month: {month_cap}")

            # Inactive subscribers with matching subscription_end_date month
            inactive_subscribers = db.query(UserModel).join(RoleModel).filter(
                func.lower(RoleModel.role_name) == 'subscriber',
                UserModel.is_active == False,
                UserModel.is_deleted == False,
                UserModel.subscription_end_date != None,
                func.date_format(UserModel.subscription_end_date, "%b") == month_cap
            )

            logger.info(f"inactive subscribers: {inactive_subscribers}")
            # Expired subscribers with matching subscription_end_date month
            expired_subscribers = db.query(UserModel).join(RoleModel).filter(
                func.lower(RoleModel.role_name) == 'subscriber',
                UserModel.subscription_end_date <= now,
                UserModel.is_deleted == False,
                UserModel.subscription_end_date != None,
                func.date_format(UserModel.subscription_end_date, "%b") == month_cap
            )

            logger.info(f"expired subscribers: {expired_subscribers}")

        else:
            logger.info("No month filter applied. Fetching all pending renewals.")
            # Without month filter
            inactive_subscribers = db.query(UserModel).join(RoleModel).filter(
                func.lower(RoleModel.role_name) == 'subscriber',
                UserModel.is_active == False,
                UserModel.is_deleted == False
            )

            logger.info(f"inactive subscribers: {inactive_subscribers}")

            expired_subscribers = db.query(UserModel).join(RoleModel).filter(
                func.lower(RoleModel.role_name) == 'subscriber',
                UserModel.subscription_end_date <= now,
                UserModel.is_deleted == False
            )

            logger.info(f"expired subscribers: {expired_subscribers}")

        # Fetch results
        inactive_list = inactive_subscribers.all()
        expired_list = expired_subscribers.all()

        # Merge and deduplicate using user_id
        combined_users = {user.user_id: user for user in inactive_list + expired_list}.values()
        logger.info(f"Total {len(combined_users)} pending renewals found for user_id={current_user.user_id}")

        return {
            "message": f"Pending renewals{' for ' + month.capitalize() if month else ''} retrieved successfully",
            "total": len(combined_users),
            "subscriber": list(combined_users),
        }

    except Exception as e:
        logger.error(f"Error fetching pending renewals for user_id={current_user.user_id}: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))
    

def get_all_recent_subscriber(db: Session, current_user: UserModel):

    try:
        logger.info(f"User {current_user.user_id} is fetching recent active subscribers")

        cutoff_date = datetime.utcnow() - timedelta(days=30) #from today to last 30 days data

        query = db.query(UserModel).join(RoleModel).filter(
            func.lower(RoleModel.role_name) == 'subscriber', 
            UserModel.subscription_start_date!= None, 
            UserModel.subscription_start_date >= cutoff_date,  
            UserModel.is_active == True, 
            UserModel.is_deleted == False)
    
        getUser= query.order_by(UserModel.subscription_start_date.desc()).all()

        logger.info(f"Fetched {getUser} subscribers from database")

        for user in getUser:
            user.subscription_plan_name = db.query(SubscriptionPlanModel.subscription_plan_name).filter(SubscriptionPlanModel.subscription_plan_id == user.subscription_plan_id).scalar()
            user.subscription_plan_price = db.query(SubscriptionPlanModel.price).filter(SubscriptionPlanModel.subscription_plan_id == user.subscription_plan_id).scalar()


        logger.debug(f"User {user.user_id} assigned plan: {user.subscription_plan_name} at price: {user.subscription_plan_price}")
        return {
        "message": "Subscriber retrieved successfully",
        "subscriber":getUser,
        "total": len(getUser)
    }

    except Exception as e:
        logger.error(f"Error fetching recent subscribers for user {current_user.user_id}: {str(e)}")
        db.rollback()
        raise HTTPException(status_code=400, detail=f"Error {str(e)}")



def get_monthly_subscription_stats(db: Session, current_user: UserModel):
    try:
        logger.info(f"Monthly subscription stats requested by user_id={current_user.user_id}")
        results = (
            db.query(
                func.date_format(UserModel.subscription_start_date, "%b").label("month"),  # Jan, Feb, etc.
                func.date_format(UserModel.subscription_start_date, "%Y-%m").label("sort_month"),
                func.count(UserModel.user_id).label("count")
            ).join(RoleModel)
            .filter(
                func.lower(RoleModel.role_name) == 'subscriber', 
                UserModel.subscription_start_date != None,
                UserModel.is_active == True,
                UserModel.is_deleted == False
            )
            .group_by("month", "sort_month")
            .order_by("sort_month")
            .all()
        )

        logger.debug(f"Raw monthly results for user_id={current_user.user_id}: {results}")
        monthly_data = [{"month": row.month, "count": row.count} for row in results]
        
        logger.info(f"{len(monthly_data)} months of data retrieved for user_id={current_user.user_id}")

        logger.info(f"Successfully retrieved Monthly data{monthly_data}")
        return {
            "message": "Monthly subscription stats retrieved successfully",
            "monthlySubscribers": monthly_data,
            "totalMonths": len(monthly_data),
        }

    except Exception as e:
        logger.error(f"Failed to fetch monthly subscription stats for user_id={current_user.user_id}: {str(e)}")
        db.rollback()
        raise HTTPException(status_code=400, detail=f"Error: {str(e)}")

def get_monthly_images(db: Session, current_user: UserModel, user_id: int = None,):
    try:
        logger.info(f"Monthly image usage requested by user_id={user_id} (requested by current_user_id={current_user.user_id})")
        results = (
            db.query(
                func.date_format(UserUsaseListModel.created_at, "%b").label("month"),  # Jan, Feb, etc.
                func.date_format(UserUsaseListModel.created_at, "%Y-%m").label("sort_month"),
                func.count(UserUsaseListModel.user_id).label("count")
            )
            .filter(
                UserUsaseListModel.user_id == user_id ,
                UserUsaseListModel.created_at != None,
                UserUsaseListModel.is_deleted == False,
            )
            .group_by("month", "sort_month")
            .order_by("sort_month")
            .all()
        )

        logger.debug(f"Raw image usage results for user_id={user_id}: {results}")
        # Convert to list of dictionaries
        monthly_data = [{"month": row.month, "count": row.count} for row in results]

        logger.info(f"{len(monthly_data)} months of image usage data retrieved for user_id={user_id}")
        logger.info(f"Monthly subscription stats retrieved successfully. {monthly_data}")

        return {
            "message": "Monthly subscription stats retrieved successfully",
            "totalMonths": len(monthly_data),
            "monthlyConvertImages": monthly_data,
        }

    except Exception as e:
        logger.error(f"Failed to fetch monthly image usage stats for user_id={user_id}: {str(e)}")
        db.rollback()
        raise HTTPException(status_code=400, detail=f"Error: {str(e)}")


def get_all_converted_images(db: Session, current_user: UserModel, user_id: int = None, month: Optional[str] = None):
    try:
        logger.info(f"[get_all_converted_images] Started | user_id={user_id} | month={month}")
        all_months = ["jan", "feb", "mar", "apr", "may", "jun",
                      "jul", "aug", "sep", "oct", "nov", "dec"]

        # Monthly filter logic
        if month:
            month = month.lower()[:3]
            if month not in all_months:
                logger.warning(f"[get_all_converted_images] Invalid month provided: {month}")
                raise HTTPException(status_code=400, detail="Invalid month format. Use Jan, Feb, etc.")

            # Query monthly aggregate of converted images
            results = (
                db.query(
                    func.date_format(UserUsaseListModel.created_at, "%b").label("month"),
                    func.date_format(UserUsaseListModel.created_at, "%Y-%m").label("sort_month"),
                    func.count(UserUsaseListModel.user_id).label("count")
                )
                .filter(
                    UserUsaseListModel.is_deleted == False,
                    func.date_format(UserUsaseListModel.created_at, "%b") == month.capitalize()
                )
            )

            if user_id:
                results = results.filter(UserUsaseListModel.user_id == user_id)

            results = results.group_by("month", "sort_month").order_by("sort_month").all()

            monthly_data = [{"month": row.month, "count": row.count} for row in results]
            logger.info(f"[get_all_converted_images] Monthly data retrieved | data={monthly_data}")

            return {
                "message": f"Converted image data for month: {month.capitalize()} retrieved successfully",
                "total": sum(row.count for row in results),
                "monthly_data": monthly_data,
            }

        else:
            # Return all converted image records
            query = db.query(UserUsaseListModel).filter(UserUsaseListModel.is_deleted == False)
            if user_id:
                query = query.filter(UserUsaseListModel.user_id == user_id)

            convert_image = query.all()

            logger.info(f"[get_all_converted_images] Retrieved all converted images | count={len(convert_image)}")

            return {
                "message": "Converted images retrieved successfully",
                "total": len(convert_image),
                "convertedImages": convert_image,
            }

    except Exception as e:
        logger.error(f"[get_all_converted_images] Exception occurred: {str(e)}")
        db.rollback()
        raise HTTPException(status_code=400, detail=f"Error: {str(e)}")





    


