from __future__ import annotations

from uuid import UUID, uuid4

from fastapi import Request
from starlette.responses import Response


USER_SESSION_COOKIE = (
    "phishing_analysis_session"
)

USER_SESSION_MAX_AGE_SECONDS = (
    365
    * 24
    * 60
    * 60
)


def is_valid_session_id(
    value: str | None,
) -> bool:

    if not value:
        return False

    try:
        UUID(
            value
        )

    except (
        ValueError,
        TypeError,
        AttributeError,
    ):
        return False

    return True


def resolve_user_session_id(
    request: Request,
) -> tuple[
    str,
    bool,
]:
    """
    Возвращает UUID пользовательской
    browser-session.

    Сначала проверяется request.state,
    затем cookie.
    """

    state_value = getattr(
        request.state,
        "user_session_id",
        None,
    )

    if is_valid_session_id(
        state_value
    ):
        return (
            str(state_value),
            False,
        )

    cookie_value = (
        request.cookies.get(
            USER_SESSION_COOKIE
        )
    )

    if is_valid_session_id(
        cookie_value
    ):
        return (
            str(cookie_value),
            False,
        )

    return (
        str(
            uuid4()
        ),
        True,
    )


def get_existing_user_session_id(
    request: Request,
) -> str | None:

    state_value = getattr(
        request.state,
        "user_session_id",
        None,
    )

    if is_valid_session_id(
        state_value
    ):
        return str(
            state_value
        )

    cookie_value = (
        request.cookies.get(
            USER_SESSION_COOKIE
        )
    )

    if not is_valid_session_id(
        cookie_value
    ):
        return None

    return str(
        cookie_value
    )


def attach_user_session_cookie(
    *,
    response: Response,
    session_id: str,
) -> None:

    response.set_cookie(
        key=(
            USER_SESSION_COOKIE
        ),

        value=session_id,

        max_age=(
            USER_SESSION_MAX_AGE_SECONDS
        ),

        httponly=True,

        samesite="lax",

        secure=False,

        path="/",
    )