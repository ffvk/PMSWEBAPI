from sqlalchemy.orm import Session
import json
from typing import Optional
from fastapi import HTTPException,status
from app.modules.user.user_model import UserModel
from app.utils.logger_config import logger
from app.modules.feedBack.feedBack_model import FeedBackModel, FeedBackType, StatusTpye
from app.modules.feedBack.feedBack_schema import CreateFeedBackSchema, UpdateFeedBackSchema, UpdateStatusSchema



def get_all_feedbacks(
        db: Session,
        current_user: UserModel,
        page: int = 1,
        page_size: int = 10,
        name: Optional[str] = None,
        email: Optional[str] = None,
        feed_back_type: Optional[FeedBackType] = None,
        feed_back_status: Optional[StatusTpye] = None,
) :
    
    logger.info(f"Fetching feedbacks for user {current_user.user_id}")
    skip = (page - 1) * page_size
    limit = page_size

    try:
        query = db.query(FeedBackModel)

        if current_user.role_id != 1:
            query = query.filter(FeedBackModel.created_by == current_user.user_id)

        if name:
            query = query.filter(FeedBackModel.name == name)

        if email:
            query = query.filter(FeedBackModel.email == email)

        if feed_back_type:
            query = query.filter(FeedBackModel.feed_back_type == feed_back_type)

        if feed_back_status:
            query = query.filter(FeedBackModel.feed_back_status == feed_back_status)

        query = query.filter(FeedBackModel.is_deleted == False, FeedBackModel.is_active == True).order_by(FeedBackModel.created_at.desc())
        # total = len(feedBack_data)
        total = query.count()
        feedBack_data = query.offset(skip).limit(limit).all()

        if not feedBack_data:
            logger.warning("No feedback found.")
            raise HTTPException(
                status_code = status.HTTP_404_NOT_FOUND ,
                detail = "No Feedback found"
            )
        
        user_dict = {user.user_id: f"{user.first_name} {user.last_name}" for user in db.query(UserModel).all()}

        for feedBack in feedBack_data:
            feedBack.created_by_name = user_dict.get(feedBack.created_by, "Unknown")
            feedBack.updated_by_name = user_dict.get(feedBack.updated_by, "Unknown")
            feedBack.resolved_by_name = user_dict.get(feedBack.resolved_by, "Unknown")

        logger.info(f"Retrieved {len(feedBack_data)} feedback.")

        return {
        "message": "Feedbacks retrieved successfully",
        "total":total,
        "page": page,
        "page_size": page_size,
        "feed_backs": feedBack_data
        }

    except Exception as e:
        logger.error(f"Error fetching feedbacks: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))



def get_feedback_by_id(db: Session, feed_back_id: int, current_user: UserModel):
    logger.info(f"Fetching feedback ID: {feed_back_id} by user {current_user.user_id}")  
    getFeedback = db.query(FeedBackModel).filter(FeedBackModel.feed_back_id == feed_back_id, FeedBackModel.is_deleted == False, FeedBackModel.is_active == True).first()

    if not getFeedback:
        logger.warning(f"Feedback with ID {feed_back_id} not found.")
        
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Feedback not found"
        )
    
    # user_dict = {user.user_id: user.user_name for user in db.query(UserModel).all()}
    user_dict = {user.user_id: f"{user.first_name} {user.last_name}" for user in db.query(UserModel).all()}

    getFeedback.created_by_name = user_dict.get(getFeedback.created_by, 'Unknown')
    getFeedback.updated_by_name = user_dict.get(getFeedback.updated_by, 'Unknown')

    logger.info(f"Feedback ID {feed_back_id} retrieved successfully.")
    return {
        "message": "Feedback retrieved successfully",
        "feed_back": getFeedback
    }



def create_feedBack(db: Session, feedBack_service_data: CreateFeedBackSchema, current_user: UserModel):
    logger.info(f"Creating a new feedback by user {current_user.user_id}")
    
    try:

        feedback_dict = feedBack_service_data.dict(exclude_unset=True)
        feedback_dict["created_by"] = current_user.user_id
        feedback_dict["is_active"] = True

        new_feedback = FeedBackModel(**feedback_dict)
    
        db.add(new_feedback)
        db.commit()
        db.refresh(new_feedback)
        
        logger.info(f"Feedback created successfully with ID {new_feedback.feed_back_id}")
        
        return {
            "message": "Feedback created successfully",
            "feed_back": new_feedback
        }
    
    except Exception as e:
        db.rollback()
        logger.error(f"Error creating feedback: {str(e)}", exc_info=True)  
        raise HTTPException(status_code=400, detail=f"Error creating feedback: {str(e)}")


def update_feedback(
    db: Session, feed_back_id: int, feedback_service_data: UpdateFeedBackSchema, current_user: UserModel
):
    logger.info(f"Updating feedback ID {feed_back_id} by user {current_user.user_id}")
    
    try:
        # Fetch existing order item
        get_update_feedback = db.query(FeedBackModel).filter(
            FeedBackModel.feed_back_id == feed_back_id, FeedBackModel.is_deleted == False, FeedBackModel.is_active == True
        ).first()

        if not get_update_feedback:
            logger.warning(f"Feedback with ID {feed_back_id} not found.")
            
            raise HTTPException(status_code=404, detail="Feedback not found")


        # Convert schema to dictionary and update only provided fields
        update_data = feedback_service_data.dict(exclude_unset=True)
        update_data["updated_by"] = current_user.user_id


        for key, value in update_data.items():
            if key == 'feed_back_type' and value:
                value = FeedBackType(value)

            elif key == 'feed_back_status' and value:
                value = StatusTpye(value)
            setattr(get_update_feedback, key, value)

        # Commit changes to the database
        db.commit()
        db.refresh(get_update_feedback)

        logger.info(f"Feedback ID {feed_back_id} updated successfully.")

        return {
        "message": "Feedback updated successfully",
        "update_feed_back": get_update_feedback
        }

    except Exception as e:
        logger.error(f"Error updating feedback: {str(e)}", exc_info=True)
        
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail=f"Error updating feedback: {str(e)}")


def update_status(
    db: Session, feed_back_id: int, feedback_status_data: UpdateStatusSchema, current_user: UserModel
):
    logger.info(f"Updating status ID {feed_back_id} by user {current_user.user_id}")
    try:
        # Fetch existing order item
        get_update_feedback_status = db.query(FeedBackModel).filter(
            FeedBackModel.feed_back_id == feed_back_id, FeedBackModel.is_deleted == False, FeedBackModel.is_active == True
        ).first()

        if not get_update_feedback_status:
            logger.warning(f"Feedback with ID {feed_back_id} not found.")
            
            raise HTTPException(status_code=404, detail="Feedback not found")


        # Convert schema to dictionary and update only provided fields
        update_data = feedback_status_data.dict(exclude_unset=True)
        # update_data["updated_by"] = current_user.user_id
        update_data["resolved_by"] = current_user.user_id


        for key, value in update_data.items():
            if key == 'feed_back_status' and value:
                value = StatusTpye(value)
            setattr(get_update_feedback_status, key, value)

        # Commit changes to the database
        db.commit()
        db.refresh(get_update_feedback_status)

        logger.info(f"Feedback ID {feed_back_id} updated successfully.")

        return {
        "message": "Feedback status updated successfully",
        "update_feed_back_status": get_update_feedback_status
        }

    except Exception as e:
        logger.error(f"Error updating feedback status: {str(e)}", exc_info=True)
        
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail=f"Error updating feedback status: {str(e)}")


def delete_existing_feedBack(db: Session, feed_back_id: int, current_user: UserModel):
    logger.info(f"Attempting to delete feedback ID {feed_back_id} by user {current_user.user_id}")
    deleted_feedback = db.query(FeedBackModel).filter(FeedBackModel.feed_back_id == feed_back_id, FeedBackModel.is_deleted == False, FeedBackModel.is_active == True).first()
    
    if not deleted_feedback:
        logger.warning(f"Feedback with ID {feed_back_id} not found or already deleted.")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail="Feedback not found or already deleted"
            )
        
    deleted_feedback.is_deleted = True 
    deleted_feedback.is_active = False

    db.commit()  
    db.refresh(deleted_feedback) 
    
    logger.info(f"Feedback ID {feed_back_id} marked as deleted.")
    return deleted_feedback


