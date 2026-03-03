from itsdangerous import URLSafeTimedSerializer
from app.core.config import settings
from sqlalchemy.orm import Session
from app.modules.user.user_model import UserModel
from app.modules.role.role_model import RoleModel
from app.modules.user.user_schema import RegisterUserSchema, CreatePasswordSchema
from fastapi import  HTTPException, Request, BackgroundTasks
from datetime import datetime, timedelta
from app.utils.password import hash_password
from app.utils.jwt import verify_access_token, create_access_token
from fastapi_mail import FastMail, MessageSchema
from app.core.mail_config import conf
from app.utils.email import  render_email_template
from jose import jwt, JWTError
from app.utils.logger_config import logger
from datetime import datetime




def format_date(date_str: str) -> str:
    try:
        # Parse input date (assuming ISO format or compatible)
        dt = datetime.fromisoformat(date_str)
        return dt.strftime('%d-%m-%Y')
    except ValueError:
        return date_str


class PasswordResetTokenGenerator:
    def __init__(self):
        self.serializer = URLSafeTimedSerializer(settings.jwt_secret_key)

    def make_token(self, user_id: int) -> str:
        """Generate a password reset token."""
        token = self.serializer.dumps(user_id, salt="password-reset")
        logger.info(f"Generated password reset token for user_id: {token}")
        return token
    
    def confirm_token(self, token: str, expiration: int = 3600) -> int:
        try:
            user_id = self.serializer.loads(token, salt="password-reset", max_age=expiration)
            logger.info(f"Password reset token confirmed for user_id: {user_id}")
            print(f"Decoded User ID: {user_id}")
        except Exception as e:
            print(f"Token Validation Error: {e}")
            logger.error(f"Token validation error: {e}")
            raise ValueError("Invalid or expired token")
        return user_id



async def send_verification_email(email: str, token: str):
    """Send a verification email with a JWT token."""
    logger.info(f"Preparing verification email for: {email}")
    domain_url = settings.domain_url 
    verification_url = f"{domain_url}/verify-email?token={token}"

    context = {
        'verify_url': verification_url,
        "EMAIL_LOGO_URL": settings.EMAIL_LOGO_URL, 
    }

    message = MessageSchema(
        subject="Verify Your Email",
        recipients=[email],
        body=render_email_template(settings.VERIFY_EMAIL_TEMPLATE, context),
        subtype="html"
    )
    fm = FastMail(conf)
    await fm.send_message(message)
    logger.info(f"Verification email sent successfully to: {email}")



async def register_user(
    db: Session,
    register_user_data: RegisterUserSchema,
    request: Request,
):
    try:
        logger.info(f"Attempting to register user with email: {register_user_data.email}")
        existing_user = db.query(UserModel).filter(UserModel.email == register_user_data.email).first()
        if existing_user:
            logger.warning(f"Registration failed - email already registered: {register_user_data.email}")
            raise HTTPException(status_code=400, detail="Email already registered")
        
        customer_role = db.query(RoleModel).filter(RoleModel.role_name == "subscriber").first()
        if not customer_role:
            logger.error("Registration failed - Subscriber role not found {customer_role}")
            raise HTTPException(status_code=400, detail="Subscriber role not found")

        ip_address = request.client.host
        # Create new user with is_active = False
        user_dict = register_user_data.dict(exclude_unset=True)
        # user_dict["password_hash"] = hashed_password
        user_dict["role_id"] = customer_role.role_id
        user_dict["is_active"] = False  
        user_dict["created_at"] = datetime.utcnow()
        user_dict["ip_address"] = ip_address

        new_user = UserModel(**user_dict)

        db.add(new_user)
        db.commit()
        db.refresh(new_user)

        token = create_access_token({"email": new_user.email}, expires_delta=timedelta(hours=1))
        logger.info(f"User token: {token}")

        logger.info(f"Sending email to {new_user.email} at {datetime.now()}")
        await send_verification_email(new_user.email, token)
        logger.info(f"Email sending finished at {datetime.now()}")

        logger.info(f"User registered successfully: {new_user}")

        return new_user

    except Exception as e:
        db.rollback()
        logger.exception(f"Error during registration for email {register_user_data}: {str(e)}")
        raise HTTPException(status_code=400, detail=f"Error creating register: {str(e)}")


def verify_email(token: str, db: Session):
    
    try:
        logger.info(f"Starting email verification for token: {token}")
        payload = verify_access_token(token)
        
        if not payload:
            logger.warning(f"Invalid or expired token during email verification.{payload}")
            raise HTTPException(status_code=400, detail="Invalid or expired token")
        
        email = payload.get("email")
        user = db.query(UserModel).filter(UserModel.email == email).first()

        if not user:
            logger.warning(f"User not found for email: {user}")
            raise HTTPException(status_code=404, detail="User not found")

        if user.is_active:
            logger.info(f"Email already verified for user: {user.is_active}")
            return {"message": "Email is already verified."}

        # Activate the user
        user.is_active = True
        db.commit()

        logger.info(f"Email verified and user activated for email: {db}")

    except Exception as e:
        db.rollback()
        logger.error(f"Error during email verification: {str(e)}")
        raise HTTPException(status_code=400, detail=f"Error creating verify email: {str(e)}")     


def get_email_from_token(token: str) -> str:
    try:
        logger.info("Decoding token to extract email.")
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
        email = payload.get("email")
        if email is None:
            logger.warning(f"Email not found in token payload.{email}")
            raise HTTPException(status_code=400, detail="Email not found in token")
        logger.info(f"Email extracted from token: {email}")
        return email
    except JWTError as e:
        logger.error(f"Invalid or expired token: {e}")
        raise HTTPException(status_code=401, detail="Invalid or expired token")


def create_password(create_password_data: CreatePasswordSchema,
    email: str,
    db: Session ):

    try:
        logger.info(f"Starting password creation for email: {create_password_data}")
        user = db.query(UserModel).filter(UserModel.email == email).first()
        if not user:
            logger.warning(f"User not found for email: {user}")
            raise HTTPException(status_code=404, detail="User not found")
        
        # Hash the password before storing
        hashed_password = hash_password(create_password_data.password_hash)

        user.password_hash = hashed_password
        user.updated_at = datetime.utcnow()
        logger.info(f"Hashed Password: {user.password_hash}")

        db.commit()
        db.refresh(user)
        logger.info(f"Password created successfully for email: {user}")
        return {"message": "Password created successfully"}

    except Exception as e:
        db.rollback()
        logger.error(f"Password creation failed for email: {user} - Error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


async def send_confirm_subscription_email(
    email: str,
    user_name: str,
    plan_name: str,
    amount_paid: float,
    start_date: str,
    expiry_date: str
):
    logger.info(f"Preparing subscription confirmation email for: {email, user_name}")
    
    formatted_start_date = format_date(start_date)
    formatted_expiry_date = format_date(expiry_date)

    context = {
        "user_name": user_name,
        "plan_name": plan_name,
        "amount_paid": f"${amount_paid:.2f}",
        "start_date": formatted_start_date,
        "expiry_date": formatted_expiry_date,
        "EMAIL_LOGO_URL": settings.EMAIL_LOGO_URL, 
    }

    message = MessageSchema(
        subject="Subscription Confirmed - Welcome Aboard!",
        recipients=[email],
        body=render_email_template(settings.SUBSCRIPTION_EMAIL_TEMPLATE, context),
        subtype="html"
    )

    fm = FastMail(conf)
    await fm.send_message(message)
    logger.info(f"Subscription confirmation email sent successfully to: {message}")

    
async def send_limit_finish_email(
    email: str, user_name: str,subscription_plan: str,
):
    logger.info(f"Preparing limit finish notification email for: {email, user_name ,subscription_plan}")
    context = {
        "user_name": user_name,
        "subscription_plan": subscription_plan,
        "EMAIL_LOGO_URL": settings.EMAIL_LOGO_URL,
    }

    message = MessageSchema(
        subject="Your Subscription Plan Limit Has Finished",
        recipients=[email],
        body=render_email_template(settings.LIMIT_FINISH_EMAIL_TEMPLATE, context),  # Template for limit finish
        subtype="html"
    )
    fm = FastMail(conf)  # Assuming `conf` is your email configuration
    await fm.send_message(message)
    logger.info(f"Limit finish notification email sent successfully to: {message}")




