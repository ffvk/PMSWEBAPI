from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.utils.auth import get_current_user
from typing import Optional
from app.modules.user.user_model import UserModel
from app.modules.subscription_plan.subscriptionPlan_schema import CreateSubscriptionPlanSchema, UpdateSubscriptionPlanSchema,DeleteSubscriptionPlanSchema
from app.modules.subscription_plan.subscriptionPlan_service import get_all_subscriptionPlans, create_subscription_plan, update_subscription_plan, delete_existing_subscription_plan, get_subscriptionPlan_by_id
from app.utils.logger_config import logger

router = APIRouter()

@router.get("/", status_code=status.HTTP_200_OK)
def get_all_subscriptionPlans_endpoint(
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
    subscription_plan_name: Optional[str] = None,
    subscription_plan_id: Optional[int] = None,
    is_active: Optional[bool] = None,
    ):
    logger.info("Fetching all subscription plans.")
    subscriptionPlans_data = get_all_subscriptionPlans(db=db, current_user=current_user, subscription_plan_name=subscription_plan_name, subscription_plan_id=subscription_plan_id, is_active=is_active)
    logger.info("Subscription plans fetched successfully.")
    
    return subscriptionPlans_data



@router.get("/{subscription_plan_id}",status_code=status.HTTP_200_OK)
def get_subscriptionPlans_by_id_endpoint (subscription_plan_id:int, db:Session = Depends(get_db),current_user: UserModel = Depends(get_current_user)):

    logger.info(f"Fetching subscription plan with ID: {subscription_plan_id}")
    get_subscriptionPlans_data = get_subscriptionPlan_by_id(db=db, subscription_plan_id=subscription_plan_id, current_user=current_user)
    logger.info(f"Subscription plan with ID {subscription_plan_id} retrieved successfully.")
    return get_subscriptionPlans_data


@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_new_subscriptionPlan_endpoint(
    newSubscriptionPlan:CreateSubscriptionPlanSchema,
    db: Session=Depends(get_db),
    current_user: UserModel= Depends(get_current_user)
    
    ):
    logger.info("Creating new subscription plan.")
    new_subscription_plan = create_subscription_plan(db=db, subscriptionPlan_service_data=newSubscriptionPlan, current_user=current_user)
    logger.info("Subscription plan created successfully.")
    return new_subscription_plan


@router.put("/{subscription_plan_id}", status_code=status.HTTP_200_OK)
async def update_existing_subscriptionPlan_endpoint(
    subscription_plan_id: int,
    subscriptionPlanUpdate: UpdateSubscriptionPlanSchema,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
):
    logger.info(f"Updating subscription plan with ID: {subscription_plan_id}")
    updated_subscriptionPlan = update_subscription_plan(
        db=db, subscription_plan_id=subscription_plan_id, subscription_plan_service_data=subscriptionPlanUpdate, current_user=current_user
    )
    logger.info(f"Subscription plan with ID {subscription_plan_id} updated successfully.")
    return updated_subscriptionPlan

@router.delete("/{subscription_plan_id}",  response_model= DeleteSubscriptionPlanSchema)
def delete_subscription_plan_endpoint(
    subscription_plan_id: int,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
    ):
    """
    Soft delete a subscription plan by ID.
    """
    logger.info(f"Deleting subscription plan with ID: {subscription_plan_id}")
    delete_existing_subscription_plan(db=db, subscription_plan_id=subscription_plan_id, current_user=current_user)
    
    logger.info(f"Subscription plan with ID {subscription_plan_id} deleted successfully.")
    
    return {"message" : "Subscription plan deleted successfully",}

