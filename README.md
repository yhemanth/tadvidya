# Tadvidya

Tadvidya is a personal project for exploring Carnatic music through a catalog of compositions. It is also a place to learn app development by improving a real product one piece at a time, from how songs are imported and stored to how listeners find and read them.

## What the app does today

The home page lists compositions by title and shows their raagam and composer. Search matches a substring of the title and is currently case-sensitive. Each result links to a detail page with the composition’s raagam, taalam, composer, language, and lyrics. The web app supports browsing and searching. Imports use the API directly.

| Directory | Role |
| --- | --- |
| [`src/web/tadvidya`](src/web/tadvidya) | React 16 and Create React App frontend. [`App.js`](src/web/tadvidya/src/App.js) defines the list and detail pages, and [`song-service.js`](src/web/tadvidya/src/shared/song-service.js) calls the API. |
| [`src/python/backend`](src/python/backend) | FastAPI JSON API with SQLAlchemy and PostgreSQL. Alembic manages the catalog schema. |
| [`src/python`](src/python) | The crawler downloads song pages from Karnatik. The parser uses Beautiful Soup to extract metadata and lyrics, then posts each record to the API. |
| [`crawl_workspace`](crawl_workspace) | Saved Karnatik song index, sampled URLs, and a shell script for generating a sample. |

The importer and the browser share the same API. The browser reads song summaries for the catalog and fetches full records for detail pages.

| Method and path | Behavior |
| --- | --- |
| `GET /v1/songs` | List song summaries sorted by title. |
| `GET /v1/songs/search?q=Rama` | Find titles containing the query text. |
| `GET /v1/songs/{id}` | Fetch one song, including its lyrics when present. |
| `POST /v1/songs` | Add a song from a JSON payload. |

## Run it locally

The development setup uses [React on port 3000](http://localhost:3000/), FastAPI on port 9000, and PostgreSQL on port 5432. The browser and importer use `http://localhost:9000`. FastAPI allows browser requests from `http://localhost:3000` by default. Set `TADVIDYA_WEB_URL` if your frontend uses a different origin.

1. Start PostgreSQL with a database called `tadvidya`. Use an existing instance or start a dedicated development container.

   ```sh
   docker run -d --name tadvidya-local-postgres \
     -p 127.0.0.1:5432:5432 \
     -e POSTGRES_USER=tadvidya_local \
     -e POSTGRES_PASSWORD=tadvidya_local_dev \
     -e POSTGRES_DB=tadvidya postgres:13
   ```

   If the container already exists, reuse it with `docker start tadvidya-local-postgres`.

2. From the repository root, start FastAPI. For a fresh database, Alembic creates the catalog schema. If the database already contains a Play-managed catalog, follow the [adoption steps](#adopt-a-play-managed-database) before upgrading.

   ```sh
   cd src/python/backend
   uv sync --locked
   export TADVIDYA_DATABASE_URL='postgresql+psycopg://tadvidya_local:tadvidya_local_dev@127.0.0.1:5432/tadvidya'
   uv run --locked python -B -m alembic upgrade head
   uv run --locked python -B -m alembic check
   uv run --locked python -B -m uvicorn tadvidya_api:app --host 127.0.0.1 --port 9000
   ```

3. In a second terminal, start React from the repository root. On Node 22, skipping install scripts avoids compiling the legacy `fsevents` dependency, and the OpenSSL flag lets the older webpack build run.

   ```sh
   cd src/web/tadvidya
   npm ci --ignore-scripts
   BROWSER=none HOST=localhost NODE_OPTIONS=--openssl-legacy-provider npm start
   ```

A fresh database has an empty catalog. To add sample songs, POST the full records in [mock-song-service.js](src/web/tadvidya/src/shared/mock-song-service.js) to `/v1/songs` without their fixture IDs. PostgreSQL assigns the IDs. The [FastAPI reference](http://localhost:9000/docs) shows the available requests.

## Adopt a Play-managed database

Back up the existing catalog and rehearse on a copy. To adopt either database, set `TADVIDYA_DATABASE_URL` to its connection URL and run the checked adoption command from `src/python/backend`. It compares the existing table, constraints, indexes, and ID sequence with revision `0001_catalog`, then records that revision in `public.alembic_version`. The existing songs and Play migration history are preserved.

```sh
uv run --locked python -B -m adopt_schema
uv run --locked python -B -m alembic upgrade head
uv run --locked python -B -m alembic check
```

## End-to-end regression tests

Run these tests against the React app, API, and a disposable PostgreSQL database. The suite makes real API requests and drives the React app in Chromium.

From the repository root, with the stack running as described above:

```sh
uv venv tests/e2e/.venv
source tests/e2e/.venv/bin/activate
uv pip install -r tests/e2e/requirements.txt
python -m playwright install chromium
python -B -m unittest discover -s tests/e2e -v
```

The suite covers creating songs, reading back their details, title ordering, case-sensitive substring search and wildcard escaping, missing songs, and validation and duplicate responses. In the browser it covers browsing, filtering, opening a song, reading its metadata and lyrics, and returning home.

Each run creates uniquely named songs through the API. They remain in the database because the catalog has no delete endpoint. Use `TADVIDYA_WEB_URL` and `TADVIDYA_API_URL` to point the tests at a different instance. Point React at that API and allow the frontend origin in the API’s CORS settings.

On older macOS versions where the bundled Playwright runtime fails to start, use the Node 22 runtime from the frontend setup and an installed Google Chrome browser. This is the command used to verify the suite on the development Mac.

```sh
PLAYWRIGHT_NODEJS_PATH="$(command -v node)" TADVIDYA_BROWSER_CHANNEL=chrome \
  python -B -m unittest discover -s tests/e2e -v
```

## What this app can teach

- **Make setup repeatable.** Launching the app required coordinating the browser, API, and database, plus working around two legacy build tools. A repeatable way to start the stack and load sample data would make day-to-day changes easier to test.
- **Model compositions around the music.** The current schema stores composer, raagam, and taalam as text and requires a unique title. Titles and transliterations are worth examining before they become assumptions in search or import. Lyrics are stored as a plus-delimited string, and the detail view assumes lyrics exist even though the database allows them to be missing.
- **Design for the whole request.** The list and details currently render blank while waiting for data. The app is a place to practice showing loading, empty, and error states, and to make search behavior explicit. The existing router tests use a mock repository, while the React test checks that the app mounts. The three-song catalog gives us a small dataset for testing the full list, search, and detail flow against PostgreSQL.
