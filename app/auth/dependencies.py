from typing import Annotated
from fastapi import Depends, Request, Security
from fastapi.security import APIKeyCookie, HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
from app.auth.models import AuthSession
from app.auth.service import resolve_session
from app.database import get_db
from app.errors import unauthorized
from app.users.models import User

COOKIE = "access_token"
bearer_scheme = HTTPBearer(auto_error=False, scheme_name="BearerAuth")
cookie_scheme = APIKeyCookie(name=COOKIE, auto_error=False, scheme_name="CookieAuth")
DB = Annotated[Session, Depends(get_db)]


def current_session(request: Request, db: DB,
                    bearer: Annotated[HTTPAuthorizationCredentials | None, Security(bearer_scheme)],
                    cookie: Annotated[str | None, Security(cookie_scheme)]) -> AuthSession:
    if "authorization" in request.headers:
        if len(request.headers.getlist("authorization")) != 1 or bearer is None:
            raise unauthorized()
        token = bearer.credentials
    else:
        token = cookie
    if not token:
        raise unauthorized()
    return resolve_session(db, token)


CurrentSession = Annotated[AuthSession, Depends(current_session)]


def current_user(record: CurrentSession) -> User:
    return record.user


CurrentUser = Annotated[User, Depends(current_user)]
