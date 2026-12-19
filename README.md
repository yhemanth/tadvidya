# Tadvidya

Tadvidya is a personal project for exploring Carnatic music through a catalog of compositions. It is also a place to learn app development by improving a real product one piece at a time, from how songs are imported and stored to how listeners find and read them.

## What the app does today

The home page lists compositions by title and shows their raagam and composer. Search matches a substring of the title and is currently case-sensitive. Each result links to a detail page with the composition’s raagam, taalam, composer, language, and lyrics. The web app supports browsing and searching. Imports use the API directly.

| Directory | Role |
| --- | --- |
| [`src/web/tadvidya`](src/web/tadvidya) | React 16 and Create React App frontend. [`App.js`](src/web/tadvidya/src/App.js) defines the list and detail pages, and [`song-service.js`](src/web/tadvidya/src/shared/song-service.js) calls the API. |
| [`src/scala/tadvidya`](src/scala/tadvidya) | Scala 2.12 and Play 2.7 JSON API. Slick stores songs in PostgreSQL, and Play evolutions manage the [schema](src/scala/tadvidya/conf/evolutions/tadvidya). |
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

The development setup uses [the frontend on port 3000](http://localhost:3000/), the Play API on port 9000, and PostgreSQL on port 5432. The frontend expects the API at `http://localhost:9000`, and Play allows browser requests from `http://localhost:3000`.

1. Start PostgreSQL with a database and schema both called `tadvidya`. Use an existing local instance or start a dedicated development container. The following example uses PostgreSQL 13 and MD5 authentication for compatibility with the repository’s older JDBC driver.

   ```sh
   docker run -d --name tadvidya-local-postgres \
     -p 127.0.0.1:5432:5432 \
     -e POSTGRES_USER=tadvidya_local \
     -e POSTGRES_PASSWORD=tadvidya_local_dev \
     -e POSTGRES_DB=tadvidya \
     -e POSTGRES_INITDB_ARGS=--auth-host=md5 postgres:13
   docker exec tadvidya-local-postgres psql -U tadvidya_local -d tadvidya \
     -c 'CREATE SCHEMA IF NOT EXISTS tadvidya;'
   ```

   Run the schema command once PostgreSQL is accepting connections. If the container already exists, reuse it with `docker start tadvidya-local-postgres`. Play applies the table migrations on startup.

2. Start the backend with Java 8 and sbt 1.2.8. The legacy Play plugins resolved with a custom sbt repository file containing Maven Central and the sbt plugin archive. Save these lines to a local file, for example `/tmp/tadvidya-sbt-repositories`.

   ```ini
   [repositories]
   local
   maven-central: https://repo.maven.apache.org/maven2/
   sbt-plugins: https://scala.jfrog.io/artifactory/api/download/sbt-plugin-releases/, [organization]/[module]/(scala_[scalaVersion]/)(sbt_[sbtVersion]/)[revision]/[type]s/[artifact](-[classifier]).[ext]
   ```

   From the repository root, run the following with Java 8 selected. The polling watcher avoids the native file watcher’s Apple Silicon compatibility issue.

   ```sh
   cd src/scala/tadvidya
   sbt -Dsbt.repository.config=/tmp/tadvidya-sbt-repositories \
     -Dsbt.override.build.repos=true \
     '-Dslick.dbs.tadvidya.db.properties.url=jdbc:postgresql://127.0.0.1:5432/tadvidya?currentSchema=tadvidya' \
     -Dslick.dbs.tadvidya.db.properties.user=tadvidya_local \
     -Dslick.dbs.tadvidya.db.properties.password=tadvidya_local_dev \
     'set play.sbt.PlayImport.PlayKeys.fileWatchService := play.dev.filewatch.FileWatchService.polling(1000)' \
     'set play.sbt.PlayImport.PlayKeys.playDefaultAddress := "127.0.0.1"' \
     run
   ```

3. In a second terminal, start the frontend from the repository root. On Node 22, skipping install scripts avoids compiling the legacy `fsevents` dependency, and the OpenSSL flag lets the older webpack build run.

   ```sh
   cd src/web/tadvidya
   npm ci --ignore-scripts
   BROWSER=none HOST=localhost NODE_OPTIONS=--openssl-legacy-provider npm start
   ```

A fresh database has an empty catalog. The repository includes three demonstration records in [`mock-song-service.js`](src/web/tadvidya/src/shared/mock-song-service.js). To use them with the live app, POST each full song record without its fixture ID and let PostgreSQL assign the ID. During the local launch, all three were loaded into a dedicated database, and the frontend response and the API’s listing, search, and details were verified. The crawler and parser currently use hard-coded local paths and were outside that verification.

## FastAPI backend preview

The [Python backend](src/python/backend) supports listing, searching, reading, and creating songs. Alembic manages the catalog schema. Start FastAPI on port 9000 for the importer or the browser regression suite, or use port 9001 to run it alongside Scala.

```sh
cd src/python/backend
uv sync --locked
export TADVIDYA_DATABASE_URL='postgresql+psycopg://USER:PASSWORD@127.0.0.1:5432/DATABASE'
```

For a fresh, empty PostgreSQL database, create the catalog schema through Alembic.

```sh
uv run --locked python -B -m alembic upgrade head
```

For a copy of a database initialized by Scala Play, use the checked adoption command first. It compares the existing table, constraints, indexes, and ID sequence with revision `0001_catalog`, then records that revision in `public.alembic_version`. The existing songs and Play migration history are preserved.

```sh
uv run --locked python -B -m adopt_schema
uv run --locked python -B -m alembic upgrade head
```

Once the database is at the latest revision, check the schema against the SQLAlchemy model and start FastAPI.

```sh
uv run --locked python -B -m alembic check
uv run --locked python -B -m uvicorn tadvidya_api:app --host 127.0.0.1 --port 9000
```

Use [the API reference](http://localhost:9000/docs) or request `http://localhost:9000/v1/songs` to try the preview. It accepts browser requests from `http://localhost:3000` by default. Set `TADVIDYA_WEB_URL` if your frontend uses a different origin.

## End-to-end regression tests

Run these tests against the React app, API, and a disposable PostgreSQL database before changing the backend. The Python suite talks to the real API and drives the React app in Chromium. Run the same suite against the replacement API once it is wired up to the frontend.

From the repository root, with the stack running as described above:

```sh
uv venv tests/e2e/.venv
source tests/e2e/.venv/bin/activate
uv pip install -r tests/e2e/requirements.txt
python -m playwright install chromium
python -B -m unittest discover -s tests/e2e -v
```

The suite covers creating songs, reading back their details, title ordering, case-sensitive substring search and wildcard escaping, missing songs, and validation and duplicate responses. In the browser it covers browsing, filtering, opening a song, reading its metadata and lyrics, and returning home. Set `TADVIDYA_API_IMPLEMENTATION=scala` when running against Scala to check its original error responses.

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
