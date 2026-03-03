from fastapi import APIRouter,Depends
from fastapi.responses import JSONResponse
from app.modules.user.user_schema import DeleteUserSchema
from app.modules.subscriptionEndDate.subscriptionEndDate_service import  send_enddate_finish_email, check_and_send_end_emails, reminder_email, send_subscription_reminder_emails
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.utils.logger_config import logger



router = APIRouter()

@router.post("/send-enddate-finish-email", response_model=DeleteUserSchema)
async  def send_enddate_finish_email_endpoint(email: str, user_name: str, subscription_plan: str,expiry_date: str):
    
    logger.info(
            f"Attempting to send end date finish email to {email} "
            f"(User: {user_name}, Plan: {subscription_plan}, Expiry: {expiry_date})"
        )
    await send_enddate_finish_email(email=email, user_name=user_name , subscription_plan=subscription_plan, expiry_date=expiry_date)
    logger.info(f"Successfully sent end date finish email to {email}")
    return {"message": "Email successfully send"}


@router.post("/send-subscription-expiry-email")
def send_endDate_emails(db: Session = Depends(get_db)):
    try:
        logger.info("Starting subscription expiry email batch process")
        count = check_and_send_end_emails(db=db)
        logger.info(
            f"Successfully processed subscription expiry emails. "
            f"Total emails sent: {count}"
        )
        return JSONResponse(status_code=200, content={"message": f"{count} End emails sent successfully."})
    except Exception as e:
        logger.error(
            f"Failed to process subscription expiry emails. Error: {str(e)}",
            exc_info=True
        )
        return JSONResponse(status_code=500, content={"error": str(e)})


@router.post("/send-reminder-email", response_model=DeleteUserSchema)
async  def send_reminder_email_endpoint(email: str, user_name: str, subscription_plan: str,expiry_date: str):
    logger.info(f"Sending reminder email to {email} (User: {user_name}, Plan: {subscription_plan}, Expiry: {expiry_date})")
    await reminder_email(email=email, user_name=user_name , subscription_plan=subscription_plan, expiry_date=expiry_date)
    
    logger.info(f"Reminder email successfully sent to {email}")
    return {"message": "Email successfully send"}


@router.post("/send-subscription-reminder-email")
def send_subscription_reminder_emails_endpoint(db: Session = Depends(get_db)):
    logger.info("Starting subscription reminder email batch process")

    count = send_subscription_reminder_emails(db)
    logger.info(f"Completed sending {count} reminder emails")
    return {"message": f"{count} reminder email sent."}
