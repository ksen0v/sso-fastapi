from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from datetime import datetime, timedelta
from typing import Optional
from uuid import UUID

from app.models.token import RefreshToken
from app.config import settings

async def create_refresh_token(db: AsyncSession, user_id: UUID, token: str) -> RefreshToken:
    expires_at = datetime.utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    
    db_token = RefreshToken(
        user_id=user_id,
        token=token,
        expires_at=expires_at
    )
    
    db.add(db_token)
    await db.commit()
    await db.refresh(db_token)
    
    return db_token

async def get_refresh_token(db: AsyncSession, token: str) -> Optional[RefreshToken]:
    result = await db.execute(select(RefreshToken).where(RefreshToken.token == token))
    return result.scalar_one_or_none()

async def revoke_refresh_token(db: AsyncSession, token: str) -> bool:
    stmt = update(RefreshToken).where(RefreshToken.token == token).values(is_revoked=True)
    result = await db.execute(stmt)
    await db.commit()
    return result.rowcount > 0