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

Preserve the current column names, nullability, unique title constraint, and plus-delimited lyrics format. Keep browser requests from the React origin working. The original Scala repository and Play migrations are available in Git at revision `0a8d361` under `src/scala/tadvidya`.

## Implementation sequence

1. **Record the Scala baseline.** Run the current suite against Scala with a disposable PostgreSQL database. Record the behavior the browser and importer depend on, including any relevant gaps in test coverage.
2. **Build FastAPI alongside Scala on a feature branch.** Implement the read endpoints first, then the create endpoint. Verify that Alembic can initialize a fresh database and compare an existing schema with the baseline before marking that baseline as applied. Keep schema changes out of the cutover.
3. **Verify both implementations.** Run the same suite against each backend with separate disposable databases. Use the API address expected by React when running the browser checks, and exercise the importer’s existing payload against Python. Rehearse the switch with a copy of an existing catalog as well as a freshly initialized database. Verify that an existing song keeps the same ID and that a new song receives a distinct ID.
4. **Switch the service and retain a rollback path.** Back up PostgreSQL before switching. Serve FastAPI at the address already used by React and the importer. Keep Scala runnable through the cutover and confirm during rehearsal that it can read a song created by Python. If a rollback is needed, switch the API address back to Scala and use the same database so songs written after the switch remain available.

## Scala baseline

On 2026-12-13, all four existing regression tests passed against Scala at commit `0325e1a`, React, and an empty PostgreSQL database created for this run. Both Play schema evolutions applied. The test suite populated its own fixtures.

To repeat the Scala baseline, use revision `0325e1a` and its README with an empty PostgreSQL database and a `tadvidya` schema. The command used on the development Mac was:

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

On 2026-12-13, FastAPI ran on port `9001` alongside Scala on `9000`. Both services returned matching list, search, and detail responses against separate PostgreSQL databases containing the same seven rows. Checks covered title order, case sensitivity, wildcard escaping, omitted nulls, preserved empty strings, and the missing-song `404`. Chrome successfully fetched all three endpoints from the React origin. FastAPI also returned `400` for missing or invalid read parameters.

This checkpoint used a copy of the Play-managed schema.

## FastAPI song creation checkpoint

On 2026-12-19, the expanded nine-test regression suite passed against both Scala and FastAPI using separate copies of the Play-managed catalog. Both runs used the React app on port `3000` and the selected API on port `9000`. Revision `0a8d361` retains the test setting for Scala’s legacy error expectations.

FastAPI now creates songs through `POST /v1/songs` with HTTP `200` and PostgreSQL-generated IDs. Field validation and malformed JSON return `400`, and duplicate titles return `409`. The tests confirm that rejected requests leave the catalog intact, optional empty strings round-trip, null optional fields are omitted, PostgreSQL search wildcards are preserved, and the browser can preflight a POST.

The existing importer’s `SongAdderStep` also created and retrieved a fixture through FastAPI. A separate concurrent duplicate check returned one `200` and three `409` responses. All seven original baseline records retained their IDs and contents in both disposable databases.

## Alembic baseline checkpoint

On 2026-12-19, Alembic revision `0001_catalog` initialized an empty PostgreSQL database and was recorded in a separate copy of the Play-managed catalog through the checked adoption command. Both databases passed `alembic check` with no pending schema changes and all nine API and browser regression tests.

Adoption verified the existing columns, constraints, indexes, and owned ID sequence before stamping. All seven original records, their IDs, the sequence state at adoption, and Play’s migration history were preserved. Subsequent song creation generated distinct IDs beyond the highest existing ID. Separate probes with an extra column and an ID sequence behind the existing records were rejected without recording an Alembic revision.

The README describes how to [initialize a fresh database](../../README.md#run-it-locally) or [adopt a Play-managed database](../../README.md#adopt-a-play-managed-database) and check its schema.

## Cutover and rollback rehearsal

On 2026-12-25, the switch and rollback passed on a disposable copy of the seven-song Play-managed catalog. A PostgreSQL backup was restored into the rehearsal database and a separate backup of that copy was taken before switching. The checked Alembic adoption preserved its rows, ID sequence, and Play migration history.

| Service on port 9000 | Post-switch verification |
| --- | --- |
| Scala | Read all seven original songs and passed all nine end-to-end tests. The catalog had 15 songs after the test run. |
| FastAPI | Read all 15 songs from the Scala phase and passed all nine tests. The existing importer created song `27`. |
| Scala after rollback | Read the same 24 songs, including importer song `27` with its ID and contents intact. Scala created song `28` using the existing sequence. |
| FastAPI after switching forward | Read all 25 songs with identical IDs and contents. React displayed both rehearsal songs. PostgreSQL retained the Play and Alembic migration history, and `alembic check` reported no pending changes. |

Each service used the same rehearsal database. Revision `0a8d361` retains the Scala source and rollback instructions for the verified schema baseline.

## FastAPI cutover and Scala retirement

On 2026-12-25, the normal local `tadvidya` database was backed up and adopted at Alembic revision `0001_catalog`. All five existing songs retained their IDs and contents, and the ID sequence and Play migration history were preserved. The API and React now use FastAPI on port `9000` against this catalog. The nine FastAPI regressions ran against the disposable rehearsal database, and read-only API and browser checks verified the normal catalog.

FastAPI is the backend for ongoing development. The Scala service and its test configuration were removed from the active tree. The [README](../../README.md#run-it-locally) documents FastAPI and Alembic, including [adoption for existing Play catalogs](../../README.md#adopt-a-play-managed-database).

## Acceptance criteria

- The same regression suite passes against Scala and FastAPI with real PostgreSQL.
- React can browse, search, and open details against FastAPI, and the importer can create a song with its existing payload.
- A fresh database can be initialized and an existing database can be adopted while preserving song IDs and data.
- The switch and rollback are rehearsed, including reading a Python-created song through Scala.
