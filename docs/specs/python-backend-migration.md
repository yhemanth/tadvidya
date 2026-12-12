# Python backend migration

## Goal

Replace the Scala Play service with a Python service that can take over the existing catalog. React and the Python importer should continue to use the same API address, and existing songs should retain their IDs and remain readable in PostgreSQL.

This migration is about backend compatibility. Phrase-by-phrase meaning, publication visibility, editorial tooling, and changes to search belong in follow-up specs informed by the [product vision](../product/vision.md).

## Proposed stack

| Layer | Choice |
| --- | --- |
| HTTP API | FastAPI, Pydantic request and response models, and Uvicorn |
| Database access | Synchronous SQLAlchemy with Psycopg 3 |
| Database | PostgreSQL using the existing `tadvidya.songs` schema |
| Schema changes | Alembic with a baseline that matches the current schema |
| Acceptance tests | The [existing Python and Playwright suite](../../tests/e2e/test_catalog.py) |

FastAPI fits the existing React app and its small JSON API. Typed models and generated OpenAPI documentation make the request and response contract visible during the migration. Start with synchronous route handlers and one database session per request so transaction behavior is easy to follow. Django with Django REST Framework is a viable choice if a built-in editorial admin becomes part of the scope. [FastAPI features](https://fastapi.tiangolo.com/features/) · [FastAPI concurrency](https://fastapi.tiangolo.com/async/) · [Django admin](https://docs.djangoproject.com/en/5.2/ref/contrib/admin/) · [SQLAlchemy’s Psycopg support](https://docs.sqlalchemy.org/en/20/dialects/postgresql.html#psycopg) · [Alembic](https://alembic.sqlalchemy.org/en/latest/tutorial.html)

## Compatibility target

| Endpoint | Behavior to preserve |
| --- | --- |
| `GET /v1/songs` | List summaries sorted by title, using `Unknown` when raagam is missing. |
| `GET /v1/songs/search?q=…` | Find titles by case-sensitive substring, sort matches by title, and return an empty list when nothing matches. |
| `GET /v1/songs/{id}` | Return full song details, omit absent optional fields, and return `404` for a missing song. |
| `POST /v1/songs` | Accept the importer’s existing JSON payload, generate the ID in PostgreSQL, and return the created record with HTTP `200`. |

Preserve the current column names, nullability, unique title constraint, and plus-delimited lyrics format. Keep browser requests from the React origin working. Check Scala’s behavior on duplicate titles and malformed requests before deciding which error responses should carry forward. [Scala repository](../../src/scala/tadvidya/app/v1/songs/models/SongRepository.scala) · [Play database migrations](../../src/scala/tadvidya/conf/evolutions/tadvidya)

## Implementation sequence

1. **Record the Scala baseline.** Run the current suite against Scala with a disposable PostgreSQL database. Record the behavior the browser and importer depend on, including any relevant gaps in test coverage.
2. **Build FastAPI alongside Scala on a feature branch.** Implement the read endpoints first, then the create endpoint. Verify that Alembic can initialize a fresh database and compare an existing schema with the baseline before marking that baseline as applied. Keep schema changes out of the cutover.
3. **Verify both implementations.** Run the same suite against each backend with separate disposable databases. Use the API address expected by React when running the browser checks, and exercise the importer’s existing payload against Python. Rehearse the switch with a copy of an existing catalog as well as a freshly initialized database. Verify that an existing song keeps the same ID and that a new song receives a distinct ID.
4. **Switch the service and retain a rollback path.** Back up PostgreSQL before switching. Serve FastAPI at the address already used by React and the importer. Keep Scala runnable through the cutover and confirm during rehearsal that it can read a song created by Python. If a rollback is needed, switch the API address back to Scala and use the same database so songs written after the switch remain available.

## Acceptance criteria

- The same regression suite passes against Scala and FastAPI with real PostgreSQL.
- React can browse, search, and open details against FastAPI, and the importer can create a song with its existing payload.
- A fresh database can be initialized and an existing database can be adopted while preserving song IDs and data.
- The switch and rollback are rehearsed, including reading a Python-created song through Scala.
