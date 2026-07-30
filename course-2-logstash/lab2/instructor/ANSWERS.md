# Lab 2 — Solutions and grading notes

## Mission 1 — expected explanation

- `docker compose restart logstash`: nothing is re-read. The **sincedb**
  (position bookkeeping of the `file` input) lives under
  `/usr/share/logstash/data/` **inside the container filesystem**, which
  survives a restart. Logstash resumes at the recorded byte offsets.
- `docker compose down && up`: the container is **recreated**, its filesystem
  (and sincedb) is gone → files whose `start_position => "beginning"` applies
  are re-read from the start (duplicates in ES if mission 6 already ships!).
- Force-replay setting during development: `sincedb_path => "/dev/null"`.

Grading nuance: accept "restart keeps container FS / down destroys it" in any
correct wording; the two key words are **sincedb** and **container filesystem**
(no volume is mounted on `data/`).

## Reference pipeline.conf

```
input {
  file {
    path           => "/var/log/shopfast/access.log"
    start_position => "beginning"
    tags           => ["web"]
  }
  file {
    path           => "/var/log/shopfast/app.log"
    start_position => "beginning"
    tags           => ["app"]
  }
  file {
    path           => "/var/log/shopfast/orders.csv"
    start_position => "beginning"
    tags           => ["orders"]
  }
}

filter {

  # ---- Mission 2: nginx ----
  if "web" in [tags] {
    grok { match => { "message" => "%{HTTPD_COMBINEDLOG}" } }
    if "_grokparsefailure" not in [tags] {
      date {
        match        => [ "timestamp", "dd/MMM/yyyy:HH:mm:ss Z" ]
        remove_field => [ "timestamp" ]
      }
      mutate {
        rename  => { "response" => "status" }
      }
      mutate {
        convert => { "status" => "integer"  "bytes" => "integer" }
      }

      # ---- Mission 5: clean + enrich ----
      if [request] == "/healthz" { drop { } }
      geoip     { source => "clientip" }
      useragent { source => "agent" target => "ua" }
    }
  }

  # ---- Mission 3: app logs (dissect variant -- grok equally valid) ----
  if "app" in [tags] {
    dissect {
      mapping => { "message" => "%{ts}|%{service}|%{level}|order=%{order}|amount=%{amount}|msg=%{msg}" }
    }
    if "_dissectfailure" not in [tags] {
      # dissect matches lazily: a malformed-but-pipey line can still sneak
      # through with an empty order -> guard:
      if [order] == "" or [amount] == "" {
        mutate { add_tag => ["_dissectfailure"] }
      } else {
        date   { match => [ "ts", "ISO8601" ] remove_field => [ "ts" ] }
        mutate { convert => { "order" => "integer"  "amount" => "float" } }
      }
    }
  }

  # ---- Mission 4: orders CSV ----
  if "orders" in [tags] {
    csv {
      columns => [ "order_id", "ts", "customer_country", "items", "amount" ]
      convert => { "items" => "integer"  "amount" => "float" }
    }
    if "_csvparsefailure" not in [tags] {
      # short rows parse "successfully" with missing columns -> guard:
      if ![amount] { mutate { add_tag => ["_csvparsefailure"] } }
      else {
        date { match => [ "ts", "ISO8601" ] remove_field => [ "ts" ] }
      }
    }
  }
}

output {
  if "_grokparsefailure" in [tags] or "_dissectfailure" in [tags]
     or "_csvparsefailure" in [tags] or "_dateparsefailure" in [tags] {
    elasticsearch {
      hosts => ["http://elasticsearch:9200"]
      index => "shopfast-deadletter"
    }
  } else if "web" in [tags] {
    elasticsearch {
      hosts => ["http://elasticsearch:9200"]
      index => "shopfast-web-%{+YYYY.MM.dd}"
    }
  } else if "app" in [tags] {
    elasticsearch {
      hosts => ["http://elasticsearch:9200"]
      index => "shopfast-app-%{+YYYY.MM.dd}"
    }
  } else if "orders" in [tags] {
    elasticsearch {
      hosts => ["http://elasticsearch:9200"]
      index => "shopfast-orders-%{+YYYY.MM.dd}"
    }
  } else {
    # belt and braces: an event with no route still may not vanish
    elasticsearch {
      hosts => ["http://elasticsearch:9200"]
      index => "shopfast-deadletter"
    }
  }
}
```

Notes on the reference:
- The guards after dissect/csv are the subtle part: **dissect** and **csv** can
  "succeed" on malformed lines (e.g. the `order=|msg=` line dissects fine with
  empty values; a 3-column CSV row just leaves trailing columns unset). Students
  who only route on `_*failure` tags will leak a few bad docs into business
  indices — `check.sh` may still pass (it checks failure *tags*), so inspect
  their conf for this at grading; award the related points only if handled
  *or* lucidly acknowledged in the write-up.
- Grok-variant for mission 3 (equally valid):
  `%{TIMESTAMP_ISO8601:ts}\|%{WORD:service}\|%{LOGLEVEL:level}\|order=%{INT:order}\|amount=%{NUMBER:amount}\|msg=%{GREEDYDATA:msg}`
  — grok *does* hard-fail on the malformed lines, which is a legitimate
  argument students may use to prefer it. Both choices score full marks if
  justified.
- `date` before `convert` or after — both fine; order *within* mutate
  (rename then convert) matters and is a classic stumble.

## Mission 7 — expected dead-letter query (one valid shape)

```json
GET shopfast-deadletter/_search
{ "size": 0,
  "aggs": { "per_file": { "terms": { "field": "log.file.path.keyword" } } } }
```

(Any equivalent — terms on the path with keyword — is fine. Bonus lucidity:
noticing nginx-truncated, app `FATAL-OOM` / `null`, and short CSV rows as the
three failure families.)

## Grading (/20)

| Item | Points |
|---|---|
| M1: both restart behaviors observed + correct sincedb explanation | 3 |
| M2: nginx fully parsed, `status`/`bytes` integers, `@timestamp` from log, no leftover raw ts | 4 |
| M3: app parsed, typed fields, justified grok-vs-dissect choice | 3 |
| M4: CSV parsed, typed, `@timestamp` from `ts` | 2 |
| M5: geoip present, `/healthz` gone (and only that dropped) | 2.5 |
| M6: routing to 3 dated indices + dead letter, no silent loss (check.sh all PASS) | 4 |
| M7: dead-letter query + 3 failure diagnoses | 1.5 |
| Bonus: pipelines.yml split, behavior unchanged | +2 |

## Classic student failure modes (watch for these while circulating)

1. **"Nothing happens"** → sincedb: they ran once before writing filters.
   Point them to the Mission 1 concept, not the answer.
2. mutate `convert` on `response` *before* grok created it → silent no-op.
3. Forgetting `PIPELINE_ECS_COMPATIBILITY=disabled` is set for them — students
   who copy ECS-style docs examples get nested field names and confusion.
   (It's set in the compose; those docs examples will still work, names differ.)
4. Routing conditionals in `filter{}` instead of `output{}` (drop everything
   into one index, then wonder).
5. `/healthz` dropped *after* the elasticsearch output in their mental model —
   remind them (conceptually) that filters run before outputs, order within
   filter block matters.
6. Date-pattern index named after today because `date` filter failed silently →
   `_dateparsefailure` in tags, caught by check.sh's M6 line.
7. Deadletter empty because grok pattern is so loose it matches garbage
   (`%{GREEDYDATA}` everywhere) — check their pattern quality at grading.
