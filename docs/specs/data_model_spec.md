# Tadvidya data model

## Song

A song is the core entity of Tadvidya. It is a Carnatic music composition. The `songs` table holds its stable ID and a nullable pointer to its published revision. The `song_revisions` table stores the following business attributes:

- Title: String
- Language: String
- Composer: entity
- Genre: entity
- Raga: single-raga or `Ragamalika` classification, with an optional default raga reference for inheritance
- Tala: entity
- Deity: entity
- Lyrics: entity
- Meaning: entity
- Tidbits: entity, nullable
- Tags: optional assignments to reusable values under predefined keys

### Composition identity and titles

A song keeps the same Tadvidya ID across revisions and corrections to its title, composer, or raga. Public links use this ID. The domain key combines title, composer, and raga. Use it to flag potential duplicates for editorial review, including when the overall raga is `Ragamalika`. Distinct compositions can share this combination. Remove the current title-only uniqueness constraint at cutover.

Choose the conventional title that listeners recognize, with no fixed word count. *Jambupathe* and *Vathapi Ganapathim Bhajeham* illustrate conventional titles of different lengths. Store the approved title in canonical transliteration.

### Canonical transliteration and search

Tadvidya uses IAST for titles and lyrics across all song languages. Editors enter the canonical form and readers see that form with its diacritics. A macron marks a long vowel, as in `ā` for long `a`. Document language-specific distinctions in the editorial notation guide, including short and long `e` and `o` where applicable. Store canonical text in Unicode NFC.

The search layer ranks exact canonical matches first and also matches titles and lyric phrases without diacritics. Apply the same case folding and diacritic removal to indexed text and queries. Curated aliases cover familiar variants that need more than diacritic removal. For example, `Siva` can match `Śiva` through diacritic-insensitive search, and `Shiva` through an alias. Search results display the canonical spelling.

Acceptance examples cover finding a song by an alternate title, finding a song by a remembered lyric fragment typed without diacritics, and finding *Jambupathe* using the composer, deity, and water clue described under Tags.

### Raga assignments

For a single-raga song, the song revision has a default raga and displays its name as the overall raga. A ragamalika displays `Ragamalika` as the overall raga. Its individual ragas are assigned to sections, such as charanams. The default can be empty for a ragamalika.

Each section uses its own raga override when present, then the nearest ancestor's override, then the revision's default raga. If an individual line needs its own raga, it can be represented as a child section containing that line's phrases. The UI can display the child section as a line under its parent. At publication, every section containing lyrics must resolve to a raga.

The song's list of individual ragas follows the order in which they are first used in the lyrics. Browse and search can find a ragamalika by its overall classification or by any individual raga it uses.

### Drafts and publication

The creator and importer can save incomplete revisions in the same relational tables used for published content. Every revision must have an ID and a valid song reference. Required business fields can be empty in a draft. Any supplied reference must point to a valid record.

Imports start as private drafts. An editor reviews and corrects their titles, lyrics, and metadata to Tadvidya's standards before publication. Source spellings may be retained as provenance. An editor can approve useful alternate spellings as search aliases. Source-specific record keys can be added when a repeat-import workflow needs them.

Publishing requires values for every business field the spec defines as required, including the song's title, language, composer, genre, raga classification, tala, and deity. Raga assignments must meet the section coverage rule above. The revision must also have nonempty lyrics and an approved English meaning for those exact lyrics. Every phrase without a translation exemption must link to a nonblank passage in that meaning. Editorial approval covers translation quality.

FastAPI validates the revision on Publish and reports missing fields and uncovered phrase IDs to the creator. PostgreSQL enforces publication requirements with a deferred constraint trigger that checks the published pointer's target at commit, including that the revision belongs to the song. Validation and the pointer update happen in one transaction.

PostgreSQL prevents changes to a revision and its lyric and meaning content once published. The creator edits a new revision, and changes to the lyrics must have approved coverage for the new lyric version before it can replace the published revision. Browse, search, direct links, and related songs use only the published revision. A song with no published revision is private to the editorial workflow.

## Composer

The person who composed a song. Attributes

- Name: string
- Birth year: yyyy
- Death year: yyyy, nullable
- Biography: text
- Signature: string, nullable, a word / phrase that usually points to the person as the composer of a song.
- Wikipedia link: URL, nullable
- Thumbnail: image encoding, nullable

## Genre

There are a set of genres that a Carnatic composition belongs to. A genre entity represents this.

- Name: string
- Description: text

## Raga

A highly technical melodic structure that provides a framework for how a composition sounds. Its attributes include the following.

- Name: string
- Type, either `Melakartha` or `Janya`
- Parent, nullable reference to a raga
- `parent_unknown`, flag for an explicitly unknown Janya parent
- Aarohanam and avarohanam, text fields containing ordered svara sequences for the ascending and descending structures
- Description: text
- Translation: what the name translates to in English, nullable
- Inventor: Composer, nullable
- Thumbnail: image encoding, nullable, a creative representation of the raga maybe inspired by its meaning.

### Parent and editorial notes

| Type | Parent | `parent_unknown` |
| --- | --- | --- |
| Melakartha | Empty | No |
| Janya with an identified parent | Required | No |
| Janya with an unknown parent | Empty | Yes |

A draft can leave the Janya parent undecided. Before publication, the editor must select a parent or explicitly mark it unknown. Catalog attributes can carry optional free-text editorial notes. A note on the parent field can explain a dispute or list proposed parents.

### Scale notation and validation

The application service parses both scale fields as ordered sequences of tokens, using the same validation for creator edits and imports. For each token it checks the svara, its allowed variant (such as `G1` or `G2` for Gandharam), and any octave marker. An unmarked token represents the middle octave. Lower and upper octave markers must use the notation defined by the service. The service preserves the sequence order and identifies the offending token in validation errors.

## Tala

A rhythmic beat cycle the song is set to. Attributes:

- Name: string
- Description: text

Pass 2 will revisit expanded tala details and how to pair raga and tala across alternate musical settings. The first pass uses the song revision's existing tala reference.

## Deity

A Hindu god or goddess the song is chiefly composed on.

- Name: string
- Description: text
- Thumbnail: image encoding, nullable

## Lyrics

Each lyric version has a stable ID and an ordered list of sections.

- Source URL, nullable, for attribution
- Sections, ordered by position within the lyric version

## Section

A segment with a stable ID and a reference to its lyric version. A section can be a named segment such as the pallavi or a line within a larger section.

- Name, string, optional for line-level child sections
- Parent section, optional, in the same lyric version. Section nesting is acyclic.
- Position, integer, unique among siblings. Top-level positions are unique within the lyric version.
- Child sections, ordered by position. A subdivided section stores its phrases in its children.
- Phrases, ordered by position within a section that has no children
- Raga override, optional reference to a raga for this section in the song revision

## Phrase

A phrase has a stable ID and a reference to its section. Reordering phrases changes their positions while preserving their IDs and translation links.

- Position, integer, unique within the section (`UNIQUE (section_id, position)`)
- Value, string
- `translation_exemption_reason`, nullable. `NULL` means the phrase requires translation. A reason such as `solfa` exempts it from the publication coverage check.

## Meaning

A translation of a specific lyric version into a target language. For now, we only support translation into English, but we want to keep this open.

- Language, string
- Meaning passages, each linked to one or more source phrases when used in the lyric display
- Citations, optional collection of references that support this meaning

## Citation

A citation belongs to one meaning or one song revision. A meaning can have multiple citations. A song revision may cite a source that supports its metadata, such as the title, composer attribution, or raga.

- Owner, a required reference to the meaning or song revision the citation supports
- `type`, required value from a fixed list, initially `web` and `book`
- `reference`, required text that lets a reader find the source. A web reference contains a URL. A book reference contains an ISBN or enough bibliographic detail to identify the book if it has no ISBN.
- `confidence`, optional editor or reviewer assessment of how well the source supports the cited meaning or song metadata. The values are `high`, `medium`, and `low`, with `NULL` for an unset assessment.

FastAPI checks that the reference is nonblank and appropriate for the citation type before saving. PostgreSQL stores the reference as text and enforces its presence and the relationship to the cited meaning or revision.

## Meaning passage

A single explanation with its own ID and a reference to its meaning. Several phrases can link to the same passage. The API returns the same passage ID for each linked phrase, so selecting any of them highlights the shared explanation. Display order follows the section and phrase positions in the lyrics.

- Value, string, the explanation in the target language
- Notes, text, nullable

### Phrase-to-passage links

Each link requires `lyric_version_id`, `phrase_id`, `meaning_id`, and `passage_id`. PostgreSQL enforces these composite foreign keys on every saved link, including links in drafts.

| Link columns | Referenced key |
| --- | --- |
| `(lyric_version_id, phrase_id)` | `(lyric_version_id, id)` on `phrases` |
| `(lyric_version_id, meaning_id)` | `(lyric_version_id, id)` on `meanings` |
| `(meaning_id, passage_id)` | `(meaning_id, id)` on `meaning_passages` |

Each referenced key is unique. The phrase's lyric version must also match its section's version through a composite foreign key from `(lyric_version_id, section_id)` to the unique `(lyric_version_id, id)` on `sections`. The link therefore ties a phrase to a passage in a meaning of the same lyric version. `UNIQUE (meaning_id, phrase_id)` allows at most one passage per phrase within a meaning. Several phrase links can share a passage, with no adjacency constraint.

## Tags

`tag_keys` defines the allowed categories, including `theme`, `kshetra`, and `temple`. Each entry in `tags` has a stable ID, a key, a canonical label, and optional aliases. `song_tags` associates a song revision with a tag. A revision may have several values under the same key. A tag can lead readers to other songs whose published revisions use it.

Composer and deity are direct song relationships. A search for a Dikshitar composition praising Shiva as lord of water can filter by composer and deity, then match `water` against tag labels or aliases. For *Jambupathe*, example assignments are `theme` = `Panchabhutam krithi — water`, `kshetra` = `Thiruvanikaval`, and `temple` = `Jambukeshwarar temple`. An unqualified clue can match any tag key. When the clue is identified as thematic, search can restrict the match to `theme`.

These assignments describe a song's associations. Navigation directly between tags, such as from a temple to its kshetra, would require an explicit relationship between those values.

## Tidbit

A tidbit belongs to a song revision and can capture a fact, story, or interpretation about the song. Its text is nullable. A tidbit can optionally point to a song attribute or to a specific tag assignment on that revision. For example, a note on water imagery can point to the revision's assignment of `Panchabhutam krithi — water` under `theme`. The database must ensure the assignment belongs to the same revision as the tidbit.

A tidbit with no contextual link appears with the song's general tidbits. Which attributes and tag keys get contextual placement can be decided as tidbits are collected.

## Open issues

These are review questions for future revisions of the spec. Use the issue IDs to refer to them across sessions. When an issue is resolved, record the decision in the relevant section. The [product vision](../product/vision.md) defines the use cases and publication criteria.

### DM-07 — Browse and detail query performance

Which queries and catalog sizes should guide the initial indexes? Paginate summaries with deterministic ordering and load the richer content on the detail route. Index relationship columns used for reverse lookups, such as songs by composer or place. Batch-load detail collections to avoid one query per phrase or a join that multiplies phrases, meanings, and citations. Measure plans and response times on a representative catalog, including short search queries, before settling on trigram indexes or other search infrastructure.

### DM-08 — Backfill and API cutover

How should existing records transition to the richer model? Rehearse the Alembic migration on a copy, preserve IDs and raw imported values, and review ambiguous composer, raga, and tala mappings. Treat the existing plus-delimited lyrics as candidate lines for curation. The importer stops at the meaning section, so the stored text cannot establish phrase alignment or supply the missing meanings. Coordinate API and frontend changes with the backfill and explicitly decide when the publication rule applies to legacy entries.
