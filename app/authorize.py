from datetime import datetime, timedelta
from typing import Optional, Union

from fastapi import Depends, HTTPException, status, Request
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from . import crud, models
from .database import get_db
from dotenv import load_dotenv

# JWT settings - using environment variables
import os

SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "your-strong-random-secret-keyy")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.environ.get("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))

# Point tokenUrl to the login endpoint implemented in app.main
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

# Separate OAuth2 scheme for admin authentication
# Note: The tokenUrl is just for documentation - Swagger UI uses this for the authorize button
oauth2_admin_scheme = OAuth2PasswordBearer(
    tokenUrl="/auth/admin-login",
    scheme_name="OAuth2PasswordBearerAdmin"  # Explicitly set scheme name
)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + (
        expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def _decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )


def get_current_user_id(token: str = Depends(oauth2_scheme)) -> int:
    """Extract user ID from JWT token. Raises 401 if token is invalid."""
    try:
        payload = _decode_token(token)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Could not validate token: {str(e)}",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    subject = payload.get("sub")
    if subject is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload: missing 'sub' field",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        return int(subject)
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid subject in token: expected integer, got {type(subject).__name__}",
            headers={"WWW-Authenticate": "Bearer"},
        )


def get_current_user(
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> models.User:
    """Get current user from user_id. Validates user exists and is active."""
    user = crud.get_user(db, user_id=current_user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"User with ID {current_user_id} not found",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive",
        )
    return user


def get_current_admin(
    token: str = Depends(oauth2_admin_scheme),
    db: Session = Depends(get_db),
) -> models.Admin:
    """Get current admin from JWT token. Validates token and checks admin exists and is active."""
    try:
        payload = _decode_token(token)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Could not validate token: {str(e)}",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    subject = payload.get("sub")
    if subject is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload: missing 'sub' field",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    try:
        admin_id = int(subject)
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid subject in token: expected integer, got {type(subject).__name__}",
            headers={"WWW-Authenticate": "Bearer"},
        )

    admin = crud.get_admin(db, admin_id)
    if not admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Admin with ID {admin_id} not found",
        )
    if not admin.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin account is inactive",
        )
    return admin


def get_current_user_or_admin(
    request: Request,
    db: Session = Depends(get_db),
) -> tuple[Optional[models.User], Optional[models.Admin]]:
    """
    Get current user or admin - accepts either authentication type.
    Returns (user, admin) tuple where one will be None.
    Admins can access user endpoints using this dependency.
    """
    # Try to get Authorization header
    auth_header = request.headers.get("Authorization")
    
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required: please authenticate as user or admin",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    token = auth_header.replace("Bearer ", "")
    
    # Try admin first
    try:
        payload = _decode_token(token)
        admin_id = int(payload.get("sub"))
        admin = crud.get_admin(db, admin_id)
        if admin and admin.is_active:
            return (None, admin)
    except (HTTPException, ValueError, TypeError, AttributeError):
        pass
    
    # Try user
    try:
        payload = _decode_token(token)
        user_id = int(payload.get("sub"))
        user = crud.get_user(db, user_id)
        if user and user.is_active:
            return (user, None)
    except (HTTPException, ValueError, TypeError, AttributeError):
        pass
    
    # If neither worked, raise 401
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid token: could not authenticate as user or admin",
        headers={"WWW-Authenticate": "Bearer"},
    )
