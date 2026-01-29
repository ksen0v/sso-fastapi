from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.auth import TokenVerifyRequest, TokenVerifyResponse
from app.services.auth_service import AuthService
from app.core.dependencies import get_db

router = APIRouter()

@router.post("/verify", response_model=TokenVerifyResponse)
async def verify_token(
    token_data: TokenVerifyRequest,
    db: AsyncSession = Depends(get_db)
):
    auth_service = AuthService(db)
    result = await auth_service.verify_access_token(token_data.token)
    
    if result.get("valid"):
        return TokenVerifyResponse(
            valid=True,
            user_id=result.get("user_id")
        )
    else:
        return TokenVerifyResponse(
            valid=False,
            message=result.get("error", "Невалидный токен")
        )