from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.utils.auth import get_current_user
from typing import Optional
from app.modules.user.user_model import UserModel
from app.modules.user.user_schema import CreateUserSchema, UpdateUserSchema, DeleteUserSchema, UpdateUserRoleSchema, UpdateUserEmailSchema, AssignFreeTrailSchema, SubscribePlanSchema
from app.modules.user.user_service import get_all_user_name, get_all_users, get_user_by_id, create_user, update_user, delete_existing_user, update_user_role, update_user_email, assign_free_trails, subscribe_plan, get_all_subscriber, get_all_free_subscriber, get_all_pending_renewals, get_all_recent_subscriber, get_monthly_subscription_stats, get_monthly_images, get_all_converted_images
from app.modules.user.auth_service import send_confirm_subscription_email, send_limit_finish_email
from app.modules.user.user_service import activate_next_queued_plan_if_due
from app.utils.logger_config import logger
import time


router = APIRouter()


@router.get("/all/username/", status_code=status.HTTP_200_OK)
def get_all_username_endpoint(
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
    user_name: Optional[str] = None,
    user_id: Optional[str] = None,
    ):

    data = get_all_user_name(db=db, current_user=current_user, user_name=user_name, user_id=user_id)
    return data


@router.get("/", status_code=status.HTTP_200_OK)
def get_all_users_endpoint(
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    user_name: Optional[str] = None,
    user_id: Optional[str] = None,
    email: Optional[str] = None,
    phone_number: Optional[str] = None,    
    role_name: Optional[str] = None,
    role_id: Optional[int] = None,
    subscription_plan_id: Optional[int] = None,
    is_active: Optional[bool] = None,
    month: Optional[str] = Query(None, description="Filter by month, e.g., Jan, Feb"),
    ):

    start_time = time.perf_counter()
    logger.info(f"User list retrieval initiated by user_id: {current_user.user_id}, email: {current_user.email}")
    logger.debug(
        f"Filters received - user_name: {user_name}, user_id: {user_id}, email: {email}, "
        f"phone_number: {phone_number}, role_name: {role_name}, role_id: {role_id}, "
        f"subscription_plan_id: {subscription_plan_id}, month: {month}, page: {page}, page_size: {page_size}"
    )
    
    users_data = get_all_users(db=db, current_user=current_user, user_name=user_name ,user_id=user_id, email=email
                               , phone_number=phone_number, role_name=role_name, role_id=role_id, subscription_plan_id=subscription_plan_id,is_active=is_active, month=month , page=page, page_size=page_size)
    
    elapsed = time.perf_counter() - start_time
    logger.info(f"User list retrieved successfully - total records: {len(users_data.get('data', []))} - took {elapsed:.3f}s , {users_data}")

    return users_data




@router.get("/{user_id}",status_code=status.HTTP_200_OK)
def get_user_by_id_endpoint (user_id:int, db:Session = Depends(get_db),current_user: UserModel = Depends(get_current_user)):

    start_time = time.perf_counter()
    logger.info(f"User detail request received - requested_user_id: {user_id}, by_user_id: {current_user.user_id}, email: {current_user.email}")

    try:
        get_user_data = get_user_by_id(db=db, user_id=user_id, current_user=current_user)
        elapsed = time.perf_counter() - start_time
        logger.info(f"User detail fetched successfully - user_id: {user_id} - took {elapsed:.3f}s , {get_user_data}")

        return get_user_data
    
    except Exception as e:
        elapsed = time.perf_counter() - start_time
        logger.error(f"Failed to fetch user detail - user_id: {user_id}, error: {str(e)} - took {elapsed:.3f}s")
        raise HTTPException(status_code=500, detail="Failed to retrieve user details")


@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_new_user_endpoint(
    newUser:CreateUserSchema,
    db: Session=Depends(get_db),
    current_user: UserModel= Depends(get_current_user)
    
    ):

    start_time = time.perf_counter()
    logger.info(f"Create user request received by user_id: {current_user.user_id}, email: {current_user.email}")
    logger.debug(f"New user payload: {newUser.dict(exclude={'password'})}")  # Avoid logging passwords
   
    try:
        new_user = create_user(db=db,user_service_data=newUser,current_user=current_user)
        
        return new_user
    
    except Exception as e:
        logger.exception(str(e))
        raise HTTPException(status_code=500, detail="Failed to create user")


@router.put("/{user_id}", status_code=status.HTTP_200_OK)
async def update_existing_user_endpoint(
    user_id: int,
    userUpdate: UpdateUserSchema,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
):
    
    start_time = time.perf_counter()
    logger.info(f"Update user request received - target_user_id: {user_id}, by_user_id: {current_user.user_id}, email: {current_user.email}")
    logger.debug(f"Update payload: {userUpdate.dict(exclude_unset=True)}")  # Only log provided fields

    try:
        updated_user = update_user(
            db=db, user_id=user_id, user_service_data=userUpdate, current_user=current_user
        )
        elapsed = time.perf_counter() - start_time
        logger.info(f"User updated successfully - target_user_id: {user_id}, by_user_id: {current_user.user_id} - took {elapsed:.3f}s ,{updated_user}")
        return updated_user

    except Exception as e:
        elapsed = time.perf_counter() - start_time
        logger.error(f"User update failed - target_user_id: {user_id}, error: {str(e)} - took {elapsed:.3f}s")
        raise HTTPException(status_code=500, detail="Failed to update user")

@router.delete("/{user_id}",  response_model= DeleteUserSchema)
def delete_user_endpoint(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
    ):
    """
    Soft delete a user by ID.
    """
    start_time = time.perf_counter()
    logger.info(f"Delete user request received - target_user_id: {user_id}, by_user_id: {current_user.user_id}, email: {current_user.email}")
    
    try:
        delete_existing_user(db=db, user_id=user_id, current_user=current_user)
        elapsed = time.perf_counter() - start_time
        logger.info(f"User soft-deleted successfully - target_user_id: {user_id}, by_user_id: {current_user.user_id} - took {elapsed:.3f}s")
    
        return {"message" : "User deleted successfully",}
    except Exception as e:
        elapsed = time.perf_counter() - start_time
        logger.error(f"User deletion failed - target_user_id: {user_id}, error: {str(e)} - took {elapsed:.3f}s")
        raise HTTPException(status_code=500, detail="Failed to delete user")


@router.put("/update-user-role/{user_id}", status_code=status.HTTP_200_OK)
async def update_existing_user_role_endpoint(
    user_id: int,
    update_userRole: UpdateUserRoleSchema,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
):
    
    start_time = time.perf_counter()
    logger.info(
        f"Update user role request received - target_user_id: {user_id}, "
        f"new_role_id: {update_userRole.role_id}, by_user_id: {current_user.user_id}, email: {current_user.email}"
    )
    try:
        updated_userRole = update_user_role(
            db=db, user_id=user_id, update_user_role_data=update_userRole, current_user=current_user
        )
        elapsed = time.perf_counter() - start_time
        logger.info(
            f"User role updated successfully - target_user_id: {user_id}, "
            f"new_role_id: {update_userRole.role_id}, by_user_id: {current_user.user_id} - took {elapsed:.3f}s , {updated_userRole}"
        )
        return updated_userRole
    
    except Exception as e:
        elapsed = time.perf_counter() - start_time
        logger.error(
            f"User role update failed - target_user_id: {user_id}, error: {str(e)} - took {elapsed:.3f}s"
        )
        raise HTTPException(status_code=500, detail="Failed to update user role")


@router.put("/update-email/{user_id}", status_code=status.HTTP_200_OK)
async def update_user_email_endpoint(
    user_id: int,
    updateEmail: UpdateUserEmailSchema,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)

):
    start_time = time.perf_counter()
    logger.info(
        f"Email update request received - target_user_id: {user_id}, new_email: {updateEmail.email}, "
        f"by_user_id: {current_user.user_id}, email: {current_user.email}"
    )
    try:
        updated_email = update_user_email(db=db, user_id=user_id, update_user_email_data=updateEmail, current_user=current_user)

        elapsed = time.perf_counter() - start_time
        logger.info(
            f"User email updated successfully - target_user_id: {user_id}, new_email: {updateEmail.email}, "
            f"by_user_id: {current_user.user_id} - took {elapsed:.3f}s {updated_email}"
        )

        return updated_email
    
    except Exception as e:
        elapsed = time.perf_counter() - start_time
        logger.error(
            f"User email update failed - target_user_id: {user_id}, error: {str(e)} - took {elapsed:.3f}s"
        )
        raise HTTPException(status_code=500, detail="Failed to update user email")


@router.post("/assign_freeTrail/{user_id}", status_code=status.HTTP_201_CREATED)
async def assign_free_trail_endpoint(
    freeTrail:AssignFreeTrailSchema,
    db: Session=Depends(get_db),
    current_user: UserModel= Depends(get_current_user),
    user_id: int = None,
    
    ):
    start_time = time.perf_counter()
    logger.info(
        f"Free trial assignment request received - target_user_id: {user_id}, "
        f"by_user_id: {current_user.user_id}, email: {current_user.email}"
    )
    logger.debug(f"Free trial assignment payload: {freeTrail.dict()}")
    try:
        new_assign = assign_free_trails(db=db, assign_freeTrail_service=freeTrail, current_user=current_user, user_id=user_id)
        elapsed = time.perf_counter() - start_time
        logger.info(
            f"Free trial assigned successfully - target_user_id: {user_id}, "
            f"by_user_id: {current_user.user_id} - took {elapsed:.3f}s ,{new_assign}"
        )
        return new_assign
    except Exception as e:
        elapsed = time.perf_counter() - start_time
        logger.error(
            f"Free trial assignment failed - target_user_id: {user_id}, error: {str(e)} - took {elapsed:.3f}s"
        )
        raise HTTPException(status_code=500, detail="Failed to assign free trial")

@router.post("/subscribe_plan/{user_id}/{subscription_plan_id}", status_code=status.HTTP_201_CREATED)
async def assign_free_trail_endpoint(
    subscribePlan:SubscribePlanSchema,
    db: Session=Depends(get_db),
    current_user: UserModel= Depends(get_current_user),
    user_id: int = None,
    subscription_plan_id:int = None,
    
    ):
    start_time = time.perf_counter()
    logger.info(
        f"Subscription request received - target_user_id: {user_id}, plan_id: {subscription_plan_id}, "
        f"by_user_id: {current_user.user_id}, email: {current_user.email}"
    )
    logger.debug(f"Subscription payload: {subscribePlan.dict()}")
    try:
        new_assign = await  subscribe_plan(db=db, subscribePlan_service=subscribePlan, current_user=current_user, user_id=user_id, subscription_plan_id=subscription_plan_id)
        elapsed = time.perf_counter() - start_time
        logger.info(
            f"Subscription assigned successfully - target_user_id: {user_id}, plan_id: {subscription_plan_id}, "
            f"by_user_id: {current_user.user_id} - took {elapsed:.3f}s, {new_assign}"
        )
        return new_assign

    except Exception as e:
        elapsed = time.perf_counter() - start_time
        logger.error(
            f"Subscription assignment failed - target_user_id: {user_id}, plan_id: {subscription_plan_id}, "
            f"error: {str(e)} - took {elapsed:.3f}s"
        )
        raise HTTPException(status_code=500, detail="Failed to assign subscription plan")


@router.post("/send-confirm-subscription-email", response_model=DeleteUserSchema)
async  def send_confirm_subscription_email_endpoint(email: str, user_name: str, plan_name: str, amount_paid: float, start_date: str, expiry_date: str):
    start_time = time.perf_counter()
    logger.info(
        f"Sending subscription confirmation email - email: {email}, user_name: {user_name}, "
        f"plan_name: {plan_name}, amount_paid: {amount_paid}, start_date: {start_date}, expiry_date: {expiry_date}"
    )
    try:
        await send_confirm_subscription_email(email=email, user_name=user_name , plan_name=plan_name, amount_paid=amount_paid, start_date=start_date, expiry_date=expiry_date)
        elapsed = time.perf_counter() - start_time
        logger.info(f"Subscription confirmation email sent successfully to {email} - took {elapsed:.3f}s")
        return {"message": "Email successfully send"}
    
    except Exception as e:
        elapsed = time.perf_counter() - start_time
        logger.error(f"Failed to send subscription confirmation email to {email} - error: {str(e)} - took {elapsed:.3f}s")
        raise HTTPException(status_code=500, detail="Failed to send confirmation email")

@router.post("/send-limit-finish-email", response_model=DeleteUserSchema)
async  def send_limit_finish_email_endpoint(email: str, user_name: str, subscription_plan: str,):
    start_time = time.perf_counter()
    logger.info(
        f"Sending subscription limit finish email - email: {email}, user_name: {user_name}, subscription_plan: {subscription_plan}"
    )
    try:
        await send_limit_finish_email(email=email, user_name=user_name , subscription_plan=subscription_plan, )
        elapsed = time.perf_counter() - start_time
        logger.info(f"Subscription limit finish email sent successfully to {email} - took {elapsed:.3f}s")
        return {"message": "Email successfully send"}
    except Exception as e:
        elapsed = time.perf_counter() - start_time
        logger.error(f"Failed to send subscription limit finish email to {email} - error: {str(e)} - took {elapsed:.3f}s")
        raise HTTPException(status_code=500, detail="Failed to send confirmation email")

@router.get("/all/subscribers")
def get_all_subscriber_endpoint(
    month: Optional[str] = Query(None, description="Filter by month, e.g., Jan, Feb"),
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)  # Replace with your auth logic
):
    logger.info(f"get subscriber by month - month: {month},")
    result =  get_all_subscriber(db, current_user, month)
    logger.info(f"Get all Subscriber successfully to {result}")
    return result

@router.get("/all/free-subscribers",status_code=status.HTTP_200_OK)
def get_all_free_subscriber_endpoint ( db:Session = Depends(get_db),current_user: UserModel = Depends(get_current_user)):
    logger.info(f"get all free subscriber,")

    get_user_data = get_all_free_subscriber(db=db, current_user=current_user)

    logger.info(f"Get all free Subscriber successfully. {get_user_data}")
    return get_user_data


@router.get("/all/pending-renewals",status_code=status.HTTP_200_OK)
def get_all_pending_renewals_endpoint (
    month: Optional[str] = Query(None, description="Filter by month, e.g., Jan, Feb"),
    db:Session = Depends(get_db),current_user: UserModel = Depends(get_current_user)):

    logger.info(f"get all pendint renewals by, {month}")
    get_user_data = get_all_pending_renewals(db=db, current_user=current_user, month = month)

    logger.info(f"Get all pendin renewal successfully. {get_user_data}")
    return get_user_data


@router.get("/all/recent-subscribers",status_code=status.HTTP_200_OK)
def get_all_recent_subscriber_endpoint ( db:Session = Depends(get_db),current_user: UserModel = Depends(get_current_user)):

    logger.info(f"get all recent subscribers ")
    get_user_data = get_all_recent_subscriber(db=db, current_user=current_user)

    logger.info(f"Get all recent subscribers successfully. {get_user_data}")
    return get_user_data



@router.get("/all/recent/monthly-subscribers",status_code=status.HTTP_200_OK)
def get_monthly_subscription_endpoint ( db:Session = Depends(get_db),current_user: UserModel = Depends(get_current_user)):

    logger.info(f"get all recent monthly subscribers ")
    get_user_month = get_monthly_subscription_stats(db=db, current_user=current_user)

    logger.info(f"Get all recent monthly subscribers successfully. {get_user_month}")
    return get_user_month



@router.get("/all/recent/monthly-converted-images/{user_id}",status_code=status.HTTP_200_OK)
def get_monthly_images_endpoint ( db:Session = Depends(get_db),current_user: UserModel = Depends(get_current_user), user_id: int = None,):

    logger.info(f"get all recent monthly converted images by user id {user_id}")
    get_images_month = get_monthly_images(db=db, current_user=current_user , user_id=user_id)

    logger.info(f"Get all recent monthly converted images successfully. {get_images_month}")
    return get_images_month


@router.get("/all/converted-images/{user_id}",status_code=status.HTTP_200_OK)
def get_all_converted_images_endpoint ( 
    month: Optional[str] = Query(None, description="Filter by month, e.g., Jan, Feb"),
    db:Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user), 
    user_id: int = None,):

    logger.info(f"get all converted images by month {month}")
    get_image_data = get_all_converted_images(db=db, current_user=current_user, user_id=user_id, month=month)

    logger.info(f"Get all monthly converted images successfully. {get_image_data}")
    return get_image_data






@router.post("/activate-next-queued-plan")
def activate_next_plan_api(
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
):
    try:
        subscription_info  = activate_next_queued_plan_if_due(db, current_user)

        # if subscription_info is None:
        #     return {"message": "No queued plan activated."}
        
        return {
                "message": "Queued plan activated successfully.",
                "subscription_info": subscription_info
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Activation failed: {str(e)}")
    