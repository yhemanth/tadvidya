import os
import unittest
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

        cls.marker = f"Tadvidya E2E {uuid4().hex}"
        cls.full_song = {
            "title": f"{cls.marker} Zulu",
            "composer": "Regression Composer",
            "language": "Sanskrit",
            "raagam": "Hamsadhwani",
            "taalam": "Aadi",
            "lyrics": "First regression lyric+Second regression lyric",
        }
        cls.minimal_song = {
            "title": f"{cls.marker} Alpha",
            "composer": "Regression Composer",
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

    def test_browser_browses_searches_and_reads_song_details(self):
        channel = os.environ.get("TADVIDYA_BROWSER_CHANNEL")
        browser = self.chromium.launch(channel=channel)
        self.addCleanup(browser.close)
        page = browser.new_page()
        page.goto(FRONTEND_URL)

        expect(page.get_by_role("heading", name="Tadvidya", exact=False)).to_be_visible()
        full_song = page.get_by_role("link", name=self.full_song["title"], exact=True)
        minimal_song = page.get_by_role("link", name=self.minimal_song["title"], exact=True)
        expect(full_song).to_be_visible()
        expect(minimal_song).to_be_visible()

        search = page.get_by_role("textbox", name="Find Songs:")
        search.fill(f"{self.marker} no such song")
        page.get_by_role("button", name="Go", exact=True).click()
        expect(page.get_by_role("row")).to_have_count(1)
        expect(page.get_by_role("columnheader", name="Song Title")).to_be_visible()

        search.fill(f"{self.marker} Zulu")
        page.get_by_role("button", name="Go", exact=True).click()
        expect(page.get_by_role("row")).to_have_count(2)
        expect(full_song).to_be_visible()
        expect(minimal_song).to_have_count(0)
        full_song.click()
        expect(page).to_have_url(f"{FRONTEND_URL}/songs/{self.created_full['id']}")
        expect(page.get_by_role("heading", name=f"Song Title: {self.full_song['title']}")).to_be_visible()
        for field in ("raagam", "taalam", "composer", "language"):
            expect(page.get_by_role("cell", name=self.full_song[field], exact=True)).to_be_visible()
        for line in self.full_song["lyrics"].split("+"):
            expect(page.get_by_text(line, exact=True)).to_be_visible()

        page.get_by_role("link", name="Home", exact=True).click()
        expect(page).to_have_url(f"{FRONTEND_URL}/")
        expect(minimal_song).to_be_visible()
