from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import jwt, JWTError
from sqlalchemy.orm import Session
from app.core.config import settings
from app.db.session import get_db
from app.modules.user.user_model import UserModel
from app.modules.role.role_model import RoleModel

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/login")

def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
        user_email: str = payload.get("sub")  # Ensure 'sub' contains email or user_id
        if not user_email:
            raise HTTPException(status_code=401, detail="Invalid token")
        # Query the user from the database
        user = db.query(UserModel).filter(UserModel.email == user_email).first()
        if not user:
            raise HTTPException(status_code=401, detail="User not found")
        
        if not user or user.is_deleted:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User no longer exists. Please login again.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User inactive. Please contact support team.",
            )
        
        role = db.query(RoleModel).filter(RoleModel.role_id == user.role_id).first()

        if not role or not role.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User inactive. Please contact support team.",
            )

        if not role or role.is_deleted:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User no longer exists. Please login again.",
            )
        

        return user
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")



