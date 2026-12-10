from fastapi import APIRouter, Request, Response
from app.auth import service
from app.auth.dependencies import COOKIE, CurrentSession, DB
from app.auth.schemas import LoginRequest, TokenResponse

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse, responses={401: {"description": "Неверные учётные данные"}})
def login(data: LoginRequest, request: Request, response: Response, db: DB):
    token = service.login(db, data.username, data.password)
    response.set_cookie(COOKIE, token, max_age=service.SESSION_TTL, httponly=True,
                        secure=request.url.scheme == "https", samesite="lax", path="/")
    response.headers["Cache-Control"] = "no-store"
    return TokenResponse(access_token=token, expires_in=service.SESSION_TTL)


@router.post("/logout", status_code=204, responses={401: {"description": "Сессия недействительна"}})
def logout(record: CurrentSession, request: Request, db: DB):
    service.logout(db, record)
    response = Response(status_code=204)
    response.delete_cookie(COOKIE, httponly=True, secure=request.url.scheme == "https",
                           path="/", samesite="lax")
    return response
