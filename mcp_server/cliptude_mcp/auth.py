"""TokenVerifier for Streamable HTTP MCP. Validates OAuth tokens and clp_ API keys via REST."""

from __future__ import annotations

import os
from typing import Any

import httpx

from cliptude_mcp.client import django_proxy_headers, resolve_base_url


def _resource_url() -> str:
    return (os.environ.get("MCP_RESOURCE_URL") or "https://mcp.cliptude.com/mcp").rstrip("/")


def directory_resource_url() -> str:
    """The Claude directory profile's resource: the same origin, served under /directory (directory_profile.py)."""
    explicit = (os.environ.get("MCP_DIRECTORY_RESOURCE_URL") or "").strip()
    if explicit:
        return explicit.rstrip("/")
    from urllib.parse import urlparse

    parsed = urlparse(_resource_url())
    return f"{parsed.scheme}://{parsed.netloc}/directory/mcp"


def _issuer_url() -> str:
    return (os.environ.get("OAUTH_ISSUER") or "https://cliptude.com").rstrip("/")


class CliptudeTokenVerifier:
    """Accept django-oauth-toolkit access tokens and hashed clp_ API keys.

    Verification is delegated to GET /api/v1/account so this process never imports Django.
    """

    def __init__(self, base_url: str | None = None, timeout: float = 10.0, resource: str | None = None):
        self.base_url = (base_url or resolve_base_url()).rstrip("/")
        self.timeout = timeout
        self.resource = (resource or "").rstrip("/") or None

    async def verify_token(self, token: str) -> Any:
        token = (token or "").strip()
        if not token:
            return None
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.get(
                    f"{self.base_url}/api/v1/account",
                    headers={
                        "Authorization": f"Bearer {token}",
                        "Accept": "application/json",
                        **django_proxy_headers(self.base_url),
                    },
                )
        except httpx.HTTPError:
            return None
        if resp.status_code != 200:
            return None
        try:
            payload = resp.json()
        except ValueError:
            payload = {}
        email = ""
        if isinstance(payload, dict):
            email = str(payload.get("email") or "")
        try:
            from mcp.server.auth.provider import AccessToken
        except ImportError:  # pragma: no cover - stdio tests without the SDK
            from types import SimpleNamespace

            return SimpleNamespace(
                token=token,
                client_id=email or "cliptude",
                scopes=["jobs"],
                resource=self.resource or _resource_url(),
            )
        return AccessToken(
            token=token,
            client_id=email or "cliptude",
            scopes=["jobs"],
            resource=self.resource or _resource_url(),
        )


def auth_settings(resource: str | None = None):
    from pydantic import AnyHttpUrl
    from mcp.server.auth.settings import AuthSettings

    return AuthSettings(
        issuer_url=AnyHttpUrl(_issuer_url()),
        resource_server_url=AnyHttpUrl(resource or _resource_url()),
        required_scopes=["jobs"],
    )


def protected_resource_metadata(resource: str | None = None) -> dict[str, Any]:
    """RFC 9728 document. Served at both path-inserted and origin-root well-known URLs."""
    return {
        "resource": resource or _resource_url(),
        "authorization_servers": [_issuer_url()],
        "bearer_methods_supported": ["header"],
        "scopes_supported": ["jobs"],
    }


def authorization_server_metadata() -> dict[str, Any]:
    """RFC 8414 document pointing at cliptude.com (not the MCP origin)."""
    issuer = _issuer_url()
    return {
        "issuer": issuer,
        "authorization_endpoint": f"{issuer}/o/authorize/",
        "token_endpoint": f"{issuer}/o/token/",
        "registration_endpoint": f"{issuer}/o/register/",
        "revocation_endpoint": f"{issuer}/o/revoke_token/",
        "response_types_supported": ["code"],
        "grant_types_supported": ["authorization_code", "refresh_token"],
        "code_challenge_methods_supported": ["S256"],
        "token_endpoint_auth_methods_supported": [
            "none",
            "client_secret_post",
            "client_secret_basic",
        ],
        "scopes_supported": ["jobs"],
    }
