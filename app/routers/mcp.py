import json
from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, HTTPException, Request, status
from fastapi.responses import JSONResponse, Response
from sqlalchemy.orm import Session

from app.ai.tools import TOOL_DEFINITIONS, execute_tool
from app.db import get_db
from app.deps import RequestContext, get_ctx
from app.routers.oauth import public_base_url

router = APIRouter(tags=["mcp"])

_SUPPORTED_PROTOCOL_VERSIONS = ("2025-03-26", "2024-11-05")
_DEFAULT_PROTOCOL_VERSION = "2025-03-26"
_SERVER_INFO = {"name": "opentick", "version": "1.1.2"}


def _mcp_tool_list() -> list[dict[str, Any]]:
    return [
        {
            "name": tool.name,
            "description": tool.description,
            "inputSchema": tool.parameters_schema,
        }
        for tool in TOOL_DEFINITIONS
    ]


def _jsonrpc_result(req_id: Any, result: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _jsonrpc_error(req_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def _handle_message(
    db: Session,
    ctx: RequestContext,
    message: Any,
) -> dict[str, Any] | None:
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
        return _jsonrpc_error(None, -32600, "Invalid JSON-RPC request")

    method = message.get("method")
    req_id = message.get("id")
    params = message.get("params") if isinstance(message.get("params"), dict) else {}

    # Notifications carry no id and expect no JSON-RPC response body.
    if "id" not in message:
        return None

    if not isinstance(method, str):
        return _jsonrpc_error(req_id, -32600, "Invalid request method")

    if method == "initialize":
        requested = params.get("protocolVersion")
        version = (
            requested
            if isinstance(requested, str) and requested in _SUPPORTED_PROTOCOL_VERSIONS
            else _DEFAULT_PROTOCOL_VERSION
        )
        return _jsonrpc_result(
            req_id,
            {
                "protocolVersion": version,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": _SERVER_INFO,
            },
        )

    if method == "ping":
        return _jsonrpc_result(req_id, {})

    if method == "tools/list":
        return _jsonrpc_result(req_id, {"tools": _mcp_tool_list()})

    if method == "tools/call":
        tool_name = params.get("name")
        arguments = params.get("arguments")
        if not isinstance(tool_name, str) or not tool_name:
            return _jsonrpc_error(req_id, -32602, "Tool name is required")
        if arguments is None:
            arguments = {}
        if not isinstance(arguments, dict):
            return _jsonrpc_error(req_id, -32602, "Tool arguments must be an object")

        result, _receipt = execute_tool(db, ctx, tool_name, arguments)
        ok = bool(result.get("ok", True))
        if ok:
            db.commit()
        else:
            db.rollback()
        return _jsonrpc_result(
            req_id,
            {
                "content": [{"type": "text", "text": json.dumps(result)}],
                "isError": not ok,
            },
        )

    return _jsonrpc_error(req_id, -32601, f"Method not found: {method}")


def _get_mcp_ctx(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> RequestContext:
    """Authenticate MCP requests and advertise RFC 9728 OAuth metadata on 401."""
    auth_header = request.headers.get("authorization", "")
    scheme, _, raw_token = auth_header.partition(" ")
    if scheme.lower() != "bearer" or not raw_token.strip():
        meta = f"{public_base_url(request)}/.well-known/oauth-protected-resource"
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing bearer token",
            headers={"WWW-Authenticate": f'Bearer resource_metadata="{meta}"'},
        )
    try:
        return get_ctx(db=db, raw_token=raw_token.strip(), x_household_id=None)
    except HTTPException as exc:
        if exc.status_code == status.HTTP_401_UNAUTHORIZED:
            meta = f"{public_base_url(request)}/.well-known/oauth-protected-resource"
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=exc.detail,
                headers={"WWW-Authenticate": f'Bearer resource_metadata="{meta}"'},
            ) from exc
        raise


@router.get("/mcp")
def mcp_get() -> Response:
    return Response(status_code=status.HTTP_405_METHOD_NOT_ALLOWED)


@router.post("/mcp")
def mcp_post(
    payload: Annotated[Any, Body()],
    ctx: Annotated[RequestContext, Depends(_get_mcp_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    if isinstance(payload, list):
        responses = [
            resp for item in payload if (resp := _handle_message(db, ctx, item)) is not None
        ]
        if not responses:
            return Response(status_code=status.HTTP_202_ACCEPTED)
        return JSONResponse(responses)

    resp = _handle_message(db, ctx, payload)
    if resp is None:
        return Response(status_code=status.HTTP_202_ACCEPTED)
    return JSONResponse(resp)
