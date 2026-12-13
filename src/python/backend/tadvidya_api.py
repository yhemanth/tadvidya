import os
from collections.abc import AsyncIterator, Iterator, Sequence
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, Path, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel
from sqlalchemy import BigInteger, String, create_engine, func, select
from sqlalchemy.engine import RowMapping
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


class SongDetail(BaseModel):
    id: int
    title: str
    composer: str
    language: str
    raagam: str | None = None
    taalam: str | None = None
    lyrics: str | None = None


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    database_url = os.environ.get("TADVIDYA_DATABASE_URL")
    if not database_url:
        raise RuntimeError("Set TADVIDYA_DATABASE_URL to a PostgreSQL connection URL.")

    engine = create_engine(database_url)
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

app = FastAPI(title="Tadvidya API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.environ.get("TADVIDYA_WEB_URL", "http://localhost:3000").rstrip("/")],
    allow_methods=["GET"],
)


@app.exception_handler(RequestValidationError)
async def invalid_request(_request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = [
        {"field": ".".join(map(str, error["loc"][1:])), "message": error["msg"]}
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
        # Keep PostgreSQL LIKE wildcards and escaping compatible with Scala.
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
