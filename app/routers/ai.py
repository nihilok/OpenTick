import datetime as dt
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.agent import run_capture_agent
from app.ai.anthropic import AnthropicProvider
from app.ai.gemini import GeminiProvider
from app.ai.openai import OpenAIProvider
from app.ai.providers import (
    DEFAULT_MODELS,
    SUPPORTED_PROVIDERS,
    AgentMessage,
    AIProvider,
    AIProviderError,
)
from app.config import get_settings
from app.db import get_db
from app.deps import RequestContext, get_ctx
from app.models import UserAISettings
from app.schemas import (
    AICaptureRequest,
    AICaptureResponse,
    AIProviderName,
    AISettingResponse,
    AISettingsListResponse,
    AISettingTestResponse,
    AISettingUpsert,
)
from app.security import (
    EncryptionConfigError,
    decrypt_secret,
    encrypt_secret,
    mask_secret_hint,
)

router = APIRouter(prefix="/ai", tags=["ai"])


def get_ai_provider(provider_name: AIProviderName) -> AIProvider:
    if provider_name == "gemini":
        return GeminiProvider()
    if provider_name == "anthropic":
        return AnthropicProvider()
    if provider_name == "openai":
        return OpenAIProvider()
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=f"Unsupported provider '{provider_name}'.",
    )


def _find_effective_setting(
    db: Session,
    ctx: RequestContext,
    provider: AIProviderName,
) -> tuple[UserAISettings | None, bool]:
    own = db.execute(
        select(UserAISettings).where(
            UserAISettings.household_id == ctx.household_id,
            UserAISettings.user_id == ctx.user_id,
            UserAISettings.provider == provider,
        )
    ).scalar_one_or_none()
    if own is not None:
        return own, False

    shared = db.execute(
        select(UserAISettings).where(
            UserAISettings.household_id == ctx.household_id,
            UserAISettings.provider == provider,
            UserAISettings.share_with_household.is_(True),
            UserAISettings.enabled.is_(True),
        )
    ).scalar_one_or_none()
    if shared is not None:
        return shared, True
    return None, False


def _to_setting_response(
    provider: AIProviderName,
    row: UserAISettings | None,
    is_shared: bool,
) -> AISettingResponse:
    default_model = DEFAULT_MODELS[provider]
    if row is None:
        return AISettingResponse(
            provider=provider,
            model="",
            default_model=default_model,
            has_api_key=False,
            api_key_hint="",
            share_with_household=False,
            is_shared_from_household=False,
            enabled=False,
        )
    return AISettingResponse(
        provider=provider,
        model=row.model,
        default_model=default_model,
        has_api_key=bool(row.api_key_encrypted),
        api_key_hint=row.api_key_hint,
        share_with_household=row.share_with_household,
        is_shared_from_household=is_shared,
        enabled=row.enabled,
    )


@router.get("/settings", response_model=AISettingsListResponse)
def list_ai_settings(
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> AISettingsListResponse:
    settings = get_settings()
    providers: list[AISettingResponse] = []
    for provider in SUPPORTED_PROVIDERS:
        row, is_shared = _find_effective_setting(db, ctx, provider)
        providers.append(_to_setting_response(provider, row, is_shared))
    return AISettingsListResponse(
        encryption_configured=bool(settings.opentick_encryption_key.strip()),
        providers=providers,
    )


@router.put("/settings/{provider}", response_model=AISettingResponse)
def upsert_ai_setting(
    provider: AIProviderName,
    payload: AISettingUpsert,
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> AISettingResponse:
    settings = get_settings()
    if payload.share_with_household and ctx.role != "owner":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only household owners can share an API key with the household.",
        )

    existing = db.execute(
        select(UserAISettings).where(
            UserAISettings.household_id == ctx.household_id,
            UserAISettings.user_id == ctx.user_id,
            UserAISettings.provider == provider,
        )
    ).scalar_one_or_none()

    if existing is None:
        if not payload.api_key:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="api_key is required when configuring a provider for the first time.",
            )
        try:
            encrypted = encrypt_secret(payload.api_key.strip(), settings.opentick_encryption_key)
        except EncryptionConfigError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(exc),
            ) from exc

        row = UserAISettings(
            household_id=ctx.household_id,
            user_id=ctx.user_id,
            provider=provider,
            model=(payload.model or "").strip(),
            api_key_encrypted=encrypted,
            api_key_hint=mask_secret_hint(payload.api_key),
            share_with_household=bool(payload.share_with_household)
            if ctx.role == "owner"
            else False,
            enabled=True if payload.enabled is None else payload.enabled,
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        return _to_setting_response(provider, row, False)

    if payload.api_key is not None:
        try:
            existing.api_key_encrypted = encrypt_secret(
                payload.api_key.strip(), settings.opentick_encryption_key
            )
        except EncryptionConfigError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(exc),
            ) from exc
        existing.api_key_hint = mask_secret_hint(payload.api_key)
    if payload.model is not None:
        existing.model = payload.model.strip()
    if payload.share_with_household is not None and ctx.role == "owner":
        existing.share_with_household = payload.share_with_household
    if payload.enabled is not None:
        existing.enabled = payload.enabled
    existing.updated_at = dt.datetime.now(dt.UTC)

    db.commit()
    db.refresh(existing)
    return _to_setting_response(provider, existing, False)


@router.delete("/settings/{provider}", status_code=status.HTTP_204_NO_CONTENT)
def delete_ai_setting(
    provider: AIProviderName,
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    existing = db.execute(
        select(UserAISettings).where(
            UserAISettings.household_id == ctx.household_id,
            UserAISettings.user_id == ctx.user_id,
            UserAISettings.provider == provider,
        )
    ).scalar_one_or_none()
    if existing is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="AI setting not found")
    db.delete(existing)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _resolve_active_provider_and_key(
    db: Session,
    ctx: RequestContext,
    requested_provider: AIProviderName | None,
) -> tuple[AIProviderName, UserAISettings, str]:
    settings = get_settings()
    candidates: tuple[AIProviderName, ...] = (
        (requested_provider,) if requested_provider is not None else SUPPORTED_PROVIDERS
    )
    chosen_provider: AIProviderName | None = None
    chosen_row: UserAISettings | None = None

    for candidate in candidates:
        row, _ = _find_effective_setting(db, ctx, candidate)
        if row is not None and row.enabled:
            chosen_provider = candidate
            chosen_row = row
            break

    if chosen_provider is None or chosen_row is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No AI provider is configured. Add an API key in Settings.",
        )

    try:
        api_key = decrypt_secret(chosen_row.api_key_encrypted, settings.opentick_encryption_key)
    except EncryptionConfigError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    return chosen_provider, chosen_row, api_key


@router.post("/settings/{provider}/test", response_model=AISettingTestResponse)
def test_ai_setting(
    provider: AIProviderName,
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> AISettingTestResponse:
    chosen_provider, row, api_key = _resolve_active_provider_and_key(db, ctx, provider)
    adapter = get_ai_provider(chosen_provider)
    model = row.model or adapter.default_model
    try:
        adapter.generate(
            system_prompt="Reply with the single word OK.",
            messages=[AgentMessage(role="user", text="ping")],
            tools=[],
            api_key=api_key,
            model=model,
            timeout_s=12.0,
        )
    except AIProviderError as exc:
        return AISettingTestResponse(
            ok=False,
            provider=chosen_provider,
            model=model,
            message=str(exc),
        )
    return AISettingTestResponse(
        ok=True,
        provider=chosen_provider,
        model=model,
        message=f"Connected to {chosen_provider} ({model}).",
    )


@router.post("/capture", response_model=AICaptureResponse)
def ai_capture(
    payload: AICaptureRequest,
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> AICaptureResponse:
    chosen_provider, row, api_key = _resolve_active_provider_and_key(db, ctx, payload.provider)
    adapter = get_ai_provider(chosen_provider)
    model = row.model or adapter.default_model
    try:
        reply, actions, needs_clarification = run_capture_agent(
            db=db,
            ctx=ctx,
            provider=adapter,
            api_key=api_key,
            model=model,
            text=payload.text.strip(),
            history=payload.history,
        )
    except AIProviderError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

    return AICaptureResponse(
        provider=chosen_provider,
        model=model,
        reply=reply,
        actions=actions,
        needs_clarification=needs_clarification,
    )
