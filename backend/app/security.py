"""Password hashing and stateless signed sessions for course demonstration."""
import base64
import hashlib
import hmac
import os
from datetime import datetime, timedelta, timezone
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
from .db import get_db
from .models import User

SECRET_KEY = os.getenv('JWT_SECRET', 'local-demo-replace-this-with-a-long-random-key')
ALGO = 'HS256'
auth_header = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    output = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, 260000)
    return 'pbkdf2$' + base64.urlsafe_b64encode(salt).decode() + '$' + base64.urlsafe_b64encode(output).decode()


def verify_password(password: str, stored: str) -> bool:
    try:
        prefix, s, digest = stored.split('$')
        if prefix != 'pbkdf2': return False
        actual = hashlib.pbkdf2_hmac('sha256', password.encode(), base64.urlsafe_b64decode(s), 260000)
        return hmac.compare_digest(actual, base64.urlsafe_b64decode(digest))
    except (ValueError, TypeError):
        return False


def token_for(user: User) -> str:
    return jwt.encode({'sub': str(user.id), 'exp': datetime.now(timezone.utc) + timedelta(hours=12)}, SECRET_KEY, algorithm=ALGO)


def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(auth_header), db: Session = Depends(get_db)) -> User:
    if not credentials:
        raise HTTPException(status_code=401, detail='请先登录')
    try:
        decoded = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[ALGO])
        user = db.get(User, int(decoded['sub']))
        if user is None: raise ValueError('Unknown user')
        return user
    except (jwt.PyJWTError, ValueError, KeyError):
        raise HTTPException(status_code=401, detail='登录已过期，请重新登录')


def admin_only(user: User = Depends(current_user)) -> User:
    if user.role != 'admin':
        raise HTTPException(status_code=403, detail='仅管理员可执行此操作')
    return user
