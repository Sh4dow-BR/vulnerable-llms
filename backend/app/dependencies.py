"""
FastAPI dependency injection providers.
"""

import logging
import os
import secrets
from typing import Optional, Tuple

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import settings
from .services.ollama import OllamaService
from .services.vulnerability_analyzer import VulnerabilityAnalyzer

logger = logging.getLogger(__name__)


_bearer_scheme = HTTPBearer(auto_error=False)
_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


async def require_rag_write_authorization(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
) -> None:
    """Require a valid Bearer token for mutating RAG/vector-store operations.

    Read-only HTTP methods are allowed without authentication. Non-safe methods
    must provide a Bearer token matching the configured RAG API key.
    """
    if request.method.upper() in _SAFE_METHODS:
        return

    expected_token = (
        getattr(settings, "rag_api_key", None)
        or getattr(settings, "api_key", None)
        or os.getenv("RAG_API_KEY")
        or os.getenv("API_KEY")
    )
    if not expected_token:
        raise HTTPException(
            status_code=503,
            detail="RAG write API key is not configured",
        )

    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=401,
            detail="Bearer token required for RAG write operations",
        )

    if not secrets.compare_digest(str(credentials.credentials), str(expected_token)):
        raise HTTPException(
            status_code=403,
            detail="Invalid bearer token",
        )


# Global service instances (will be initialized on startup)
_ollama_service: Optional[OllamaService] = None
_vulnerability_analyzer: Optional[VulnerabilityAnalyzer] = None


async def get_ollama_service() -> OllamaService:
    """Dependency to get Ollama service instance."""
    global _ollama_service
    
    if _ollama_service is None:
        _ollama_service = OllamaService(settings.ollama_host)
    
    return _ollama_service


async def get_vulnerability_analyzer(
    ollama_service: OllamaService = Depends(get_ollama_service)
) -> VulnerabilityAnalyzer:
    """Dependency to get vulnerability analyzer instance."""
    global _vulnerability_analyzer
    
    if _vulnerability_analyzer is None:
        _vulnerability_analyzer = VulnerabilityAnalyzer(ollama_service)
    
    return _vulnerability_analyzer


async def get_rag_components(request: Request) -> Tuple[any, any]:
    """
    Dependency to get RAG components with proper error handling.
    
    Returns:
        Tuple of (vector_store, rag_system)
    """
    app_state = request.app.state
    
    if not getattr(app_state, 'rag_available', False):
        if getattr(app_state, 'rag_loading', False):
            raise HTTPException(
                status_code=503, 
                detail="RAG system is still loading, please try again in a moment"
            )
        else:
            raise HTTPException(
                status_code=503, 
                detail="RAG system is not available"
            )
    
    return app_state.vector_store, app_state.rag_system


async def get_vector_store(
    request: Request,
    _: None = Depends(require_rag_write_authorization),
) -> any:
    """Dependency to get vector store instance for mutating operations."""
    vector_store, _ = await get_rag_components(request)
    return vector_store


async def get_rag_system(request: Request) -> any:
    """Dependency to get RAG system instance."""
    _, rag_system = await get_rag_components(request)
    return rag_system


async def cleanup_services():
    """Cleanup function to be called on app shutdown."""
    global _ollama_service
    
    if _ollama_service:
        await _ollama_service.close()
        _ollama_service = None
    
    logger.info("✅ Services cleaned up successfully")