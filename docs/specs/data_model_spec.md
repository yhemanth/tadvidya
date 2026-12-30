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

Publishing requires values for every business field the spec defines as required, including the song's name, language, composer, genre, raga, tala, and deity. The revision must also have nonempty lyrics and an approved English meaning for those exact lyrics. Every phrase that requires translation must have a nonblank translation in that meaning. Coverage is computed from the lyric phrases and their translation links. An explicit exemption, such as for solfa, excludes a phrase from this check. Editorial approval covers translation quality.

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

Attributes:

- source: URL, nullable, if the lyrics were taken from a specific source for attribution
- sections: entity; An ordered list of segments within the song. Carnatic compositions have a fairly organized structure for the most part and people recognize these with their names.

## Section

A segment within a song. Attributes:

- Name: string
- Order: int, the position where this segment comes within the song.
- Phrases: An ordered list of entities

## Phrase

- Order: int, position within a segment
- value: string

## Meaning

A translation of a specific lyric version into a target language. For now, we only support translation into English, but we want to keep this open.

- Language: String
- source: URL, nullable, if the lyrics were taken from a specific source for attribution.
- Phrase meanings: An ordered list of entities

## Phrase meaning

- Phrase: entity, the phrase being translated. It must belong to the same lyric version as the meaning.
- value: string, the meaning of the phrase in the target language.
- notes: text, nullable, any explanatory notes for the translation

## Tidbit

- value: text, nullable, any interesting fact about any aspect of the song. It could be a fact about the lyrics, a profound philosophical meaning, a historical connection, a mythological connection etc.
- tag: free-formatted list of key-value pairs that augment metadata of a song and can be used for querying, nullable

## Open issues

These are review questions for future revisions of the spec. Use the issue IDs to refer to them across sessions. When an issue is resolved, record the decision in the relevant section. The [product vision](../product/vision.md) defines the use cases and publication criteria.

### DM-02 — Lyric versions and phrase alignment

Use stable section and phrase IDs, with positions unique within each parent. Define the database keys that keep a meaning's phrase links within its lyric version, how to handle an explanation that spans adjacent phrases, and how to record translation exemptions for passages such as solfa. Consider deriving display order from the source phrases.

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
