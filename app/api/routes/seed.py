from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.modules.user.user_model import UserModel
from app.utils.password import get_password_hash, verify_password
# from app.utils.jwt import create_access_token  # For JWT login

router = APIRouter()

# Default Superadmin Credentials
SUPERADMIN_EMAIL = "dhriti@ovntech.com"
SUPERADMIN_PASSWORD = "Admin@123"  # Set your own secure password

SECOND_SUPERADMIN_EMAIL = "projects@ovntech.com"
SECOND_SUPERADMIN_PASSWORD = "Welcome#2025"

@router.post("/seed")
def seed_superadmins(db: Session = Depends(get_db)):
    """API to create default Superadmin users if they do not exist"""

    superadmins = [
        {"email": SUPERADMIN_EMAIL, "password": SUPERADMIN_PASSWORD, "user_name": "superadmin"},
        {"email": SECOND_SUPERADMIN_EMAIL, "password": SECOND_SUPERADMIN_PASSWORD, "user_name": "second_superadmin"}
    ]

    created_superadmins = []

    for superadmin in superadmins:
        existing_user = db.query(UserModel).filter(UserModel.email == superadmin["email"]).first()
        if not existing_user:
            hashed_password = get_password_hash(superadmin["password"])
            superadmin_entry = UserModel(
                user_name=superadmin["user_name"],
                email=superadmin["email"],
                password_hash=hashed_password,
                role_id=1 , # Superadmin role
                city_id="BA",
                state_id="KA",
                country_id="IN",
            )
            db.add(superadmin_entry)

            db.flush()

            created_superadmins.append({
                "email": superadmin["email"],
                "password": superadmin["password"]  
            })
    db.commit()
           


    return {"message": "Superadmins seeding completed","emails": created_superadmins}

#single user
# @router.post("/seed")
# def seed_superadmin(db: Session = Depends(get_db)):
#     """API to create a default Superadmin user if not exists"""
#     existing_user = db.query(UserModel).filter(UserModel.email == SUPERADMIN_EMAIL).first()

#     if existing_user:
#         return {"message": "Superadmin already exists"}

#     hashed_password = get_password_hash(SUPERADMIN_PASSWORD)
#     superadmin = UserModel(
#         user_name="superadmin",
#         email=SUPERADMIN_EMAIL,
#         password_hash=hashed_password,
#         role_id=1
#     )

#     db.add(superadmin)
#     db.commit()
#     db.refresh(superadmin)

#     return {"message": "Superadmin created successfully", "email": superadmin.email}
