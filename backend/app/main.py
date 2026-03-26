from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.auth import UserCreate, UserRead, UserUpdate, auth_backend, fastapi_users
from app.database import create_db_and_tables
from app.routers.books import router as books_router
from app.routers.jobs import router as jobs_router
from app.routers.reading_list import router as reading_list_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Import models so SQLModel.metadata is populated before create_all
    import app.models  # noqa: F401

    await create_db_and_tables()
    yield


def create_app() -> FastAPI:
    application = FastAPI(
        title="Trove API",
        description="BookTok video → book extraction app",
        version="0.1.0",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://localhost:3000"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # FastAPI Users auth routes
    application.include_router(
        fastapi_users.get_auth_router(auth_backend),
        prefix="/auth/jwt",
        tags=["auth"],
    )
    application.include_router(
        fastapi_users.get_register_router(UserRead, UserCreate),
        prefix="/auth",
        tags=["auth"],
    )
    application.include_router(
        fastapi_users.get_users_router(UserRead, UserUpdate),
        prefix="/users",
        tags=["users"],
    )

    # App routers
    application.include_router(jobs_router)
    application.include_router(books_router)
    application.include_router(reading_list_router)

    @application.get("/healthz", tags=["health"])
    async def healthz():
        return {"status": "ok"}

    return application


app = create_app()
