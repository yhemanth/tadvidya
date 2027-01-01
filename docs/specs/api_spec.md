# Tadvidya API spec

This spec describes the planned API for the [catalog data model](data_model_spec.md). The [backend migration spec](python-backend-migration.md) documents the current endpoints.

## Song reads

Browse and search return paginated summaries in a deterministic order. Song detail returns the complete published song in one response, including metadata, ordered lyrics, phrase-aligned meanings, citations, tags, and tidbits. All public song reads use the song's published revision.

## Open issues

### DM-07 — Browse and detail query performance

Assemble song detail from the normalized PostgreSQL tables first. Resolve the published revision once for the request and use that revision throughout. Batch-load collections in a small, fixed number of queries, including for songs with many phrases. This keeps query count independent of phrase count and avoids a wide join that multiplies rows across collections.

Measure browse, search, and detail separately on a representative catalog. Include short search queries, reverse lookups such as songs by composer or place, and a long song with many phrases and citations. Capture request latency, query counts, and database plans. Use those measurements to assess indexes on relationship columns, trigram or other search indexes, and any stored song representation.

Consider a denormalized detail response keyed by published revision if measurements show that assembling it is a material cost. In that case, evaluate building it during publication and making it available with the new revision. Account for changes to shared metadata, such as composer names or tag labels, when evaluating how to refresh stored responses.
