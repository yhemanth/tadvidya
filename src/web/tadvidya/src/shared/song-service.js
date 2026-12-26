import Configuration from './configuration';

class SongService {
  constructor() {
    this.config = new Configuration();
  }

  async get(url) {
    const response = await fetch(url);
    if (!response.ok) {
      const error = new Error(`Catalog request failed (HTTP ${response.status})`);
      error.status = response.status;
      throw error;
    }
    return response.json();
  }

  retrieveSongs() {
    return this.get(this.config.SONG_COLLECTION_URL);
  }

  searchForSongs(query) {
    return this.get(this.config.SONG_SEARCH_URL + encodeURIComponent(query));
  }

  getSong(id) {
    return this.get(`${this.config.SONG_COLLECTION_URL}/${encodeURIComponent(id)}`);
  }
}

export default SongService;
