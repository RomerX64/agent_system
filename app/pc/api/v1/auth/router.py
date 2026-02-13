import jwt
import logging
from datetime import datetime, timedelta
from fastapi import APIRouter, HTTPException, Depends, status
from fastapi.security import OAuth2PasswordBearer
from passlib.hash import bcrypt
from app.pc.infrastructure.config import settings
from app.pc.api.v1.auth.schemas import LoginRequest, Token, UserResponse

router = APIRouter(prefix="/auth", tags=["auth"])
logger = logging.getLogger(__name__)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")

def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=settings.JWT_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return encoded_jwt

def verify_password(plain_password, hashed_password):
    # For now, we only have one admin user defined in env vars
    # In production with multiple users, use bcrypt.verify(plain_password, hashed_password)
    # But settings.ADMIN_PASSWORD_HASH might be empty in dev, so we check equality for simple setup or bcrypt if hash provided
    if not settings.ADMIN_PASSWORD_HASH:
         # Fallback for dev if no hash set: matches if password is 'admin' or same as username
         return plain_password == "admin" 
    try:
        return bcrypt.verify(plain_password, settings.ADMIN_PASSWORD_HASH)
    except Exception:
        return False

async def get_current_user(token: str = Depends(oauth2_scheme)):
    try:
        payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
        if username != settings.ADMIN_USERNAME:
             raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
        return UserResponse(username=username)
    except jwt.PyJWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Could not validate credentials")

@router.post("/login", response_model=Token)
async def login(request: LoginRequest):
    if request.username != settings.ADMIN_USERNAME:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect username or password")
    
    if not verify_password(request.password, settings.ADMIN_PASSWORD_HASH):
        # Allow dev/admin default if no hash is set in env
        if not settings.ADMIN_PASSWORD_HASH and request.password == "admin":
             pass
        else:
             raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect username or password")

    access_token = create_access_token(data={"sub": request.username})
    return {"access_token": access_token, "token_type": "bearer"}

@router.get("/me", response_model=UserResponse)
async def read_users_me(current_user: UserResponse = Depends(get_current_user)):
    return current_user
