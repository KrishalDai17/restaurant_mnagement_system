# backend/app/api/v1/auth.py
# Authentication Endpoints

from fastapi import APIRouter, Depends, HTTPException, status, Request, Response
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from datetime import datetime, timedelta
from typing import Optional
import logging
import uuid

from app.security.jwt import (
    hash_password, verify_password,
    create_access_token, create_refresh_token,
    verify_token, decode_token
)
from app.security.permissions import get_current_active_user, CurrentUser
from app.schemas import (
    LoginRequest, LoginResponse, RefreshTokenRequest,
    ChangePasswordRequest, SuccessResponse, UserResponse
)

router = APIRouter(prefix="/auth", tags=["Authentication"])
logger = logging.getLogger(__name__)

# In production, these would use the real DB session + models
# Placeholder DB for illustration:
FAKE_USERS_DB: dict = {}

ACCESS_TOKEN_EXPIRE_MINUTES = 30
REFRESH_TOKEN_EXPIRE_DAYS = 7

# =====================================================
# LOGIN
# =====================================================

@router.post("/login", response_model=LoginResponse, summary="User Login")
async def login(
    request: Request,
    credentials: LoginRequest,
):
    """
    Authenticate a user and return JWT access + refresh tokens.
    
    - **username**: staff username
    - **password**: staff password
    
    Returns access token (30 min) and refresh token (7 days).
    """
    # In real implementation: query user from database
    # user = await get_user_by_username(db, credentials.username)
    
    # Simulate lookup (replace with real DB query)
    user_data = FAKE_USERS_DB.get(credentials.username)
    
    if not user_data:
        # Rate-limit-friendly: same error for wrong user or wrong password
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    if not verify_password(credentials.password, user_data["password_hash"]):
        # Increment login attempts in DB
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    if not user_data.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated. Contact your administrator."
        )
    
    # Build token payload
    token_data = {
        "sub": str(user_data["id"]),
        "username": user_data["username"],
        "email": user_data["email"],
        "role": user_data["role"],
        "branch_id": str(user_data.get("branch_id", "")),
        "is_active": user_data["is_active"],
    }
    
    access_token = create_access_token(
        data=token_data,
        expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    refresh_token = create_refresh_token(
        data={"sub": str(user_data["id"]), "username": user_data["username"]},
        expires_delta=timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    )
    
    # In production: store refresh token in DB (user_sessions table)
    # Also: update user's last_login and last_login_ip
    # Also: log to audit_logs
    
    logger.info(f"User '{credentials.username}' logged in from {request.client.host}")
    
    user_response = UserResponse(
        id=user_data["id"],
        username=user_data["username"],
        email=user_data["email"],
        phone_number=user_data.get("phone_number"),
        first_name=user_data.get("first_name"),
        last_name=user_data.get("last_name"),
        full_name=f"{user_data.get('first_name','')} {user_data.get('last_name','')}".strip(),
        role=user_data["role"],
        is_active=user_data["is_active"],
        last_login=None,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    
    return LoginResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=user_response,
    )

# =====================================================
# REFRESH TOKEN
# =====================================================

@router.post("/refresh", response_model=dict, summary="Refresh Access Token")
async def refresh_access_token(
    request: Request,
    body: RefreshTokenRequest,
):
    """
    Use a refresh token to get a new access token without re-login.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired refresh token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    payload = verify_token(body.refresh_token, token_type="refresh")
    if not payload:
        raise credentials_exception
    
    user_id = payload.get("sub")
    username = payload.get("username")
    
    if not user_id:
        raise credentials_exception
    
    # In production: verify the refresh token exists in user_sessions table
    # and has not been revoked
    
    # Re-fetch user from DB for latest role/permissions
    user_data = FAKE_USERS_DB.get(username)
    if not user_data or not user_data.get("is_active"):
        raise credentials_exception
    
    token_data = {
        "sub": str(user_data["id"]),
        "username": user_data["username"],
        "email": user_data["email"],
        "role": user_data["role"],
        "branch_id": str(user_data.get("branch_id", "")),
        "is_active": user_data["is_active"],
    }
    
    new_access_token = create_access_token(
        data=token_data,
        expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    
    logger.info(f"Access token refreshed for user ID: {user_id}")
    
    return {
        "access_token": new_access_token,
        "token_type": "bearer",
        "expires_in": ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    }

# =====================================================
# LOGOUT
# =====================================================

@router.post("/logout", response_model=SuccessResponse, summary="User Logout")
async def logout(
    request: Request,
    body: RefreshTokenRequest,
    current_user: CurrentUser = Depends(get_current_active_user),
):
    """
    Invalidate the current refresh token and log the user out.
    """
    # In production: delete the session from user_sessions table
    # Also: add refresh token to a token blacklist or mark session as expired
    
    logger.info(f"User '{current_user.username}' logged out")
    
    return SuccessResponse(message="Logged out successfully")

# =====================================================
# CHANGE PASSWORD
# =====================================================

@router.post("/change-password", response_model=SuccessResponse, summary="Change Password")
async def change_password(
    request: Request,
    body: ChangePasswordRequest,
    current_user: CurrentUser = Depends(get_current_active_user),
):
    """
    Change the authenticated user's password.
    Requires old password verification.
    """
    user_data = FAKE_USERS_DB.get(current_user.username)
    
    if not user_data:
        raise HTTPException(status_code=404, detail="User not found")
    
    if not verify_password(body.old_password, user_data["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect"
        )
    
    # In production: update password_hash in DB
    new_hash = hash_password(body.new_password)
    FAKE_USERS_DB[current_user.username]["password_hash"] = new_hash
    
    # In production: revoke all existing sessions to force re-login
    
    logger.info(f"Password changed for user '{current_user.username}'")
    
    return SuccessResponse(message="Password changed successfully")

# =====================================================
# GET CURRENT USER
# =====================================================

@router.get("/me", response_model=UserResponse, summary="Get Current User")
async def get_me(
    current_user: CurrentUser = Depends(get_current_active_user),
):
    """
    Get the currently authenticated user's profile and role.
    """
    user_data = FAKE_USERS_DB.get(current_user.username, {})
    
    return UserResponse(
        id=uuid.UUID(current_user.id),
        username=current_user.username,
        email=current_user.email,
        phone_number=user_data.get("phone_number"),
        first_name=user_data.get("first_name"),
        last_name=user_data.get("last_name"),
        full_name=f"{user_data.get('first_name','')} {user_data.get('last_name','')}".strip(),
        role=current_user.role,
        is_active=current_user.is_active,
        last_login=user_data.get("last_login"),
        created_at=user_data.get("created_at", datetime.utcnow()),
        updated_at=user_data.get("updated_at", datetime.utcnow()),
    )

# =====================================================
# GET PERMISSIONS
# =====================================================

@router.get("/permissions", response_model=dict, summary="Get My Permissions")
async def get_my_permissions(
    current_user: CurrentUser = Depends(get_current_active_user),
):
    """
    Get the list of permissions for the current authenticated user.
    Useful for Flutter app to conditionally show/hide UI elements.
    """
    return {
        "role": current_user.role,
        "permissions": list(current_user.permissions),
    }
