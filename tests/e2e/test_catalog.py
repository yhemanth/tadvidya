import os
import unittest
from urllib.parse import urlencode
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright


FRONTEND_URL = os.environ.get("TADVIDYA_WEB_URL", "http://localhost:3000").rstrip("/")
API_URL = os.environ.get("TADVIDYA_API_URL", "http://localhost:9000").rstrip("/")
SONGS_PATH = "/v1/songs"


def ok_json(response):
    if response.status != 200:
        raise AssertionError(
            f"{response.url} returned HTTP {response.status}: {response.text()[:500]}"
        )
    return response.json()


class CatalogRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        playwright = sync_playwright().start()
        cls.addClassCleanup(playwright.stop)
        cls.chromium = playwright.chromium

        cls.api = playwright.request.new_context(
            base_url=API_URL,
            extra_http_headers={"Origin": FRONTEND_URL},
            timeout=10_000,
        )
        cls.addClassCleanup(cls.api.dispose)
        cls.importer_api = playwright.request.new_context(base_url=API_URL, timeout=10_000)
        cls.addClassCleanup(cls.importer_api.dispose)

        cls.marker = f"Tadvidya E2E {uuid4().hex}"
        cls.full_song = {
            "title": f"{cls.marker} Zulu",
            "composer": f"{cls.marker} & Co",
            "language": "Sanskrit",
            "raagam": f"Hamsadhwani {cls.marker[-8:]}",
            "taalam": "Aadi",
            "lyrics": "First regression lyric+Second regression lyric",
        }
        cls.minimal_song = {
            "title": f"{cls.marker} Alpha",
            "composer": cls.full_song["composer"],
            "language": "Telugu",
        }
        # Insert in reverse title order so ordering by insertion can't pass.
        cls.created_full = ok_json(cls.api.post(SONGS_PATH, data=cls.full_song))
        cls.created_minimal = ok_json(cls.api.post(SONGS_PATH, data=cls.minimal_song))

    def expected_summaries(self):
        return [
            {
                "id": self.created_minimal["id"],
                "title": self.minimal_song["title"],
                "raagam": "Unknown",
                "composer": self.minimal_song["composer"],
            },
            {
                "id": self.created_full["id"],
                "title": self.full_song["title"],
                "raagam": self.full_song["raagam"],
                "composer": self.full_song["composer"],
            },
        ]

    def test_api_creates_songs_and_reads_back_persisted_details(self):
        for payload, created in (
            (self.full_song, self.created_full),
            (self.minimal_song, self.created_minimal),
        ):
            with self.subTest(title=payload["title"]):
                song_id = created["id"]
                self.assertIs(type(song_id), int)
                self.assertGreater(song_id, 0)
                self.assertEqual(created, {"id": song_id, **payload})
                response = self.api.get(f"{SONGS_PATH}/{song_id}")
                self.assertEqual(ok_json(response), created)
        self.assertNotEqual(self.created_full["id"], self.created_minimal["id"])

    def test_api_generates_id_and_omits_explicit_null_fields(self):
        payload = {
            "title": f"Null fields {uuid4().hex}",
            "composer": "Regression Composer",
            "language": "Telugu",
        }
        created = ok_json(self.api.post(SONGS_PATH, data={
            **payload, "id": 0, "raagam": None, "taalam": None, "lyrics": None,
        }))
        self.assertGreater(created["id"], 0)
        self.assertEqual(created, {"id": created["id"], **payload})
        self.assertEqual(ok_json(self.api.get(f"{SONGS_PATH}/{created['id']}")), created)

    def test_api_lists_and_filters_title_sorted_summaries(self):
        songs = ok_json(self.api.get(SONGS_PATH))
        our_songs = [song for song in songs if song["title"].startswith(self.marker)]
        self.assertEqual(our_songs, self.expected_summaries())

        search_path = f"{SONGS_PATH}/search"
        # Use a substring that begins after the first character of each title.
        query = self.marker.removeprefix("Tadvidya ")
        matches = self.api.get(search_path, params={"q": query})
        self.assertEqual(ok_json(matches), self.expected_summaries())

        for query in (self.marker.lower(), f"{self.marker} no such song"):
            with self.subTest(query=query):
                results = self.api.get(search_path, params={"q": query})
                self.assertEqual(ok_json(results), [])

    def test_api_returns_404_for_missing_song(self):
        self.assertEqual(self.api.get(f"{SONGS_PATH}/0").status, 404)

    def test_importer_payload_preserves_empty_strings_and_generated_id(self):
        payload = {
            "title": f"Importer {uuid4().hex}",
            "composer": "Unknown",
            "language": "Unknown",
            "raagam": "",
            "taalam": "",
            "lyrics": "",
        }
        created = ok_json(self.importer_api.post(SONGS_PATH, data=payload))
        song_id = created["id"]
        self.assertIs(type(song_id), int)
        self.assertGreater(song_id, 0)
        self.assertEqual(created, {"id": song_id, **payload})
        self.assertEqual(ok_json(self.api.get(f"{SONGS_PATH}/{song_id}")), created)
        self.assertEqual(
            ok_json(self.api.get(f"{SONGS_PATH}/search", params={"q": payload["title"]})),
            [{"id": song_id, "title": payload["title"], "raagam": "", "composer": "Unknown"}],
        )

    def test_search_preserves_postgres_wildcards_and_escaping(self):
        prefix = f"Wildcard {uuid4().hex}"
        for suffix in ("100%", "100X", "A_B", "AXB"):
            ok_json(self.api.post(SONGS_PATH, data={
                "title": f"{prefix} {suffix}",
                "composer": "Regression Composer",
                "language": "Telugu",
            }))

        for query, expected in (
            ("100%", {"100%", "100X"}),
            ("A_B", {"A_B", "AXB"}),
            (r"100\%", {"100%"}),
            (r"A\_B", {"A_B"}),
        ):
            with self.subTest(query=query):
                results = ok_json(self.api.get(f"{SONGS_PATH}/search", params={"q": f"{prefix} {query}"}))
                self.assertEqual({song["title"] for song in results}, {f"{prefix} {title}" for title in expected})

    def test_invalid_and_duplicate_requests_leave_catalog_unchanged(self):
        before = ok_json(self.api.get(SONGS_PATH))
        invalid_prefix = f"Invalid {uuid4().hex}"
        invalid_payloads = (
            ({"title": invalid_prefix, "language": "Sanskrit"}, "composer"),
            ({"title": invalid_prefix, "composer": [], "language": "Sanskrit"}, "composer"),
            ({"title": invalid_prefix, "composer": "Test", "language": "Sanskrit", "id": []}, "id"),
        )
        for payload, field in invalid_payloads:
            with self.subTest(payload=payload):
                response = self.api.post(SONGS_PATH, data=payload)
                self.assertEqual(response.status, 400)
                errors = response.json()["detail"]
                self.assertTrue(any(error["field"] == field and error["message"] for error in errors))

        malformed = self.api.post(
            SONGS_PATH, data=b'{"title":', headers={"Content-Type": "application/json"}
        )
        self.assertEqual(malformed.status, 400)
        duplicate = self.api.post(SONGS_PATH, data=self.full_song)
        self.assertEqual(duplicate.status, 409)
        self.assertEqual(ok_json(self.api.get(SONGS_PATH)), before)

    def test_browser_origin_can_preflight_song_creation(self):
        response = self.api.fetch(SONGS_PATH, method="OPTIONS", headers={
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        })
        self.assertEqual(response.status, 200)
        self.assertEqual(response.headers["access-control-allow-origin"], FRONTEND_URL)

    def test_browser_browses_searches_and_reads_song_details(self):
        channel = os.environ.get("TADVIDYA_BROWSER_CHANNEL")
        browser = self.chromium.launch(channel=channel)
        self.addCleanup(browser.close)
        page = browser.new_page()
        page.goto(FRONTEND_URL)

        expect(page.get_by_role("heading", name="Discover, explore, and experience Carnatic compositions")).to_be_visible()
        raagam = self.full_song["raagam"]
        raagam_card = page.get_by_role("link", name=f"{raagam} 1 song", exact=True)
        expect(raagam_card).to_be_visible()
        raagam_card.click()
        expect(page).to_have_url(f"{FRONTEND_URL}/songs?{urlencode({'raagam': raagam})}")
        full_song = page.get_by_role("link", name=self.full_song["title"], exact=False)
        minimal_song = page.get_by_role("link", name=self.minimal_song["title"], exact=False)
        expect(full_song).to_be_visible()
        expect(minimal_song).to_have_count(0)
        page.reload()
        expect(full_song).to_be_visible()

        page.get_by_role("link", name="Browse catalog").click()
        composer_switch = page.get_by_role("button", name="Composer", exact=True)
        composer_switch.click()
        expect(composer_switch).to_have_attribute("aria-pressed", "true")
        page.get_by_role("link", name=f"{self.full_song['composer']} 2 songs", exact=True).click()
        expect(page.get_by_role("heading", name=self.full_song["composer"], exact=True)).to_be_visible()
        expect(full_song).to_be_visible()
        expect(minimal_song).to_be_visible()
        page.go_back()
        expect(composer_switch).to_have_attribute("aria-pressed", "true")

        search = page.get_by_role("textbox", name="Search by song title")
        search.fill(f"{self.marker} & no such song")
        search.press("Enter")
        expect(page.get_by_text("No songs match your search.")).to_be_visible()
        expect(search).to_have_value(f"{self.marker} & no such song")

        search.fill(f"{self.marker} Zulu")
        page.get_by_role("button", name="Search", exact=True).click()
        expect(full_song).to_be_visible()
        expect(minimal_song).to_have_count(0)
        results_url = page.url
        full_song.click()
        expect(page).to_have_url(f"{FRONTEND_URL}/songs/{self.created_full['id']}")
        expect(page.get_by_role("heading", name=self.full_song["title"], exact=True)).to_be_visible()
        for field in ("raagam", "composer"):
            expect(page.get_by_role("link", name=self.full_song[field], exact=True)).to_be_visible()
        for field in ("taalam", "language"):
            expect(page.get_by_text(self.full_song[field], exact=True)).to_be_visible()
        for line in self.full_song["lyrics"].split("+"):
            expect(page.get_by_text(line, exact=True)).to_be_visible()

        page.get_by_role("link", name="Back to results").click()
        expect(page).to_have_url(results_url)
        expect(full_song).to_be_visible()
        page.get_by_role("link", name="All songs", exact=True).click()
        expect(minimal_song).to_be_visible()

        minimal_song.click()
        expect(page).to_have_url(f"{FRONTEND_URL}/songs/{self.created_minimal['id']}")
        expect(page.get_by_role("heading", name=self.minimal_song["title"], exact=True)).to_be_visible()
        expect(page.get_by_text("Lyrics are unavailable for this composition.", exact=True)).to_be_visible()
        page.get_by_role("link", name=self.full_song["composer"], exact=True).click()
        expect(full_song).to_be_visible()
        expect(minimal_song).to_be_visible()
