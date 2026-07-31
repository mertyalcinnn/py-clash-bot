"""Pure policy for the worker's fixed session safety limits."""

SESSION_DURATION_LIMIT_SECONDS = 60 * 60
SESSION_BATTLE_LIMIT = 10

TIME_LIMIT_REASON = "Session limit reached — 60 minutes elapsed"
BATTLE_LIMIT_REASON = "Session limit reached — 10 completed battles"


def get_session_limit_reason(*, elapsed_seconds: float, completed_battles: int) -> str | None:
    """Return the visible stop reason when either fixed session limit is reached."""
    if elapsed_seconds >= SESSION_DURATION_LIMIT_SECONDS:
        return TIME_LIMIT_REASON
    if completed_battles >= SESSION_BATTLE_LIMIT:
        return BATTLE_LIMIT_REASON
    return None
