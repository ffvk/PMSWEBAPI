from sqlalchemy.orm import Session
import json
from typing import Optional
from fastapi import HTTPException,status
from app.modules.user.user_model import UserModel
from app.modules.subscription_plan.subscriptionPlan_model import SubscriptionPlanModel, BillingTypeEnum
from app.modules.subscription_plan.subscriptionPlan_schema import CreateSubscriptionPlanSchema, UpdateSubscriptionPlanSchema
from app.utils.logger_config import logger


def get_all_subscriptionPlans(
        db: Session , 
        current_user:UserModel,
        page: int = 1,
        page_size: int =100,
        subscription_plan_name: Optional[str] = None,
        subscription_plan_id: Optional[int] = None,
        is_active : Optional[bool] = None,
        ):

    logger.info(f"Fetching subscription plans for user {current_user.user_id} with filters - name: {subscription_plan_name}, id: {subscription_plan_id}, page: {page}, size: {page_size}")
    skip = (page - 1) * page_size
    limit = page_size

    try:
        query = db.query(SubscriptionPlanModel)

        if subscription_plan_name:
            query = query.filter(SubscriptionPlanModel.subscription_plan_name == subscription_plan_name)

        if subscription_plan_id:
            query = query.filter(SubscriptionPlanModel.subscription_plan_id == subscription_plan_id)

        if is_active is not None:
            query = query.filter(SubscriptionPlanModel.is_active == is_active)


        query = query.filter(SubscriptionPlanModel.is_deleted == False)
        total = query.count()
        subscription_plan_data = query.offset(skip).limit(limit).all()

        if not subscription_plan_data:
            logger.warning("No subscription plans found.")
            raise HTTPException(
                status_code = status.HTTP_404_NOT_FOUND ,
                detail = "No Subscription Plan found"
            )
        
        user_dict = {user.user_id: f"{user.first_name} {user.last_name}" for user in db.query(UserModel).all()}
        # user_dict = {user.user_id: user.user_name for user in db.query(UserModel).all()}

       
        for plan in subscription_plan_data:
            plan.created_by_name = user_dict.get(plan.created_by, "Unknown")
            plan.updated_by_name = user_dict.get(plan.updated_by, "Unknown")

        logger.info(f"Retrieved {len(subscription_plan_data)} subscription plans.")
        return {
        "message": "Subscription Plans retrieved successfully",
        "total": total,
        "page": page,
        "page_size": page_size,
        "subscription_plans": subscription_plan_data
        }
    
    except Exception as e:
        logger.error(f"Error fetching subscription plans: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
    

def get_subscriptionPlan_by_id(db: Session, subscription_plan_id: int, current_user: UserModel):
    logger.info(f"Fetching subscription plan ID: {subscription_plan_id} by user {current_user.user_id}")  
    getSubscriptionPlan = db.query(SubscriptionPlanModel).filter(SubscriptionPlanModel.subscription_plan_id == subscription_plan_id,).first()

    if not getSubscriptionPlan:
        logger.warning(f"Subscription plan with ID {subscription_plan_id} not found.")
        
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Subscription Plan not found"
        )
    
    # user_dict = {user.user_id: user.user_name for user in db.query(UserModel).all()}
    user_dict = {user.user_id: f"{user.first_name} {user.last_name}" for user in db.query(UserModel).all()}

    getSubscriptionPlan.created_by_name = user_dict.get(getSubscriptionPlan.created_by, 'Unknown')
    getSubscriptionPlan.updated_by_name = user_dict.get(getSubscriptionPlan.updated_by, 'Unknown')

    logger.info(f"Subscription plan ID {subscription_plan_id} retrieved successfully.")
    return {
        "message": "Subscription Plan retrieved successfully",
        "subscription_plan": getSubscriptionPlan
    }
    


def create_subscription_plan(db: Session, subscriptionPlan_service_data: CreateSubscriptionPlanSchema, current_user: UserModel):
    logger.info(f"Creating a new subscription plan by user {current_user.user_id}")
    
    try:

        subscription_dict = subscriptionPlan_service_data.dict(exclude_unset=True)
        subscription_dict["created_by"] = current_user.user_id
        new_subscriptionPlan = SubscriptionPlanModel(**subscription_dict)
    
        # Add the new order_item to the database session and commit the changes
        db.add(new_subscriptionPlan)
        db.commit()
        db.refresh(new_subscriptionPlan)
        
        # Return the newly created order_item
        logger.info(f"Subscription plan created successfully with ID {new_subscriptionPlan.subscription_plan_id}")
        
        return {
            "message": "Subscription Plan created successfully",
            "subscriptionPlan": new_subscriptionPlan
        }
    
    except Exception as e:
        db.rollback()
        logger.error(f"Error creating subscription plan: {str(e)}", exc_info=True)
        
        raise HTTPException(status_code=400, detail=f"Error creating subscription plan: {str(e)}")


def update_subscription_plan(
    db: Session, subscription_plan_id: int, subscription_plan_service_data: UpdateSubscriptionPlanSchema, current_user: UserModel
):
    logger.info(f"Updating subscription plan ID {subscription_plan_id} by user {current_user.user_id}")
    
    try:
        # Fetch existing order item
        get_update_subscriptionPlan = db.query(SubscriptionPlanModel).filter(
            SubscriptionPlanModel.subscription_plan_id == subscription_plan_id, SubscriptionPlanModel.is_deleted == False
        ).first()

        if not get_update_subscriptionPlan:
            logger.warning(f"Subscription plan with ID {subscription_plan_id} not found.")
            
            raise HTTPException(status_code=404, detail="Subscription Plan not found")


        # Convert schema to dictionary and update only provided fields
        update_data = subscription_plan_service_data.dict(exclude_unset=True)
        update_data["updated_by"] = current_user.user_id

        for key, value in update_data.items():
            if key == 'billing_cycle' and value:
                value = BillingTypeEnum(value)
            setattr(get_update_subscriptionPlan, key, value)

        # Commit changes to the database
        db.commit()
        db.refresh(get_update_subscriptionPlan)

        logger.info(f"Subscription plan ID {subscription_plan_id} updated successfully.")

        return {
        "message": "Subscription Plan updated successfully",
        "update_subscriptionPlan": get_update_subscriptionPlan
        }

    except Exception as e:
        logger.error(f"Error updating subscription plan: {str(e)}", exc_info=True)
        
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail=f"Error updating subscription plan: {str(e)}")



def delete_existing_subscription_plan(db: Session, subscription_plan_id: int, current_user: UserModel):
    logger.info(f"Attempting to delete subscription plan ID {subscription_plan_id} by user {current_user.user_id}")
    deleted_subscriptionPlan = db.query(SubscriptionPlanModel).filter(SubscriptionPlanModel.subscription_plan_id == subscription_plan_id, SubscriptionPlanModel.is_deleted == False).first()
    
    if not deleted_subscriptionPlan:
        logger.warning(f"Subscription plan with ID {subscription_plan_id} not found or already deleted.")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail="Subscription Plan not found or already deleted"
            )
        
    deleted_subscriptionPlan.is_deleted = True 
    deleted_subscriptionPlan.is_active = False

    db.commit()  
    db.refresh(deleted_subscriptionPlan) 
    
    logger.info(f"Subscription plan ID {subscription_plan_id} marked as deleted.")
    return deleted_subscriptionPlan

