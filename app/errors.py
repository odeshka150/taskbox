from fastapi import HTTPException


def unauthorized(message: str = "Требуется действующая сессия") -> HTTPException:
    return HTTPException(401, message, headers={"WWW-Authenticate": "Bearer"})
