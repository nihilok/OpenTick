import json
import uuid
from typing import Annotated

import typer
from sqlalchemy import select

from app.db import get_session_factory
from app.models import Household, HouseholdMember, IntegrationConnection, User
from app.security import hash_password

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
