# backend/app/security/jwt.py
# JWT Token Generation and Validation

from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from jose import JWTError, jwt
from passlib.context import CryptContext
import uuid
import logging

logger = logging.getLogger(__name__)

SECRET_KEY = "your-super-secret-key-change-this-in-production"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30
REFRESH_TOKEN_EXPIRE_DAYS = 7

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# =====================================================
# PASSWORD UTILITIES
# =====================================================

def hash_password(plain_password: str) -> str:
    """Hash a plain text password using bcrypt"""
    return pwd_context.hash(plain_password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash"""
    return pwd_context.verify(plain_password, hashed_password)

# =====================================================
# TOKEN UTILITIES
# =====================================================

def create_access_token(
    data: Dict[str, Any],
    expires_delta: Optional[timedelta] = None
) -> str:
    """Create a JWT access token"""
    to_encode = data.copy()
    
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode.update({
        "exp": expire,
        "iat": datetime.utcnow(),
        "jti": str(uuid.uuid4()),
        "type": "access"
    })
    
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def create_refresh_token(
    data: Dict[str, Any],
    expires_delta: Optional[timedelta] = None
) -> str:
    """Create a JWT refresh token"""
    to_encode = data.copy()
    
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    
    to_encode.update({
        "exp": expire,
        "iat": datetime.utcnow(),
        "jti": str(uuid.uuid4()),
        "type": "refresh"
    })
    
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def decode_token(token: str) -> Optional[Dict[str, Any]]:
    """Decode and validate a JWT token"""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except JWTError as e:
        logger.warning(f"JWT decode error: {e}")
        return None

def verify_token(token: str, token_type: str = "access") -> Optional[Dict[str, Any]]:
    """Verify token signature, expiry, and type"""
    payload = decode_token(token)
    if not payload:
        return None
    if payload.get("type") != token_type:
        logger.warning(f"Token type mismatch: expected {token_type}, got {payload.get('type')}")
        return None
    return payload

def get_token_expiry(token: str) -> Optional[datetime]:
    """Get token expiry datetime"""
    payload = decode_token(token)
    if payload and "exp" in payload:
        return datetime.utcfromtimestamp(payload["exp"])
    return None

def is_token_expired(token: str) -> bool:
    """Check if a token is expired"""
    expiry = get_token_expiry(token)
    if not expiry:
        return True
    return datetime.utcnow() > expiry

def extract_user_id(token: str) -> Optional[str]:
    """Extract user ID from token payload"""
    payload = decode_token(token)
    return payload.get("sub") if payload else None

def extract_user_role(token: str) -> Optional[str]:
    """Extract user role from token payload"""
    payload = decode_token(token)
    return payload.get("role") if payload else None
