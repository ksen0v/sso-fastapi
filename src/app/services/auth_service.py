from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime, timedelta
from typing import Optional, Dict
from uuid import UUID

from app.core.security import (
    verify_password, 
    create_access_token, 
    create_refresh_token,
    decode_token
)
from app.crud.user import get_user_by_username, get_user_by_email, create_user
from app.crud.token import create_refresh_token as crud_create_refresh_token, get_refresh_token, revoke_refresh_token
from app.schemas.auth import Token
from app.redis_client import redis_client
from app.config import settings

class AuthService:
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def register_user(self, email: str, username: str, password: str, full_name: str = None):
        if await get_user_by_email(self.db, email):
            raise ValueError("Пользователь с таким email уже существует")
        
        if await get_user_by_username(self.db, username):
            raise ValueError("Пользователь с таким именем уже существует")
        
        return await create_user(self.db, email, username, password, full_name)
    
    async def authenticate_user(self, username: str, password: str) -> Optional[Token]:
        user = await get_user_by_username(self.db, username)
        if not user:
            user = await get_user_by_email(self.db, username)
        
        if not user or not verify_password(password, user.hashed_password):
            return None
        
        if not user.is_active:
            raise ValueError("Пользователь неактивен")
        
        access_token = create_access_token(str(user.id))
        refresh_token = create_refresh_token(str(user.id))
        
        await crud_create_refresh_token(self.db, user.id, refresh_token)
        
        await redis_client.set(
            f"refresh:{user.id}:{refresh_token[-20:]}",
            "valid",
            ttl=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 3600
        )
        
        return Token(
            access_token=access_token,
            refresh_token=refresh_token
        )
    
    async def refresh_tokens(self, refresh_token: str) -> Optional[Token]:
        payload = decode_token(refresh_token)
        if not payload or payload.get("type") != "refresh":
            return None
        
        user_id = payload.get("sub")
        if not user_id:
            return None
        
        if await redis_client.exists(f"revoked:{refresh_token[-20:]}"):
            return None
        
        db_token = await get_refresh_token(self.db, refresh_token)
        if not db_token or db_token.is_revoked or datetime.utcnow() > db_token.expires_at:
            return None
        
        new_access_token = create_access_token(user_id)
        new_refresh_token = create_refresh_token(user_id)
        
        await revoke_refresh_token(self.db, refresh_token)
        
        await redis_client.set(
            f"revoked:{refresh_token[-20:]}",
            "revoked",
            ttl=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 3600
        )
        
        await crud_create_refresh_token(self.db, UUID(user_id), new_refresh_token)
        
        await redis_client.set(
            f"refresh:{user_id}:{new_refresh_token[-20:]}",
            "valid",
            ttl=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 3600
        )
        
        return Token(
            access_token=new_access_token,
            refresh_token=new_refresh_token
        )
    
    async def logout(self, access_token: str, refresh_token: str = None):
        payload = decode_token(access_token)
        if payload:
            exp_timestamp = payload.get("exp")
            if exp_timestamp:
                expires_in = exp_timestamp - int(datetime.utcnow().timestamp())
                if expires_in > 0:
                    await redis_client.set(
                        f"blacklist:{access_token}",
                        "revoked",
                        ttl=expires_in
                    )
        
        if refresh_token:
            await revoke_refresh_token(self.db, refresh_token)
            await redis_client.set(
                f"revoked:{refresh_token[-20:]}",
                "revoked",
                ttl=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 3600
            )
    
    async def verify_access_token(self, token: str) -> Dict:
        if await redis_client.exists(f"blacklist:{token}"):
            return {"valid": False, "error": "Токен отозван"}
        
        payload = decode_token(token)
        if not payload or payload.get("type") != "access":
            return {"valid": False, "error": "Невалидный токен"}
        
        return {
            "valid": True,
            "user_id": payload.get("sub"),
            "expires_at": payload.get("exp")
        }