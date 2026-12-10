from fastapi import APIRouter
from app.auth.dependencies import CurrentUser, DB
from app.users import service
from app.users.schemas import ProfileUpdate, RegisterRequest, UserResponse

router = APIRouter(prefix="/api/users", tags=["users"])


@router.post("/register", status_code=201, response_model=UserResponse,
             responses={409: {"description": "Имя уже занято"}})
def register(data: RegisterRequest, db: DB):
    return service.register(db, data.username, data.password)


@router.get("/me", response_model=UserResponse, responses={401: {"description": "Сессия недействительна"}})
def me(user: CurrentUser):
    return user


@router.patch("/me", response_model=UserResponse,
              responses={401: {"description": "Сессия недействительна"}, 409: {"description": "Имя уже занято"}})
def rename(data: ProfileUpdate, user: CurrentUser, db: DB):
    return service.rename(db, user, data.username)
