from fastapi import APIRouter, Depends, HTTPException,Form, Request, status
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.modules.user.user_model import UserModel
from app.utils.jwt import create_access_token
from datetime import timedelta
from app.utils.email import send_email, render_email_template
from app.utils.password import hash_password, verify_password, validate_password
from app.core.config import settings
from app.utils.auth import get_current_user
from app.modules.user.auth_service import PasswordResetTokenGenerator
from app.modules.user.user_schema import RegisterUserSchema, DeleteUserSchema, CreatePasswordSchema
from app.modules.user.auth_service import register_user, verify_email, send_verification_email, create_password, get_email_from_token
from google.oauth2 import id_token
from google.auth.transport import requests
from app.modules.menu.menu_model import MenuModel
from app.modules.menu_privilege.menuPrivilege_model import MenuPrivilegeModel
from fastapi.security import OAuth2PasswordBearer
from fastapi.responses import JSONResponse
from app.modules.role.role_model import RoleModel 
# from app.modules.country.country_model import CountryModel
# from app.modules.state.state_model import StateModel
# from app.modules.city.city_model import CityModel
from app.modules.subscription_plan.subscriptionPlan_model import SubscriptionPlanModel
from app.utils.logger_config import logger
import time



router = APIRouter()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")
blacklisted_tokens = set()

@router.post("/google-login")
def google_login(google_token: str = Form(...), db: Session = Depends(get_db)):
    start_time = time.perf_counter()
    logger.info("Google login attempt received")
    try:
        logger.debug(f"Received Google token: {google_token}")
        print("Received Google token:", google_token)  # Log the received token

        # Verify Google ID token
        google_user = id_token.verify_oauth2_token(google_token, requests.Request(), settings.GOOGLE_CLIENT_ID)
        logger.debug(f"Decoded Google user data: {google_user}")
        print("Decoded Google user data:", google_user)  # Log the decoded token data

        if not google_user or "email" not in google_user:
            logger.warning("Invalid Google token - email missing")
            print("Invalid Google token")
            raise HTTPException(status_code=400, detail="Invalid Google token")

        # Check if user exists in DB
        user = db.query(UserModel).filter(UserModel.email == google_user["email"]).first()
        print("User found in DB:", user)  # Log user existence

        if not user:
            logger.info(f"User not found - creating new user for email: {google_user['email']}")
            print("User not found, creating a new user...")  # Log user creation
            # Create a new user if not exists
            user = UserModel(
                user_name=google_user["name"],
                email=google_user["email"],
                password_hash='',  # No password for Google login users
                role_id=2  # Set default role ID
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            logger.info(f"New user created: {user.email} (user_id: {user})")
            print("New user created:", user)  # Log new user details

        access_token = create_access_token(
            data={"sub": user.email},
            expires_delta=timedelta(minutes=settings.jwt_access_token_expire_minutes)
        )
        logger.info(f"JWT token generated for user_id: {access_token}")
        print("Generated access token:", access_token)  # Log the access token

        elapsed = time.perf_counter() - start_time
        logger.info(f"Google login successful for user_id: {user.user_id} - took {elapsed:.3f}s")

        return {"access_token": access_token, "token_type": "bearer"}

    except Exception as e:
        print("Error during Google login:", str(e))  # Log errors
        elapsed = time.perf_counter() - start_time
        logger.error(f"Google login failed: {str(e)} - took {elapsed:.3f}s")
        raise HTTPException(status_code=400, detail="Google login failed")


@router.post("/login", status_code=200)
def login( email: str = Form(...), password: str = Form(...), db: Session = Depends(get_db)):
    start_time = time.perf_counter()
    logger.info(f"Login attempt received - email: {email}")
    # Retrieve user from the database by email
    # user = db.query(UserModel).filter(UserModel.email == email,UserModel.is_deleted == False,UserModel.is_active == True).first()
    user = db.query(UserModel).filter(UserModel.email == email).first()

    if not user or (user.is_deleted and not user.is_active):
        logger.warning(f"Login failed - user not found or deleted & inactive - email: {email}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Account does not exist. Please create a new account."
        )
    
    if not user or (user.is_deleted and user.is_active):
        logger.warning(f"Login failed - user not found or deleted & inactive - email: {email}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Account does not exist. Please create a new account."
        )

    # if not user:
    if not user.is_deleted and not user.is_active:
        logger.warning(f"Login failed - user not found or inactive - email: {email}")
        raise HTTPException(
            status_code = status.HTTP_404_NOT_FOUND ,
            detail = "Account inactive. Please contact support team."
        )   
    

    role = db.query(RoleModel).filter(RoleModel.role_id == user.role_id).first()
    if not role or not role.is_active:
        logger.warning(f"Login failed - role inactive - email: {email}, role_id: {user.role_id}")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account inactive. Please contact support team."
        )
    
    if not role or (role.is_deleted and not role.is_active):
        logger.warning(f"Login failed - user not found or deleted & inactive - role_id: {user.role_id}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Account does not exist. Please create a new account."
        )
    
    if not role or (role.is_deleted and role.is_active):
        logger.warning(f"Login failed - user not found or deleted & inactive - role_id: {user.role_id}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Account does not exist. Please create a new account."
        )
    
    
    if not user or not verify_password(password, user.password_hash):
        elapsed = time.perf_counter() - start_time
        logger.warning(
            f"Login failed - incorrect password - email: {email} - "
            f"password_attempt: '{password}' - took {elapsed:.3f}s"
        )
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    menu_privilage = (
        db.query(MenuModel.menu_name)
        .join(MenuPrivilegeModel, MenuPrivilegeModel.menu_id == MenuModel.menu_id)
        .filter(MenuPrivilegeModel.role_id == user.role_id, MenuPrivilegeModel.is_deleted == False)
        .all()
    )

    menu_list = [perm[0] for perm in menu_privilage]

    role_name = db.query(RoleModel.role_name).filter(RoleModel.role_id == user.role_id).scalar()
    country_name = user.country_id
    state_name = user.state_id
    city_name = user.city_id
    subscription_plan_name = db.query(SubscriptionPlanModel.subscription_plan_name).filter(SubscriptionPlanModel.subscription_plan_id == user.subscription_plan_id).scalar()

    
    # Create an access token
    access_token = create_access_token(
        data={"sub": user.email},
        expires_delta=timedelta(minutes=settings.jwt_access_token_expire_minutes)
    )

    # me = user
    me = vars(user).copy()
    me.update({
    "country_name": country_name,
    "state_name": state_name,
    "city_name": city_name,
    "role_name": role_name,
    "subscription_plan_name": subscription_plan_name,
    })

    elapsed = time.perf_counter() - start_time
    logger.info(f"Login successful for user_id={user.user_id}, role_id={user.role_id} - took {elapsed:.3f}s")
    # Return the access token and token type
    return {"access_token": access_token, "token_type": "bearer", "menus": menu_list, "me": me}


@router.post("/logout", status_code=200)
def logout(token: str = Depends(oauth2_scheme)):
    blacklisted_tokens.add(token)
    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={"message": "Logout successful. Please remove the token from localStorage on the client side."}
    )


@router.put("/update-password", status_code=200)
def update_password(
    old_password: str, 
    new_password: str, 
    current_user: UserModel = Depends(get_current_user), 
    db: Session = Depends(get_db)
    ):

    start_time = time.perf_counter()
    logger.info(f"Password update attempt received - user_id: {current_user.user_id}, email: {current_user.email}")
    
    # Check if the old password is correct
    if not verify_password(old_password, current_user.password_hash):
        elapsed = time.perf_counter() - start_time
        logger.warning(f"Password update failed - incorrect old password - user_id: {current_user.user_id} - took {elapsed:.3f}s")
        raise HTTPException(status_code=400, detail="Old password is incorrect.")
    
    # Check if the new password is the same as the old password
    if old_password == new_password:
        elapsed = time.perf_counter() - start_time
        logger.warning(f"Password update failed - new password same as old password - user_id: {current_user.user_id} - took {elapsed:.3f}s")
        raise HTTPException(status_code=400, detail="New password must be different from the old password.")
    
    # Validate the new password strength
    if not validate_password(new_password):
        elapsed = time.perf_counter() - start_time
        logger.warning(
            f"Password update failed - weak new password - user_id: {current_user.user_id} - took {elapsed:.3f}s"
        )
        raise HTTPException(
            status_code=400,
            detail="Password must be at least 8 characters long, contain an uppercase letter, a special character, and a number."
        )
    
    # Hash the new password and update it in the database
    hashed_password = hash_password(new_password)
    current_user.password_hash = hashed_password
    db.commit()

    elapsed = time.perf_counter() - start_time
    logger.info(f"Password updated successfully - user_id: {current_user.user_id} - took {elapsed:.3f}s")
    return {"msg": "Password updated successfully"}



@router.post("/forgot-password", status_code=200)
def forgot_password(email: str = Form(...), db: Session = Depends(get_db)):
    start_time = time.perf_counter()
    logger.info(f"Password reset requested - email: {email}")
    # Check if user with the provided email exists
    user = db.query(UserModel).filter(UserModel.email == email).first()
    if not user:
        elapsed = time.perf_counter() - start_time
        logger.warning(f"Password reset failed - user not found - email: {email} - took {elapsed:.3f}s")
        raise HTTPException(status_code=404, detail="User not found")
    
    # Initialize token generator to create a reset token
    token_generator = PasswordResetTokenGenerator()
    reset_token = token_generator.make_token(user.user_id)
    
    # Use settings for domain URL
    domain_url = settings.domain_url 
    
    # Create the password reset link with the token embedded
    reset_link = f"{domain_url}/reset-password?token={reset_token}"
    
    # Prepare context for the email template
    context = {
        'reset_url': reset_link
    }

    # Render the email body from the template
    email_body = render_email_template(settings.PASSWORD_RESET_EMAIL_TEMPLATE, context)
    
    # Send the reset link to the user's email address
    # send_email(to_email=email, subject="Reset Your Password", body=email_body)
    logger.debug(f"Generated password reset link: {reset_link}")
    try:
        send_email(to_email=email, subject="Reset Your Password", body=email_body)
        logger.info(f"Email sent to {email} successfully.")
    except Exception as e:
        logger.error(f"Failed to send email to {email}: {e}")
        raise HTTPException(status_code=500, detail="Failed to send reset email")
    
    elapsed = time.perf_counter() - start_time
    logger.info(f"Password reset email sent successfully - email: {email} - took {elapsed:.3f}s")
    return {"message": "Password reset link sent to your email"}


@router.post("/reset-password", status_code=200)
def reset_password(token: str = Form(...), new_password: str = Form(...), db: Session = Depends(get_db)):
   
    start_time = time.perf_counter()
    logger.info(f"Password reset attempt received - token: {token[:10]}...")  
    token_generator = PasswordResetTokenGenerator()
    
    try:
        user_id = token_generator.confirm_token(token)
    except ValueError as e:
        elapsed = time.perf_counter() - start_time
        logger.warning(f"Password reset failed - invalid or expired token - error: {e} - took {elapsed:.3f}s")
        raise HTTPException(status_code=400, detail=str(e))
    
    user = db.query(UserModel).filter(UserModel.user_id == user_id).first()
    if not user:
        elapsed = time.perf_counter() - start_time
        logger.warning(f"Password reset failed - user not found - user_id: {user_id} - took {elapsed:.3f}s")
        raise HTTPException(status_code=404, detail="User not found")
    
    if not validate_password(new_password):
        elapsed = time.perf_counter() - start_time
        logger.warning(f"Password reset failed - weak new password - user_id: {user_id} - took {elapsed:.3f}s")
        raise HTTPException(
            status_code=400,
            detail="Password must be at least 8 characters long, contain an uppercase letter, a special character, and a number."
        )
    
    user.password_hash = hash_password(new_password)
    db.commit()

    elapsed = time.perf_counter() - start_time
    logger.info(f"Password reset successful - user_id: {user_id} - took {elapsed:.3f}s")
    return {"message": "Password reset successful"}


@router.post("/register", response_model=DeleteUserSchema)
async def register_user_endpoint(user_data: RegisterUserSchema, request: Request, db: Session = Depends(get_db), ):
    start_time = time.perf_counter()
    logger.info(f"User registration attempt received - email: {user_data.email}")
    # await register_user(db=db, register_user_data=user_data, request=request)
    try:
        await register_user(db=db, register_user_data=user_data, request=request)
    except Exception as e:
        elapsed = time.perf_counter() - start_time
        logger.error(f"User registration failed - email: {user_data.email} - error: {e} - took {elapsed:.3f}s")
        raise HTTPException(status_code=400, detail=str(e))
    
    elapsed = time.perf_counter() - start_time
    logger.info(f"User registration successful - email: {user_data.email} - took {elapsed:.3f}s")
    return {"message" : "Registered successfully, Please verify your email",}


@router.get("/verify-email", response_model=DeleteUserSchema)
def verify_email_endpoint(token: str, db: Session = Depends(get_db)):
    logger.info(f"Email verification attempt with token: {token}")
    verify_email(token=token, db=db )
    logger.info("Email verified successfully.")
    return {"message": "Email verified successfully!"}



@router.post("/send-verification-email", response_model=DeleteUserSchema)
async  def send_verification_email_endpoint(email: str, token: str):
    logger.info(f"Attempting to send verification email to: {email}")
    await send_verification_email(email=email, token=token )
    logger.info(f"Verification email sent successfully to: {email}")
    return {"message": "Email successfully send"}


@router.post("/create-password")
def create_password_endpoint(
    create_password_data: CreatePasswordSchema,
    token: str,
    db: Session = Depends(get_db)
):
    logger.info(f"Password creation attempt using token: {token}")
    email = get_email_from_token(token)
    logger.info(f"Token decoded successfully, email: {email}")
    response = create_password(create_password_data, email, db)
    logger.info(f"Password created successfully for email: {response}")
    return response








