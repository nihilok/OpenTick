import json
import os
import uuid
from pathlib import Path
from typing import Annotated

import typer
from sqlalchemy import select

from app.adapters.gcal_auth import DEFAULT_GCAL_TOKEN_PATH, interactive_gcal_auth
from app.adapters.ms_todo_auth import DEFAULT_MS_TODO_TOKEN_PATH, interactive_ms_todo_auth
from app.adapters.skylight import _parse_secret
from app.adapters.skylight_auth import DEFAULT_TOKEN_PATH, interactive_mfa_login
from app.db import get_session_factory
from app.models import Household, HouseholdMember, IntegrationConnection, User
from app.security import generate_encryption_key, hash_password

cli = typer.Typer(name="opentick", help="OpenTick household admin CLI.")


@cli.command("create-household")
def create_household(
    name: Annotated[str, typer.Option("--name", help="Household display name")],
    timezone: Annotated[str, typer.Option("--timezone", help="IANA timezone")] = "Europe/London",
) -> None:
    """Create a household row and print its UUID."""
    factory = get_session_factory()
    with factory() as db:
        household = Household(name=name, timezone=timezone)
        db.add(household)
        db.commit()
        typer.echo(str(household.id))


@cli.command("create-user")
def create_user(
    email: Annotated[str, typer.Option("--email", help="User email address")],
    display_name: Annotated[str, typer.Option("--display-name", help="User display name")],
    household_id: Annotated[str, typer.Option("--household-id", help="Target household UUID")],
    password: Annotated[
        str,
        typer.Option("--password", prompt=True, hide_input=True, confirmation_prompt=False),
    ],
    role: Annotated[str, typer.Option("--role", help="owner or member")] = "member",
) -> None:
    """Create a user with Argon2id password hash and attach to a household."""
    if role not in {"owner", "member"}:
        raise typer.BadParameter("role must be 'owner' or 'member'")

    hh_uuid = uuid.UUID(household_id)
    factory = get_session_factory()
    with factory() as db:
        household = db.get(Household, hh_uuid)
        if household is None:
            typer.echo(f"Household not found: {hh_uuid}", err=True)
            raise typer.Exit(code=1)

        existing = db.execute(select(User).where(User.email == email.lower())).scalar_one_or_none()
        if existing is not None:
            typer.echo(f"User already exists: {email.lower()}", err=True)
            raise typer.Exit(code=1)

        user = User(
            email=email.lower(),
            display_name=display_name,
            password_hash=hash_password(password),
        )
        db.add(user)
        db.flush()

        db.add(HouseholdMember(household_id=hh_uuid, user_id=user.id, role=role))
        db.commit()
        typer.echo(str(user.id))


@cli.command("seed-integration")
def seed_integration(
    household_id: Annotated[str, typer.Option("--household-id", help="Target household UUID")],
    provider: Annotated[str, typer.Option("--provider", help="skylight or google_calendar")],
    secret_ref: Annotated[str, typer.Option("--secret-ref", help="Env key or secret reference")],
    config_json: Annotated[str, typer.Option("--config-json", help="Provider JSON config")] = "{}",
    enabled: Annotated[bool, typer.Option("--enabled/--disabled")] = True,
) -> None:
    """Create or update an integration_connections row for a household."""
    if provider not in {"skylight", "google_calendar"}:
        raise typer.BadParameter("provider must be 'skylight' or 'google_calendar'")

    parsed_config = json.loads(config_json)
    if not isinstance(parsed_config, dict):
        raise typer.BadParameter("config-json must be a JSON object")

    hh_uuid = uuid.UUID(household_id)
    factory = get_session_factory()
    with factory() as db:
        existing = db.execute(
            select(IntegrationConnection).where(
                IntegrationConnection.household_id == hh_uuid,
                IntegrationConnection.provider == provider,
            )
        ).scalar_one_or_none()
        if existing is not None:
            existing.secret_ref = secret_ref
            existing.config_json = parsed_config
            existing.enabled = enabled
            existing.auth_state = "ok" if enabled else "disabled"
            db.commit()
            typer.echo(str(existing.id))
            return

        connection = IntegrationConnection(
            household_id=hh_uuid,
            provider=provider,
            secret_ref=secret_ref,
            config_json=parsed_config,
            enabled=enabled,
            auth_state="ok" if enabled else "disabled",
        )
        db.add(connection)
        db.commit()
        typer.echo(str(connection.id))


@cli.command("skylight-auth")
def skylight_auth(
    secret_ref: Annotated[str, typer.Option("--secret-ref")] = "SKYLIGHT_HOME_SECRET",
    token_path: Annotated[Path, typer.Option("--token-path")] = DEFAULT_TOKEN_PATH,
) -> None:
    """Complete Skylight OAuth2 + email MFA login once and persist tokens."""
    raw = os.environ.get(secret_ref, "")
    if not raw:
        typer.echo(f"Environment variable '{secret_ref}' is empty or not set.", err=True)
        raise typer.Exit(code=1)
    email, password = _parse_secret(raw)
    saved = interactive_mfa_login(
        email,
        password,
        token_path=token_path,
        prompt_code=lambda msg: str(typer.prompt(msg)),
    )
    typer.echo(f"Saved Skylight OAuth tokens to {saved}")


@cli.command("gcal-auth")
def gcal_auth(
    token_path: Annotated[Path, typer.Option("--token-path")] = DEFAULT_GCAL_TOKEN_PATH,
) -> None:
    """Complete Google Calendar OAuth2 PKCE login once and persist tokens."""
    client_id = os.environ.get("GCAL_CLIENT_ID", "")
    client_secret = os.environ.get("GCAL_CLIENT_SECRET", "")
    if not client_id or not client_secret:
        typer.echo("GCAL_CLIENT_ID and GCAL_CLIENT_SECRET must be set in .env", err=True)
        raise typer.Exit(code=1)
    saved = interactive_gcal_auth(
        client_id,
        client_secret,
        token_path=token_path,
        show_message=typer.echo,
        prompt_input=lambda msg: str(typer.prompt(msg)),
    )
    typer.echo(f"Saved Google Calendar OAuth tokens to {saved}")


@cli.command("gtasks-auth")
def gtasks_auth(
    token_path: Annotated[Path, typer.Option("--token-path")] = DEFAULT_GCAL_TOKEN_PATH,
) -> None:
    """Complete Google OAuth2 PKCE login (Calendar + Tasks scopes) and persist tokens."""
    client_id = os.environ.get("GCAL_CLIENT_ID", "")
    client_secret = os.environ.get("GCAL_CLIENT_SECRET", "")
    if not client_id or not client_secret:
        typer.echo("GCAL_CLIENT_ID and GCAL_CLIENT_SECRET must be set in .env", err=True)
        raise typer.Exit(code=1)
    saved = interactive_gcal_auth(
        client_id,
        client_secret,
        token_path=token_path,
        show_message=typer.echo,
        prompt_input=lambda msg: str(typer.prompt(msg)),
    )
    typer.echo(f"Saved Google Calendar + Tasks OAuth tokens to {saved}")


@cli.command("ms-todo-auth")
def ms_todo_auth(
    token_path: Annotated[Path, typer.Option("--token-path")] = DEFAULT_MS_TODO_TOKEN_PATH,
) -> None:
    """Complete Microsoft To Do (Graph API) OAuth2 PKCE login and persist tokens."""
    client_id = os.environ.get("MS_TODO_CLIENT_ID", "")
    client_secret = os.environ.get("MS_TODO_CLIENT_SECRET", "")
    tenant = os.environ.get("MS_TODO_TENANT", "common") or "common"
    if not client_id:
        typer.echo("MS_TODO_CLIENT_ID must be set in .env", err=True)
        raise typer.Exit(code=1)
    saved = interactive_ms_todo_auth(
        client_id,
        client_secret=client_secret,
        tenant=tenant,
        token_path=token_path,
        show_message=typer.echo,
        prompt_input=lambda msg: str(typer.prompt(msg)),
    )
    typer.echo(f"Saved Microsoft To Do OAuth tokens to {saved}")


@cli.command("generate-key")
def generate_key() -> None:
    """Generate a Fernet encryption key for OPENTICK_ENCRYPTION_KEY."""
    typer.echo(generate_encryption_key())
