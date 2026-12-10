from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from app.auth.router import router as auth_router
from app.database import Base, engine
from app.tasks.router import router as tasks_router
from app.users.router import router as users_router


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(engine)
    try:
        yield
    finally:
        engine.dispose()


app = FastAPI(title="TaskBox", version="1.0.0", lifespan=lifespan,
              description="Локальный API персональных задач. Используйте Bearer или Cookie access_token.")


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, error: RequestValidationError):
    # Keep useful diagnostics without echoing passwords or rejected input.
    detail = [{key: entry[key] for key in ("loc", "msg", "type")} for entry in error.errors()]
    return JSONResponse(status_code=422, content={"detail": detail})


@app.get("/api/health", tags=["system"])
def health():
    return {"status": "ok"}


app.include_router(users_router)
app.include_router(auth_router)
app.include_router(tasks_router)
