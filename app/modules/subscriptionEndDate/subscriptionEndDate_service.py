from fastapi_mail import FastMail, MessageSchema
from app.utils.email import  render_email_template
from app.core.mail_config import conf
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from app.modules.user.user_model import UserModel
from app.modules.subscription_plan.subscriptionPlan_model import SubscriptionPlanModel
import asyncio
from app.core.config import settings
from app.utils.logger_config import logger
from datetime import datetime


def format_date(date_str: str) -> str:
    try:
        # Parse input date (assuming ISO format or compatible)
        dt = datetime.fromisoformat(date_str)
        return dt.strftime('%d-%m-%Y')
    except ValueError:
        return date_str

async def send_enddate_finish_email(
    email: str, user_name: str, subscription_plan: str, expiry_date: str
):
    logger.info(f"Preparing expiration email for {email} (User: {user_name})")

    formatted_expiry_date = format_date(expiry_date)

    context = {
        "user_name": user_name,
        "subscription_plan": subscription_plan,
        "expiry_date": formatted_expiry_date,
        "EMAIL_LOGO_URL": settings.EMAIL_LOGO_URL, 
    }

    message = MessageSchema(
        subject="Your Subscription Has Expired",
        recipients=[email],
        body=render_email_template(settings.SUBSCRIPTION_EXPIRED_EMAIL_TEMPLATE, context),  # Create this template
        
        subtype="html"
    )

    logger.info(f"Successfully message send {message}")

    fm = FastMail(conf)  # assuming `conf` is your email config
    await fm.send_message(message)
    logger.info(f"Successfully sent expiration email to {email}")


def check_and_send_end_emails(db: Session):
    
    logger.info("Starting process to check and send subscription end emails")
    now = datetime.utcnow()
    logger.debug(f"Current time for expiration check: {now}")
    expiring_users = db.query(UserModel).filter(UserModel.subscription_end_date <= now, 
                                                UserModel.end_notification_sent == False, UserModel.is_deleted == False).all()

    logger.info(f"Found {len(expiring_users)} users with expired subscriptions")                                    
    sent_count = 0

    for user in expiring_users:
        logger.debug(f"Processing user {user.email} (ID: {user.user_id})")
        plan = db.query(SubscriptionPlanModel).filter(SubscriptionPlanModel.subscription_plan_id == user.subscription_plan_id).first()

        logger.debug(f"User {user.email} has plan: {plan.subscription_plan_name if plan else 'Unknown'}")
        asyncio.run(send_enddate_finish_email(
            email=user.email,
            user_name=f"{user.first_name} {user.last_name}",
            subscription_plan=plan.subscription_plan_name if plan else "Unknown Plan",
            expiry_date=user.subscription_end_date.strftime('%Y-%m-%d %H:%M:%S')
        ))

        user.end_notification_sent = True
        db.commit()
        sent_count += 1

        logger.info(f"Successfully sent expiration email to {user.email}")

    db.close()
    logger.info(f"Completed sending expiration emails. Total sent: {sent_count}")
    return sent_count



async def reminder_email(
    email: str, user_name: str, subscription_plan: str, expiry_date: str
):
    logger.info(
        f"Preparing reminder email for {email} "
        f"(User: {user_name}, Plan: {subscription_plan}, Expires: {expiry_date})"
    )
    
    formatted_expiry_date = format_date(expiry_date)

    context = {
        "user_name": user_name,
        "subscription_plan": subscription_plan,
        "expiry_date": formatted_expiry_date,
        "EMAIL_LOGO_URL": settings.EMAIL_LOGO_URL, 
    }

    message = MessageSchema(
        subject="Your Subscription Expired Soon",
        recipients=[email],
        # body=render_email_template('subscription_reminder_email.html', context), 
        body=render_email_template(settings.SUBSCRIPTION_REMINDER_EMAIL_TEMPLATE, context),  # Create this template
        
        subtype="html"
    )

    logger.debug(f"Email message prepared for {email}, {message}")

    fm = FastMail(conf)  # assuming `conf` is your email config
    await fm.send_message(message)
    logger.info(f"Successfully sent reminder email to {email}")



def send_subscription_reminder_emails(db: Session):
    logger.info(f"Starting subscription reminder process at {datetime.utcnow()}")

    now = datetime.utcnow()
    reminder_time = now + timedelta(days=5)

    users_to_remind = db.query(UserModel).filter(
        UserModel.subscription_end_date <= reminder_time,
        UserModel.subscription_end_date > now,
        UserModel.reminder_notification_sent == False,
        UserModel.is_deleted == False
    ).all()
    logger.info(f"Found {len(users_to_remind)} users requiring reminders")

    sent_count = 0

    for user in users_to_remind:
        logger.debug(f"Processing reminder for user {user.email}")
        plan = db.query(SubscriptionPlanModel).filter(
            SubscriptionPlanModel.subscription_plan_id == user.subscription_plan_id).first()

        asyncio.run(reminder_email(
            email=user.email,
            user_name=f"{user.first_name} {user.last_name}",
            subscription_plan=plan.subscription_plan_name if plan else "Unknown Plan",
            expiry_date=user.subscription_end_date.strftime('%Y-%m-%d %H:%M:%S')
        ))

        user.reminder_notification_sent = True
        db.commit()
        sent_count += 1
        logger.info(f"Sent reminder to {user.email} successfully")
        logger.info(f"Sent reminder successfully {sent_count}")

    return sent_count




