"""
Authentication module using Firebase Admin SDK. 
Provides JWT token verification for user authentication.
"""
import os
import threading
from typing import Optional
from functools import lru_cache

from fastapi import HTTPException, Header, status
import firebase_admin
from firebase_admin import credentials, auth
from firebase_admin.auth import InvalidIdTokenError, ExpiredIdTokenError, RevokedIdTokenError


_initialized = False
_lock = threading.Lock()


def _init() -> None:
    """
    Initialize Firebase Admin SDK with thread safety.
    Uses double-checked locking pattern to prevent race conditions.
    """
    global _initialized
    if _initialized:
        return
    
    with _lock:
        if _initialized:  # Double-check pattern
            return
        
        sa_path = os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON")
        if not sa_path or not os.path.isfile(sa_path):
            raise RuntimeError(
                "FIREBASE_SERVICE_ACCOUNT_JSON environment variable is not set "
                "or file does not exist"
            )
        
        cred = credentials.Certificate(sa_path)
        firebase_admin.initialize_app(cred)
        _initialized = True


def get_current_user(authorization: Optional[str] = Header(None)) -> str:
    """
    Extract and verify Firebase JWT token from Authorization header.
    
    Args:
        authorization: Bearer token from Authorization header
        
    Returns: 
        User ID (uid) from verified token
        
    Raises: 
        HTTPException: 401 if token is invalid, expired, or missing
    """
    _init()
    
    if not authorization: 
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Authorization header",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    if not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authorization scheme.  Expected: Bearer",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    token = authorization.split(" ", 1)[1]
    
    try:
        decoded = auth.verify_id_token(token)
        uid = decoded.get("uid")
        
        if not uid:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token missing uid claim",
            )
        
        return uid
        
    except (InvalidIdTokenError, ValueError) as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid token: {str(e)}",
        )
    except ExpiredIdTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
        )
    except RevokedIdTokenError: 
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has been revoked",
        )
    except Exception as e:
        # Log unexpected errors but don't expose details
        print(f"Unexpected auth error: {e}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication failed",
        )