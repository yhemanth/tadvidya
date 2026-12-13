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

## Scala baseline

On 2026-12-13, all four existing regression tests passed against Scala at commit `0325e1a`, React, and an empty PostgreSQL database created for this run. Both Play schema evolutions applied. The test suite populated its own fixtures.

To repeat the run, follow the [local setup](../../README.md#run-it-locally) with a fresh database and a `tadvidya` schema. Change the database name in the Scala JDBC URL to point to that database, then start Scala on port `9000` and React on port `3000`. The command used on the development Mac was:

```sh
PLAYWRIGHT_NODEJS_PATH="$(command -v node)" TADVIDYA_BROWSER_CHANNEL=chrome \
  python -B -m unittest discover -s tests/e2e -v
```

| Probe outside the existing suite | Observed Scala behavior |
| --- | --- |
| Create a fixture using the importer's `Song` and `SongAdderStep` | The POST without a browser `Origin` returned `200`. Empty strings for raagam, taalam, and lyrics persisted as empty strings. An empty raagam appeared as an empty string in the summary. |
| Repeat the same POST | Duplicate title returned `500`. Exactly one record remained. |
| POST incomplete JSON syntax | Returned `400`. |
| POST valid JSON without the required composer | Returned `500`. No song was created. |
| Search titles ending in `100%`, `100X`, `A_B`, and `AXB` | PostgreSQL `LIKE` treated `%` and `_` as wildcards. A backslash before either character matched that character literally. |
| Send a POST preflight from `http://localhost:3000` | Returned `200` and allowed the React origin. |

For the Python parity checks, add coverage for the importer’s empty strings and the existing search wildcard behavior. The Scala `500` responses above are error-handling gaps. The Python API should return `409 Conflict` for a duplicate title and `400 Bad Request` for malformed JSON or a payload with missing or invalid fields. For field errors, identify the affected field and explain the problem, such as “composer is required.” Verify that rejected requests leave the catalog unchanged.

## FastAPI read checkpoint

The [read-only preview](../../README.md#fastapi-read-only-preview) runs on port `9001` alongside Scala on `9000`. On 2026-12-13, both services returned matching list, search, and detail responses against separate PostgreSQL databases containing the same seven rows. Checks covered title order, case sensitivity, wildcard escaping, omitted nulls, preserved empty strings, and the missing-song `404`. Chrome successfully fetched all three endpoints from the React origin. FastAPI also returned `400` for missing or invalid read parameters.

This checkpoint used a copy of the Play-managed schema. Song creation, the Alembic baseline, and the full React regression run against FastAPI are still part of the next implementation steps.

## Resume here

Continue on `migration/python-backend` from the verified read-only implementation in `e1b8b8d`. The project virtual environment at `src/python/backend/.venv` was synced against `uv.lock` and verified locally. Use the [preview setup](../../README.md#fastapi-read-only-preview) to start FastAPI when needed, with `TADVIDYA_DATABASE_URL` pointing at a disposable PostgreSQL database.

1. Implement `POST /v1/songs` in [the FastAPI service](../../src/python/backend/tadvidya_api.py). Use the existing importer payload and PostgreSQL-generated IDs. Return `200` with the created song, preserve optional empty strings, return field-specific `400` responses for invalid input, and return `409` for duplicate titles. Verify that rejected requests leave the catalog unchanged.
2. Run the [existing end-to-end suite](../../tests/e2e/test_catalog.py) against FastAPI on port `9000` so React uses its current API address. Exercise the actual importer and add regression coverage for empty strings, search wildcard escaping, and the new error responses.
3. Build and verify the Alembic baseline against a fresh database and a copy of the Play-managed schema before rehearsing cutover.

## Acceptance criteria

- The same regression suite passes against Scala and FastAPI with real PostgreSQL.
- React can browse, search, and open details against FastAPI, and the importer can create a song with its existing payload.
- A fresh database can be initialized and an existing database can be adopted while preserving song IDs and data.
- The switch and rollback are rehearsed, including reading a Python-created song through Scala.
