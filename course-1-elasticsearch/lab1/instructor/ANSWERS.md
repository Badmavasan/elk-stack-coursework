# Lab 1 — Solutions and grading notes

Dataset: `movies.ndjson`, 10 000 docs, generated with seed 42
(`data/generate_movies.py`). Recompute anytime with `data/answer_key.py`.

## Mission 1 — cluster health
Single node → the `movies` index defaults to 1 replica → no second node to host
it → **yellow**. Fix: `PUT movies/_settings {"index":{"number_of_replicas":0}}`
(acceptable alternative: set replicas at index-creation time).

## Mission 2 — seed.sh
Two required fixes:
1. Interleave an action line before each document:
   `{"index":{"_index":"movies"}}` (awk/sed/python all fine). Body must end
   with a newline.
2. `curl -d @file` **strips newlines** → must be `--data-binary "@$BULK_FILE"`.

Reference commands (tested against ES 9.4.4, run from `lab1/`):

```bash
# 1. Build the bulk body: prepend the action line to every document
sed 's|^|{"index":{"_index":"movies"}}\n|' data/movies.ndjson > /tmp/bulk.ndjson

# 2. Corrected curl: --data-binary preserves the newlines that -d destroys
curl -s -XPOST 'localhost:9200/_bulk' \
     -H 'Content-Type: application/x-ndjson' \
     --data-binary '@/tmp/bulk.ndjson'
```

(Equivalent awk for step 1, as used in `seed_solution.sh`:
`awk '{ print "{\"index\":{\"_index\":\"movies\"}}"; print }' data/movies.ndjson`.)

Check: `GET movies/_count` → 10000 (allow ~1 s refresh delay), and the bulk
response reports `"errors": false` with 10 000 items.

## Mission 3 — mapping diagnosis
Verified against ES 9.4.4:
1. Both requests fail with `Fielddata is disabled on [genres]/[title]...` —
   dynamic mapping made every string a `text` field, and text fields cannot be
   aggregated/sorted (fielddata off by default).
2. The `.keyword` workaround: dynamic mapping also created a `keyword`
   **sub-field** for each string (`genres.keyword` works and returns whole
   names). Expected criticism: every string is now indexed **twice** (analyzed
   + raw), storage waste, and the schema encodes no intent — `country` or
   `genres` have no business being full-text searchable at all.
3. Expected explicit mapping: `genres`/`country`: `keyword`; `description`:
   `text`; `title`: `text` **with a keyword sub-field** (e.g. `title.raw`) —
   title must stay searchable (mission 4 Q8) *and* sortable; `year`: `integer`;
   `rating`: `float`; `released`: `date`; `votes`/`revenue`: `long`;
   `runtime`: `integer`. Then `_reindex` into `movies-v2`.
4. Proof: terms agg on bare `genres` returns whole genre names; the sort must
   target `title.raw` (sorting bare `title` still errors — that is the intended
   subtlety; the *request* changes, not only the mapping). First titles
   alphabetically: *Alizée in Winter*, *Amélie of Montmartre*, ...

Reference commands (tested against ES 9.4.4):

```bash
# --- Q3: explicit mapping for movies-v2 ---
curl -s -XPUT 'localhost:9200/movies-v2' -H 'Content-Type: application/json' -d '{
  "mappings": { "properties": {
    "title":       { "type": "text", "fields": { "raw": { "type": "keyword" } } },
    "description": { "type": "text" },
    "genres":      { "type": "keyword" },
    "country":     { "type": "keyword" },
    "year":        { "type": "integer" },
    "released":    { "type": "date" },
    "rating":      { "type": "float" },
    "votes":       { "type": "long" },
    "revenue":     { "type": "long" },
    "runtime":     { "type": "integer" }
} } }'

# --- Q3: migrate without re-running seed.sh ---
# Gotcha: a _reindex fired right after the bulk load copies 0 documents
# (the source index is not refreshed yet). Refresh first:
curl -s -XPOST 'localhost:9200/movies/_refresh'
curl -s -XPOST 'localhost:9200/_reindex?refresh=true' -H 'Content-Type: application/json' \
  -d '{ "source": { "index": "movies" }, "dest": { "index": "movies-v2" } }'
# expect "total": 10000

# --- Q4 proof 1: terms agg on bare genres returns whole names ---
curl -s 'localhost:9200/movies-v2/_search' -H 'Content-Type: application/json' \
  -d '{ "size": 0, "aggs": { "g": { "terms": { "field": "genres", "size": 3 } } } }'
# expect buckets: Drama (1042), Horror (1038), Mystery (1033)

# --- Q4 proof 2: alphabetical sort works, via the keyword sub-field ---
curl -s 'localhost:9200/movies-v2/_search' -H 'Content-Type: application/json' \
  -d '{ "size": 2, "sort": [ { "title.raw": "asc" } ], "_source": ["title"] }'
# expect: "Alizée in Winter" first (sorting bare "title" still errors: intended)

# --- Q4 proof 3: title remains full-text searchable ---
curl -s 'localhost:9200/movies-v2/_search' -H 'Content-Type: application/json' \
  -d '{ "size": 0, "query": { "match": { "title": "night" } }, "track_total_hits": true }'
# expect 603 hits (mission 4 Q8 depends on this staying true)
```

## Mission 4 — search questions

All commands are request bodies for `GET movies-v2/_search` (Dev Tools), or via curl:
`curl -s 'localhost:9200/movies-v2/_search' -H 'Content-Type: application/json' -d '<body>'`.
Count questions use `"size":0` + `"track_total_hits":true` and read `hits.total.value`
(a bare `GET movies-v2/_count` with the same `query` is an accepted alternative).

| # | Question | Command (request body) | Expected |
|---|---|---|---|
| Q1 | `match` description "alien" | `{"size":0,"track_total_hits":true,"query":{"match":{"description":"alien"}}}` | **1441** |
| Q2 | `term` genres "Science Fiction" | `{"size":0,"track_total_hits":true,"query":{"term":{"genres":"Science Fiction"}}}` | **1027** |
| Q3 | `range` year 1990–1999 (gte/lte) | `{"size":0,"track_total_hits":true,"query":{"range":{"year":{"gte":1990,"lte":1999}}}}` | **2232** |
| Q4 | bool: Horror, not Comedy, rating ≥ 7 | `{"size":0,"track_total_hits":true,"query":{"bool":{"filter":[{"term":{"genres":"Horror"}},{"range":{"rating":{"gte":7}}}],"must_not":[{"term":{"genres":"Comedy"}}]}}}` | **290** |
| Q5 | `match_phrase` "space station" | `{"size":0,"track_total_hits":true,"query":{"match_phrase":{"description":"space station"}}}` | **847** |
| Q6 | top-rated 1980s movie | `{"size":1,"query":{"range":{"year":{"gte":1980,"lte":1989}}},"sort":[{"rating":"desc"}],"_source":["title","rating"]}` | **The Dark Signal (9.8)** (accept ties at 9.8) |
| Q7 | country FR and rating ≥ 8 | `{"size":0,"track_total_hits":true,"query":{"bool":{"filter":[{"term":{"country":"FR"}},{"range":{"rating":{"gte":8}}}]}}}` | **122** |
| Q8 | `match` title "night" | `{"size":0,"track_total_hits":true,"query":{"match":{"title":"night"}}}` | **603** |
| Q9 | first hit of page 3, sorted by votes desc | `{"from":20,"size":10,"sort":[{"votes":"desc"}],"_source":["title","votes"]}` | **Train of Tokyo** (972 255 votes) |
| Q10 | released ≥ 2020-01-01 and revenue > 1 B | `{"size":0,"track_total_hits":true,"query":{"bool":{"filter":[{"range":{"released":{"gte":"2020-01-01"}}},{"range":{"revenue":{"gt":1000000000}}}]}}}` | **6** |

Grading notes: `match` vs `term` swapped where it matters (Q1/Q2/Q8) loses the
half-point even if the count is right by luck; Q4/Q7/Q10 exact conditions belong
in `filter` (accept `must`, mention the difference); Q6/Q9 accept any body that
returns the right document first.

## Mission 5 — analytics questions

Same wrapper as mission 4: bodies for `GET movies-v2/_search`. All are single
aggregation queries with `"size": 0` — client-side post-processing is not accepted.

| # | Question | Command (request body) | Expected |
|---|---|---|---|
| A1 | top 3 genres by count | `{"size":0,"aggs":{"g":{"terms":{"field":"genres","size":3}}}}` | Drama (1042), Horror (1038), Mystery (1033) |
| A2 | avg rating per decade | `{"size":0,"aggs":{"dec":{"histogram":{"field":"year","interval":10},"aggs":{"avg_rating":{"avg":{"field":"rating"}}}}}}` | 1990 bucket → **5.80** |
| A3 | genre with highest avg revenue | `{"size":0,"aggs":{"g":{"terms":{"field":"genres","size":1,"order":{"avg_rev":"desc"}},"aggs":{"avg_rev":{"avg":{"field":"revenue"}}}}}}` | **Romance** (~220 M) |
| A4 | cardinality of country | `{"size":0,"aggs":{"nb_countries":{"cardinality":{"field":"country"}}}}` | **10** |
| A5 | year with highest total revenue | `{"size":0,"aggs":{"y":{"terms":{"field":"year","size":1,"order":{"total_rev":"desc"}},"aggs":{"total_rev":{"sum":{"field":"revenue"}}}}}}` | **2006** (~64.8 B) |

Grading notes: A2 also accepted as a `range`/`date_histogram` variant as long as
the 1990s bucket is readable; A3/A5 also accepted with a larger `size` and the
answer read from the first bucket (the `order` on the sub-aggregation is the
elegant form — worth showing at debrief); nesting is the point of A2/A3/A5, a
flat agg plus mental math scores 0 for that question.

## Bonus (mission 6) — accent-insensitive search
Expected shape: custom analyzer with the `asciifolding` token filter, applied to
`title`, reindex, then `match` title "amelie" finds "Amélie of Montmartre"
(20 accented titles exist, every 500th doc).

Reference commands (tested against ES 9.4.4):

```bash
# Before: on movies-v2 the accented title is unreachable
curl -s 'localhost:9200/movies-v2/_search' -H 'Content-Type: application/json' \
  -d '{ "size": 0, "query": { "match": { "title": "amelie" } } }'
# expect 0 hits

# movies-v3: custom "folding" analyzer on title
curl -s -XPUT 'localhost:9200/movies-v3' -H 'Content-Type: application/json' -d '{
  "settings": { "analysis": { "analyzer": {
    "folding": { "tokenizer": "standard",
                 "filter": [ "lowercase", "asciifolding" ] } } } },
  "mappings": { "properties": {
    "title": { "type": "text", "analyzer": "folding" }
} } }'

# Migrate (refresh first if movies-v2 was just written) and prove it
curl -s -XPOST 'localhost:9200/_reindex?refresh=true' -H 'Content-Type: application/json' \
  -d '{ "source": { "index": "movies-v2" }, "dest": { "index": "movies-v3" } }'
curl -s 'localhost:9200/movies-v3/_search' -H 'Content-Type: application/json' \
  -d '{ "size": 1, "query": { "match": { "title": "amelie" } }, "_source": ["title"] }'
# expect 1 hit: "Amélie of Montmartre"  (leon -> "Léon the Quiet", chateau -> "Château Noir")
```

Full marks needs the before/after pair, not just the working v3. A nice debrief
touch: `POST movies-v3/_analyze {"analyzer":"folding","text":"Amélie"}` shows the
folded term `amelie` directly. Students who instead put `asciifolding` on a
complete explicit mapping (all fields, not just title) deserve the extra praise.

## Grading (/20)
- Mission 1: 2 (1 fix + 1 correct explanation)
- Mission 2: 4 (2 bulk format + 2 curl fix, found & explained)
- Mission 3: 5 (2 diagnosis + 2 mapping + 1 reindex proof)
- Mission 4: 5 (0.5 per question)
- Mission 5: 3 (A1–A5, must be single aggregation queries — no client-side math)
- Write-up quality: 1
- Bonus: +2
