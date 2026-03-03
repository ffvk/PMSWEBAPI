from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.utils.auth import get_current_user
from typing import Optional
from app.modules.user.user_model import UserModel
from app.utils.logger_config import logger
from app.modules.feedBack.feedBack_model import FeedBackType , StatusTpye
from app.modules.feedBack.feedBack_schema import CreateFeedBackSchema, UpdateFeedBackSchema, DeleteFeedBackSchema, UpdateStatusSchema
from app.modules.feedBack.feedBack_service import get_all_feedbacks,create_feedBack, update_feedback, delete_existing_feedBack, get_feedback_by_id, update_status


router = APIRouter()


@router.get("/", status_code=status.HTTP_200_OK)
def get_all_feedBacks_endpoint(
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
    name: Optional[str] = None,
    email: Optional[str] = None,
    feed_back_type: Optional[FeedBackType] = None,
    feed_back_status: Optional[StatusTpye] = None,

    ):
    logger.info("Fetching all feedbacks.")
    feedbacks_data = get_all_feedbacks(db=db, current_user=current_user, name=name, email=email, feed_back_type=feed_back_type, feed_back_status=feed_back_status)
    logger.info("Feedbacks fetched successfully.")
    
    return feedbacks_data




@router.get("/{feed_back_id}",status_code=status.HTTP_200_OK)
def get_feedback_by_id_endpoint (feed_back_id:int, db:Session = Depends(get_db),current_user: UserModel = Depends(get_current_user)):

    logger.info(f"Fetching feedback with ID: {feed_back_id}")
    get_feedBack_data = get_feedback_by_id(db=db, feed_back_id=feed_back_id, current_user=current_user)
    logger.info(f"Feedback with ID {feed_back_id} retrieved successfully.")
    return get_feedBack_data




@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_new_feedback_endpoint(
    newFeedback:CreateFeedBackSchema,
    db: Session=Depends(get_db),
    current_user: UserModel= Depends(get_current_user)
    
    ):
    logger.info("Creating new feedback.")
    new_feed_back = create_feedBack(db=db, feedBack_service_data=newFeedback, current_user=current_user)
    logger.info("Feedback created successfully.")
    return new_feed_back


@router.put("/{feed_back_id}", status_code=status.HTTP_200_OK)
async def update_existing_feedback_endpoint(
    feed_back_id: int,
    feedback: UpdateFeedBackSchema,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
):
    logger.info(f"Updating feedback with ID: {feed_back_id}")
    updated_feedback = update_feedback(
        db=db, feed_back_id=feed_back_id, feedback_service_data=feedback, current_user=current_user
    )
    logger.info(f"feedback with ID {feed_back_id} updated successfully.")
    return updated_feedback


@router.put("/status/{feed_back_id}", status_code=status.HTTP_200_OK)
async def update_existing_status_endpoint(
    feed_back_id: int,
    feedbackStatus: UpdateStatusSchema,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
):
    logger.info(f"Updating feedback status with ID: {feed_back_id}")
    updated_feedbackStatus = update_status(
        db=db, feed_back_id=feed_back_id, feedback_status_data=feedbackStatus, current_user=current_user
    )
    logger.info(f"feedback status with ID {feed_back_id} updated successfully.")
    return updated_feedbackStatus



@router.delete("/{feed_back_id}",  response_model= DeleteFeedBackSchema)
def delete_feedBack_endpoint(
    feed_back_id: int,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
    ):

    logger.info(f"Deleting feedback with ID: {feed_back_id}")
    delete_existing_feedBack(db=db, feed_back_id=feed_back_id, current_user=current_user)
    
    logger.info(f"Feedback with ID {feed_back_id} deleted successfully.")
    
    return {"message" : "Feedback deleted successfully",}



