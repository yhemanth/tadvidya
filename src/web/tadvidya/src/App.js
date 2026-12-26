import React, { useEffect, useRef, useState } from 'react';
import { BrowserRouter, Link, Route, Switch } from 'react-router-dom';
import SongService from './shared/song-service';
import './App.css';

const service = new SongService();
const facets = [
  { key: 'raagam', label: 'Raagam', plural: 'raagams', icon: '♫' },
  { key: 'composer', label: 'Composer', plural: 'composers', icon: '✎' },
];
const heroWords = ['Discover', 'Explore', 'Experience'];

function songCount(count) {
  return `${count.toLocaleString()} ${count === 1 ? 'song' : 'songs'}`;
}

function facetValue(value) {
  return (value || '').trim() || 'Unknown';
}

function listingUrl(params) {
  const search = new URLSearchParams(params).toString();
  return search ? `/songs?${search}` : '/songs';
}

function loadSongs(query) {
  return query ? service.searchForSongs(query) : service.retrieveSongs();
}

function loadSong(id) {
  return service.getSong(id);
}

function useRequest(load, key) {
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState(null);

  useEffect(() => {
    let active = true;
    load(key).then(
      data => { if (active) setResult({ key, attempt, data }); },
      error => { if (active) setResult({ key, attempt, error }); }
    );
    return () => { active = false; };
  }, [load, key, attempt]);

  return {
    ...(result && result.key === key && result.attempt === attempt ? result : {}),
    retry: () => setAttempt(attempt + 1),
  };
}

function RequestStatus({ error, retry, loadingText }) {
  if (!error) return <p className="notice" role="status">{loadingText}</p>;

  return (
    <div className="notice" role="alert">
      <p>Tadvidya couldn’t load this page’s content.</p>
      <button className="outline-button" type="button" onClick={retry}>Try again</button>
    </div>
  );
}

function Arrow({ direction = 'right' }) {
  return <span aria-hidden="true">{direction === 'left' ? '←' : '→'}</span>;
}

function SearchForm({ query = '', onSearch }) {
  const [value, setValue] = useState(query);

  function submit(event) {
    event.preventDefault();
    onSearch(value.trim());
  }

  return (
    <form className="search-form" role="search" onSubmit={submit}>
      <label className="visually-hidden" htmlFor="title-search">Search by song title</label>
      <span className="search-icon" aria-hidden="true" />
      <input id="title-search" value={value} onChange={event => setValue(event.target.value)}
        placeholder="Search by song title" />
      <button type="submit">Search <Arrow /></button>
    </form>
  );
}

function Brand() {
  return (
    <Link to="/" className="brand">
      <span className="brand-mark" aria-hidden="true">♫</span>
      Tadvidya
    </Link>
  );
}

function Hero({ onSearch }) {
  const [paused, setPaused] = useState(false);

  return (
    <section className="hero">
      <div className="hero-content">
        <h1>
          <span className="visually-hidden">Discover, explore, and experience Carnatic compositions</span>
          <span aria-hidden="true">
            <span className="hero-words" data-paused={paused}>
              {heroWords.map(word => <span key={word}>{word}</span>)}
            </span>
            <em>Carnatic compositions</em>
          </span>
        </h1>
        <SearchForm onSearch={onSearch} />
      </div>
      <button className="hero-motion" type="button" onClick={() => setPaused(!paused)}
        aria-label={paused ? 'Resume rotating headline' : 'Pause rotating headline'}>
        <span aria-hidden="true">{paused ? '▶' : 'Ⅱ'}</span>
      </button>
    </section>
  );
}

function PagePosition({ location: { pathname, search } }) {
  const previous = useRef(pathname + search);
  useEffect(() => {
    const current = pathname + search;
    if (previous.current === current) return;
    const switchedFacet = previous.current.split('?')[0] === '/' && pathname === '/';
    previous.current = current;
    if (!switchedFacet) {
      window.scrollTo(0, 0);
      document.getElementById('content').focus({ preventScroll: true });
    }
  }, [pathname, search]);
  return null;
}

function Home({ history, location }) {
  const selected = new URLSearchParams(location.search).get('browse');
  const facet = facets.find(item => item.key === selected) || facets[0];
  const { data: songs, error, retry } = useRequest(loadSongs, '');
  const counts = new Map();
  if (songs) {
    songs.forEach(song => {
      const value = facetValue(song[facet.key]);
      counts.set(value, (counts.get(value) || 0) + 1);
    });
  }
  const groups = Array.from(counts).sort(([a], [b]) => {
    if (a === 'Unknown') return 1;
    if (b === 'Unknown') return -1;
    return a.localeCompare(b);
  });

  return (
    <>
      <Hero onSearch={q => history.push(listingUrl(q ? { q } : {}))} />
      <section className="browse-section" aria-labelledby="browse-title">
        <div className="section-heading">
          <div>
            <h2 id="browse-title">Browse the catalog</h2>
            {songs && <p>{songCount(songs.length)} in the catalog</p>}
          </div>
          <div className="facet-switch" role="group" aria-label="Group songs by">
            {facets.map(item => (
              <button key={item.key} type="button" aria-pressed={item === facet}
                onClick={() => {
                  if (item !== facet) history.push(`/?browse=${item.key}`);
                }}>
                {item.label}
              </button>
            ))}
          </div>
        </div>
        {!songs && <RequestStatus error={error} retry={retry} loadingText="Loading the catalog…" />}
        {songs && !groups.length && <p className="notice">The catalog is empty.</p>}
        {groups.length > 0 && (
          <>
            <p className="browse-count">{groups.length.toLocaleString()} {groups.length === 1 ? facet.label.toLowerCase() : facet.plural}</p>
            <ul className="facet-grid">
              {groups.map(([value, count]) => (
                <li key={value}>
                  <Link className="facet-card" to={listingUrl({ [facet.key]: value })}>
                    <span className="facet-icon" aria-hidden="true">{facet.icon}</span>
                    <span className="facet-card-copy">
                      <strong>{value}</strong>
                      <span>{songCount(count)}</span>
                    </span>
                    <span className="card-arrow"><Arrow /></span>
                  </Link>
                </li>
              ))}
            </ul>
          </>
        )}
      </section>
    </>
  );
}

function SongListing({ history, location }) {
  const params = new URLSearchParams(location.search);
  const query = params.get('q') || '';
  const facet = facets.find(item => params.has(item.key));
  const value = facet && params.get(facet.key);
  const { data, error, retry } = useRequest(loadSongs, query);
  const songs = data && (facet ? data.filter(song => facetValue(song[facet.key]) === value) : data);
  const listing = location.pathname + location.search;

  return (
    <>
      <Link to={facet ? `/?browse=${facet.key}` : '/'} className="back-link"><Arrow direction="left" /> Browse catalog</Link>
      <section className="page-heading">
        <p className="eyebrow">{facet ? `Browse by ${facet.label}` : 'The Carnatic song catalog'}</p>
        <h1>{facet ? value : query ? 'Search results' : 'All songs'}</h1>
        {songs && <p className="result-count" role="status">{songCount(songs.length)}{query && <> for “{query}”</>}</p>}
        <SearchForm key={listing} query={query} onSearch={q => history.push(listingUrl({
          ...(facet ? { [facet.key]: value } : {}),
          ...(q ? { q } : {}),
        }))} />
        {(facet || query) && (
          <Link className="clear-link" to={listingUrl(query && facet ? { [facet.key]: value } : {})}>
            {query ? 'Clear search' : 'Clear filter'}
          </Link>
        )}
      </section>
      {!songs && <RequestStatus error={error} retry={retry} loadingText="Loading songs…" />}
      {songs && !songs.length && <p className="notice">No songs match {query ? 'your search.' : 'this selection.'}</p>}
      {songs && songs.length > 0 && (
        <ul className="song-list" aria-label="Songs">
          {songs.map(song => (
            <li key={song.id}>
              <Link className="song-row" to={{ pathname: `/songs/${song.id}`, state: { listing } }}>
                <span className="facet-icon" aria-hidden="true">♪</span>
                <span className="song-row-copy">
                  <span className="song-title">{song.title}</span>
                  <span className="song-meta">{facetValue(song.raagam)} <span aria-hidden="true">·</span> {facetValue(song.composer)}</span>
                </span>
                <span className="card-arrow"><Arrow /></span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

function SongDetails({ match, location }) {
  const { data: song, error, retry } = useRequest(loadSong, match.params.songId);
  const listing = location.state && location.state.listing;
  const fields = [...facets, { key: 'taalam', label: 'Taalam' }, { key: 'language', label: 'Language' }];

  return (
    <>
      <Link to={listing || '/songs'} className="back-link"><Arrow direction="left" /> {listing ? 'Back to results' : 'All songs'}</Link>
      {!song && (error && error.status === 404
        ? <h1 className="page-title">Song not found</h1>
        : <RequestStatus error={error} retry={retry} loadingText="Loading song…" />)}
      {song && (
        <article>
          <header className="page-heading detail-heading">
            <p className="eyebrow">Composition</p>
            <h1>{song.title}</h1>
            <dl className="detail-meta">
              {fields.map(field => {
                const value = facetValue(song[field.key]);
                return (
                  <div key={field.key}>
                    <dt>{field.label}</dt>
                    <dd>{field.icon
                      ? <Link to={listingUrl({ [field.key]: value })}>{value} <Arrow /></Link>
                      : value}</dd>
                  </div>
                );
              })}
            </dl>
          </header>
          <section className="lyrics" aria-labelledby="lyrics-heading">
            <h2 id="lyrics-heading">Lyrics</h2>
            {song.lyrics && song.lyrics.trim()
              ? song.lyrics.split('+').map((line, index) => <p key={index}>{line}</p>)
              : <p>Lyrics are unavailable for this composition.</p>}
          </section>
        </article>
      )}
    </>
  );
}

function App() {
  return (
    <BrowserRouter>
      <Route component={PagePosition} />
      <a className="skip-link" href="#content">Skip to content</a>
      <header className="site-header">
        <div className="shell header-content">
          <Brand />
          <nav aria-label="Main navigation">
            <Link to="/">Browse</Link>
            <Link to="/songs">All songs <Arrow /></Link>
          </nav>
        </div>
      </header>
      <main id="content" className="shell main-content" tabIndex="-1">
        <Switch>
          <Route exact path="/" component={Home} />
          <Route exact path="/songs" component={SongListing} />
          <Route exact path="/songs/:songId" component={SongDetails} />
          <Route render={() => <h1 className="page-title">Page not found</h1>} />
        </Switch>
      </main>
      <footer className="site-footer">
        <div className="shell footer-content">
          <Brand />
          <span>A companion to listening.</span>
        </div>
      </footer>
    </BrowserRouter>
  );
}

export default App;
