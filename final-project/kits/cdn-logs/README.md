# Kit: CDN Logs — "EdgeCast Nord"

You are the new data team of **EdgeCast Nord**, a small CDN with 6 edge nodes
(par, ams, fra ×2, mad, waw) in front of 2 origin servers. Customers complain
"it's slow sometimes"; nobody can say when or where.

Nobody documented the log formats. Below is what the systems actually emit —
reverse-engineering them is your job. The generator (`generator/generate.py`)
produces all three sources into `logs/`. Around 2 % of lines are garbage:
**account for every line**.

## Sources (by example — that's all you get)

**1. Edge access logs** — `logs/edge-access.log` (all edges interleaved; last
field is the serving edge)

```
203.44.187.12 - - [26/Jul/2026:00:00:04 +0000] "GET /assets/hero.jpg HTTP/1.1" 200 48213 "-" "Mozilla/5.0" edge-par-1
```

**2. Cache subsystem** — `logs/cache.log`

```
2026-07-26T00:00:04Z|cache|edge=edge-par-1|obj=/assets/hero.jpg|result=HIT|age=120
2026-07-26T00:00:09Z|cache|edge=edge-waw-1|obj=/api/v2/prices|result=MISS|age=0
```

**3. Origin health probes** — `logs/origin-health.log` (JSON lines, every ~5 s)

```
{"ts": "2026-07-26T00:00:05Z", "origin": "origin-1", "healthy": true, "rtt_ms": 23}
```

## Generator

```bash
python3 generator/generate.py --batch 5000   # 5000 events then exit (deterministic)
python3 generator/generate.py                # continuous mode (~20 events/s)
```

## The 8 questions your dashboard must answer

1. Requests per edge node over time?
2. Global and per-edge cache hit ratio over time?
3. Where in the world do requests come from? (map)
4. Top 10 most requested objects, with their hit ratio?
5. HTTP status distribution (2xx/3xx/4xx/5xx) over time?
6. Origin round-trip time over time, per origin — and when was either origin unhealthy?
7. **At some point one edge's cache efficiency collapsed. Which edge, when, and what did it do to the origins?**
8. What share of lines were unparseable (dead-letter) today?

## The alert

Raise an alert when **the number of cache MISS events exceeds 100 within 5
minutes**. Action: write to an `alerts` index. You must demonstrate it firing
(the generator's data will give you the opportunity — see question 7).

## Suggested enrichment

Client IPs in the access log + `geoip` = question 3 for free. The `bytes` field
must be a number if you ever want a "bandwidth served" panel (the COO will ask).
