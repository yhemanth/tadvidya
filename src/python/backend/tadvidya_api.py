import os
from collections.abc import AsyncIterator, Iterator, Sequence
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Path, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
from psycopg.errors import UniqueViolation
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import BigInteger, String, create_engine, func, select
from sqlalchemy.engine import RowMapping
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker


class Base(DeclarativeBase):
    pass


class Song(Base):
    __tablename__ = "songs"
    __table_args__ = {"schema": "tadvidya"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    title: Mapped[str] = mapped_column(String, unique=True)
    composer: Mapped[str] = mapped_column(String)
    language: Mapped[str] = mapped_column(String)
    raagam: Mapped[str | None] = mapped_column(String)
    taalam: Mapped[str | None] = mapped_column(String)
    lyrics: Mapped[str | None] = mapped_column(String)


class SongSummary(BaseModel):
    id: int
    title: str
    raagam: str
    composer: str


class SongCreate(BaseModel):
    model_config = ConfigDict(strict=True)

    id: int | None = Field(
        default=None,
        ge=-(2**63),
        le=2**63 - 1,
        description="An optional client ID is ignored when PostgreSQL creates the song.",
    )
    title: str
    composer: str
    language: str
    raagam: str | None = None
    taalam: str | None = None
    lyrics: str | None = None

    @field_validator("title", "composer", "language", "raagam", "taalam", "lyrics")
    @classmethod
    def valid_postgres_text(cls, value: str | None) -> str | None:
        if value is not None and "\x00" in value:
            raise ValueError("Text cannot contain a null character")
        return value


class SongDetail(SongCreate):
    id: int


def database_url() -> str:
    url = os.environ.get("TADVIDYA_DATABASE_URL")
    if not url:
        raise RuntimeError("Set TADVIDYA_DATABASE_URL to a PostgreSQL connection URL.")
    return url


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    engine = create_engine(database_url())
    app.state.sessions = sessionmaker(engine)
    try:
        yield
    finally:
        engine.dispose()


def get_session(request: Request) -> Iterator[Session]:
    with request.app.state.sessions() as session:
        yield session


CatalogSession = Annotated[Session, Depends(get_session)]
SongId = Annotated[int, Path(ge=-(2**63), le=2**63 - 1)]

app = FastAPI(
    title="Tadvidya API",
    lifespan=lifespan,
    responses={
        400: {"description": "Invalid request"},
        "4XX": {"description": "Client error"},
    },
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.environ.get("TADVIDYA_WEB_URL", "http://localhost:3000").rstrip("/")],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


@app.exception_handler(RequestValidationError)
async def invalid_request(_request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = [
        {
            "field": (
                "body" if error["type"] == "json_invalid"
                else ".".join(map(str, error["loc"][1:])) or "body"
            ),
            "message": error["msg"],
        }
        for error in exc.errors()
    ]
    return JSONResponse(status_code=400, content={"detail": errors})


def song_summaries(session: Session, query: str | None = None) -> Sequence[RowMapping]:
    statement = select(
        Song.id,
        Song.title,
        func.coalesce(Song.raagam, "Unknown").label("raagam"),
        Song.composer,
    ).order_by(Song.title)

    if query is not None:
        # Preserve the catalog's PostgreSQL LIKE wildcard and escape behavior.
        statement = statement.where(Song.title.like(f"%{query}%"))

    return session.execute(statement).mappings().all()


@app.get("/v1/songs", response_model=list[SongSummary])
def list_songs(session: CatalogSession) -> Sequence[RowMapping]:
    return song_summaries(session)


@app.get("/v1/songs/search", response_model=list[SongSummary])
def search_songs(session: CatalogSession, q: str) -> Sequence[RowMapping]:
    return song_summaries(session, q)


@app.get("/v1/songs/{id}", response_model=SongDetail, response_model_exclude_none=True)
def song_details(id: SongId, session: CatalogSession) -> Song | PlainTextResponse:
    song = session.get(Song, id)
    if song is None:
        return PlainTextResponse(f"No song with ID {id}", status_code=404)
    return song


@app.post(
    "/v1/songs",
    response_model=SongDetail,
    response_model_exclude_none=True,
    responses={
        400: {"description": "Malformed JSON or invalid fields"},
        409: {"description": "A song with this title already exists"},
    },
)
def create_song(payload: SongCreate, session: CatalogSession) -> SongDetail:
    song = Song(**payload.model_dump(exclude={"id"}))
    session.add(song)
    try:
        session.flush()
        created = SongDetail.model_validate(song, from_attributes=True)
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        if (
            isinstance(exc.orig, UniqueViolation)
            and exc.orig.diag.constraint_name == "songs_title_key"
        ):
            raise HTTPException(status_code=409, detail="A song with this title already exists") from exc
        raise

    return created
