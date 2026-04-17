"""
API Key Authentication

Xác thực request bằng X-API-Key header.
Key được set qua environment variable AGENT_API_KEY.
"""
from fastapi import Header, HTTPException, Security
from fastapi.security.api_key import APIKeyHeader

from app.config import settings

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def verify_api_key(api_key: str = Security(api_key_header)) -> str:
    """
    Dependency: kiểm tra X-API-Key header.
    Raise 401 nếu key không hợp lệ hoặc thiếu.
    Returns: api_key nếu hợp lệ.
    """
    if not api_key or api_key != settings.agent_api_key:
        raise HTTPException(
            status_code=401,
            detail="Invalid or missing API key. Include header: X-API-Key: <key>",
            headers={"WWW-Authenticate": "ApiKey"},
        )
    return api_key
