import datetime as dt

from sqlalchemy.orm import Session

from app.ai.providers import AgentMessage, AIProvider
from app.ai.tools import (
    TOOL_DEFINITIONS,
    _household_members,
    _household_timezone,
    _visible_lists,
    _visible_trackers,
    execute_tool,
)
from app.deps import RequestContext
from app.models import Household, User
from app.schemas import AIActionReceipt, AICaptureMessage

MAX_AGENT_ITERATIONS = 4


def build_system_prompt(db: Session, ctx: RequestContext) -> str:
    hh = db.get(Household, ctx.household_id)
    user = db.get(User, ctx.user_id)
    tz = _household_timezone(db, ctx.household_id)
    now_local = dt.datetime.now(tz)
    tz_label = hh.timezone if hh is not None else "UTC"
    user_name = user.display_name if user is not None else "User"

    lists = _visible_lists(db, ctx)
    trackers = _visible_trackers(db, ctx)
    members = _household_members(db, ctx)

    lists_line = ", ".join(item.name for item in lists) if lists else "(none)"
    trackers_line = ", ".join(f"{t.name} ({t.unit})" for t in trackers) if trackers else "(none)"
    members_line = ", ".join(name for _, name in members) if members else user_name

    return (
        "You are OpenTick's concise voice-capture assistant.\n"
        f"Current local time: {now_local.strftime('%A %Y-%m-%d %H:%M')} ({tz_label}).\n"
        f"Current user: {user_name}.\n"
        f"Visible lists: {lists_line}.\n"
        f"Visible time trackers: {trackers_line}.\n"
        f"Household members: {members_line}.\n\n"
        "Rules:\n"
        "- Execute the requested action(s) immediately with tools when unambiguous.\n"
        "- Resolve relative dates (today, tomorrow, next Friday) from the current local time.\n"
        "- For habit reminders described vaguely (morning/afternoon/evening), pick sensible "
        "HH:MM defaults (e.g. morning='09:00', afternoon='14:00', evening='20:00').\n"
        "- If a requested tracker does not exist or is ambiguous, ask a brief clarifying question "
        "naming the available trackers instead of inventing one.\n"
        "- You can also answer status questions using list_today_tasks, get_habit_streaks, "
        "and get_time_summary.\n"
        "- Never claim an action succeeded unless its tool returned ok=true.\n"
        "- Keep your final reply concise (1-2 short sentences) confirming what was done, "
        "summarizing queried data, or asking for clarification."
    )


def run_capture_agent(
    *,
    db: Session,
    ctx: RequestContext,
    provider: AIProvider,
    api_key: str,
    model: str | None,
    text: str,
    history: list[AICaptureMessage] | None = None,
) -> tuple[str, list[AIActionReceipt], bool]:
    system_prompt = build_system_prompt(db, ctx)
    messages: list[AgentMessage] = []
    if history:
        for item in history[-6:]:
            messages.append(AgentMessage(role=item.role, text=item.text))
    messages.append(AgentMessage(role="user", text=text))

    receipts: list[AIActionReceipt] = []
    final_reply = ""

    for _ in range(MAX_AGENT_ITERATIONS):
        response = provider.generate(
            system_prompt=system_prompt,
            messages=messages,
            tools=TOOL_DEFINITIONS,
            api_key=api_key,
            model=model,
        )
        if not response.tool_calls:
            final_reply = response.text
            break

        messages.append(
            AgentMessage(
                role="assistant",
                text=response.text,
                tool_calls=response.tool_calls,
            )
        )

        for call in response.tool_calls:
            result, receipt = execute_tool(db, ctx, call.name, call.arguments)
            if receipt is not None:
                receipts.append(receipt)
            messages.append(
                AgentMessage(
                    role="tool",
                    tool_call_id=call.id,
                    tool_name=call.name,
                    tool_result=result,
                )
            )

    if not final_reply:
        if receipts:
            final_reply = "Done: " + "; ".join(r.summary for r in receipts)
        else:
            final_reply = "I could not complete that request. Please try rephrasing."

    needs_clarification = not receipts and "?" in final_reply
    return final_reply, receipts, needs_clarification
