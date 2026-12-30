# Tadvidya data model

## Song

A song is the core entity of Tadvidya. It is a Carnatic music composition. The `songs` table holds its stable ID and a nullable pointer to its published revision. The `song_revisions` table stores the following business attributes:

- Name: String
- Language: String
- Composer: entity
- Genre: entity
- Raga: entity
- Tala: entity
- Deity: entity
- Lyrics: entity
- Meaning: entity
- Tidbits: entity, nullable
- Tags: free-formatted list of key-value pairs that augment metadata of a song and can be used for querying, nullable

### Drafts and publication

The creator and importer can save incomplete revisions in the same relational tables used for published content. Every revision must have an ID and a valid song reference. Required business fields can be empty in a draft. Any supplied reference must point to a valid record.

Publishing requires values for every business field the spec defines as required, including the song's name, language, composer, genre, raga, tala, and deity. The revision must also have nonempty lyrics and an approved English meaning for those exact lyrics. Every phrase without a translation exemption must link to a nonblank passage in that meaning. Editorial approval covers translation quality.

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

A highly technical melodic structure that provides a framework for how a composition sounds. Attributes:

- Name: string
- Parent: Raga, nullable if there is no parent, called a Melakartha raga. If a parent exists, it is called a Janya raga.
- Aarohanam: string, a set of notes that define an ascending structure for the raga. While it is a string, it can only be composed of a set of characters - which represent one of the set of musical notes, differentiating between flat & sharp notes.
- Avarohanam: string, a set of notes that define an descending structure for the raga. Same restrictions on content as for Aarohanam.
- Description: text
- Translation: what the name translates to in English, nullable
- Inventor: Composer, nullable
- Thumbnail: image encoding, nullable, a creative representation of the raga maybe inspired by its meaning.

## Tala

A rhythmic beat cycle the song is set to. Attributes:

- Name: string
- Description: text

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

A named segment, such as the pallavi, with a stable ID and a reference to its lyric version.

- Name, string
- Position, integer, unique within the lyric version (`UNIQUE (lyric_version_id, position)`)
- Phrases, ordered by position within the section

## Phrase

A phrase has a stable ID and a reference to its section. Reordering phrases changes their positions while preserving their IDs and translation links.

- Position, integer, unique within the section (`UNIQUE (section_id, position)`)
- Value, string
- `translation_exemption_reason`, nullable. `NULL` means the phrase requires translation. A reason such as `solfa` exempts it from the publication coverage check.

## Meaning

A translation of a specific lyric version into a target language. For now, we only support translation into English, but we want to keep this open.

- Language, string
- Source URL, nullable, for attribution
- Meaning passages, each linked to one or more source phrases when used in the lyric display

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

## Tidbit

- value: text, nullable, any interesting fact about any aspect of the song. It could be a fact about the lyrics, a profound philosophical meaning, a historical connection, a mythological connection etc.
- tag: free-formatted list of key-value pairs that augment metadata of a song and can be used for querying, nullable

## Open issues

These are review questions for future revisions of the spec. Use the issue IDs to refer to them across sessions. When an issue is resolved, record the decision in the relevant section. The [product vision](../product/vision.md) defines the use cases and publication criteria.

### DM-03 — Places, deities, themes, and tidbits

Which relationships need to be searchable and traversable? Use the vision's *Jambupathe* example to decide how composer, deity, and thematic clues combine. Consider giving kshetras and recurring themes or philosophical concepts stable identities and defining roles where the distinction matters, such as a place depicted in the lyrics versus a place of composition. Decide which links can have multiple values and whether tidbits can attach to the composition, a section, or a phrase. Clarify which queries, if any, should rely on free-form tags.

### DM-04 — Citations, uncertainty, and interpretation

What can a citation support, and how do we show disagreement? Consider reusable source records with locators such as a page or section, and allow multiple citations where a lyric or meaning version, a historical claim, or an attribution needs them. Define how editors distinguish documented claims, traditional accounts, and interpretations. Decide how to represent unknown or approximate biographical dates and disputed attributions.

### DM-05 — Raga, tala, and alternate settings

How should a composition represent multiple ragas, section-level assignments, and alternate musical settings? Consider ordered raga associations for ragamalikas and define when raga and tala belong to a shared setting so they stay paired. Give raga classification an explicit value so an unknown parent and a disputed assignment can be represented. If the scale fields are validated, define an ordered svara notation with variants and octave markers. Decide which tala details are needed for the experience and which can wait. See the Music Academy's examples of [ragamalikas](https://musicacademymadras.in/catalogue/files/journals/Vol.70_1999.pdf#page=111) and [differing classifications of Anandabhairavi](https://musicacademymadras.in/catalogue/files/jindex/Vol%2081_2010-73-78.pdf#page=1).

### DM-06 — Composition identity, transliteration, and search

What distinguishes two compositions with the same title, and how does a repeated import find the same record? Keep stable song IDs, define a source-specific import identity, and decide when to remove the existing unique title constraint. Choose a canonical display transliteration, preserve source spellings and useful aliases, and define separate search normalization. Use an alternate title, a remembered lyric fragment, and the *Jambupathe* clue as acceptance examples. Tune identification can be revisited separately.

### DM-07 — Browse and detail query performance

Which queries and catalog sizes should guide the initial indexes? Paginate summaries with deterministic ordering and load the richer content on the detail route. Index relationship columns used for reverse lookups, such as songs by composer or place. Batch-load detail collections to avoid one query per phrase or a join that multiplies phrases, meanings, and citations. Measure plans and response times on a representative catalog, including short search queries, before settling on trigram indexes or other search infrastructure.

### DM-08 — Backfill and API cutover

How should existing records transition to the richer model? Rehearse the Alembic migration on a copy, preserve IDs and raw imported values, and review ambiguous composer, raga, and tala mappings. Treat the existing plus-delimited lyrics as candidate lines for curation. The importer stops at the meaning section, so the stored text cannot establish phrase alignment or supply the missing meanings. Coordinate API and frontend changes with the backfill and explicitly decide when the publication rule applies to legacy entries.
