#!/usr/bin/env python3
"""Lab 3 — replay 7 days of ShopFast history into Elasticsearch.

Generates a deterministic (seed 4242) week of traffic ending yesterday
23:59 UTC and bulk-loads it into:
    shopfast-web-YYYY.MM.DD   (one index per day)
    shopfast-app-YYYY.MM.DD   (one index per day)
    shopfast-orders           (single index)

Somewhere in that week, something went wrong. Finding out what, when,
where and how bad is Mission 1 of the lab.

Usage:
    python3 replay.py                  # load into http://localhost:9200
    python3 replay.py --es URL         # other cluster
    python3 replay.py --burst          # ALSO inject a fresh error burst in the
                                       # last 5 minutes (Mission 3: fire your alert)
    python3 replay.py --dry-run --out FILE   # no ES: write docs as ndjson
                                             # (each line carries "_index")
"""
import argparse
import json
import random
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

SEED = 4242
BATCH = 5000

COUNTRIES = [  # iso, city, lat, lon, weight
    ("US", "New York", 40.71, -74.01, 28),
    ("DE", "Berlin", 52.52, 13.40, 16),
    ("FR", "Paris", 48.86, 2.35, 12),
    ("GB", "London", 51.51, -0.13, 10),
    ("JP", "Tokyo", 35.68, 139.69, 8),
    ("ES", "Madrid", 40.42, -3.70, 6),
    ("IT", "Rome", 41.89, 12.50, 5),
    ("NL", "Amsterdam", 52.37, 4.90, 5),
    ("CA", "Toronto", 43.65, -79.38, 5),
    ("BR", "Sao Paulo", -23.55, -46.63, 5),
]
C_WEIGHTS = [c[4] for c in COUNTRIES]

PRODUCTS = [1042, 887, 1337, 204, 771, 65, 902, 458, 1200, 333]
STATIC = ["/static/app.js", "/static/style.css", "/favicon.ico"]
UAS = ["Mozilla/5.0", "Mobile Safari/604.1", "curl/8.5", "Chrome/126.0"]
PAYMENT_METHODS = ["card", "card", "card", "paypal", "giftcard"]

# hourly traffic curve (UTC) — quiet nights, lunch + evening peaks
CURVE = [0.25, 0.2, 0.15, 0.15, 0.2, 0.3, 0.5, 0.8, 1.0, 1.1, 1.2, 1.4,
         1.6, 1.5, 1.2, 1.1, 1.0, 1.1, 1.3, 1.6, 1.7, 1.3, 0.8, 0.5]
BASE_PER_HOUR = 550  # * curve -> ~14.5k web requests/day

INCIDENT_DAY = 4            # days[0..6]; day 4 = three days before the run
INCIDENT_START = (14, 10)   # 14:10 UTC
INCIDENT_END = (15, 40)     # 15:40 UTC
INCIDENT_COUNTRY = "DE"
INCIDENT_MSG = "card declined: gateway timeout"
BASELINE_FAIL_MSG = "card declined: insufficient funds"


def iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{dt.microsecond // 1000:03d}Z"


def day_suffix(dt):
    return dt.strftime("%Y.%m.%d")


def rand_ip(rng):
    return (f"{rng.randint(1, 223)}.{rng.randint(0, 255)}."
            f"{rng.randint(0, 255)}.{rng.randint(1, 254)}")


def pick_path(rng):
    r = rng.random()
    if r < 0.22:
        return "/"
    if r < 0.52:
        return f"/product/{rng.choice(PRODUCTS)}"
    if r < 0.62:
        return "/cart"
    if r < 0.66:
        return "/checkout"
    if r < 0.74:
        return "/api/v1/stock"
    if r < 0.90:
        return rng.choice(STATIC)
    return "/healthz"


def in_incident(dt, day_index):
    if day_index != INCIDENT_DAY:
        return False
    hm = (dt.hour, dt.minute)
    return INCIDENT_START <= hm < INCIDENT_END


def generate(burst=False):
    """Yield (index_name, doc) tuples for the whole week (+ optional burst)."""
    rng = random.Random(SEED)
    now = datetime.now(timezone.utc)
    start = (now - timedelta(days=7)).replace(hour=0, minute=0, second=0,
                                              microsecond=0)
    order_no = 100000

    for day in range(7):
        day_start = start + timedelta(days=day)
        for hour in range(24):
            n_req = int(BASE_PER_HOUR * CURVE[hour])
            for _ in range(n_req):
                dt = day_start + timedelta(hours=hour,
                                           seconds=rng.uniform(0, 3600))
                iso_ts = iso(dt)
                country, city, lat, lon, _w = rng.choices(
                    COUNTRIES, weights=C_WEIGHTS)[0]
                path = pick_path(rng)
                incident = in_incident(dt, day) and country == INCIDENT_COUNTRY
                checkout = path == "/checkout"

                # ---- web event -------------------------------------------
                fail = checkout and (
                    (incident and rng.random() < 0.85)
                    or (not incident and rng.random() < 0.03))
                if fail:
                    status = 502
                elif rng.random() < 0.02:
                    status = rng.choice([404, 404, 404, 500, 301])
                else:
                    status = 200
                yield (f"shopfast-web-{day_suffix(dt)}", {
                    "@timestamp": iso_ts,
                    "ip": rand_ip(rng),
                    "method": "GET" if not checkout else "POST",
                    "path": path,
                    "status": status,
                    "bytes": rng.randint(180, 42000),
                    "user_agent": rng.choice(UAS),
                    "geo": {
                        "country_iso_code": country,
                        "city_name": city,
                        "location": {"lat": round(lat + rng.uniform(-0.4, 0.4), 4),
                                     "lon": round(lon + rng.uniform(-0.4, 0.4), 4)},
                    },
                })

                # ---- checkout -> app + payment + order -------------------
                if checkout:
                    order_no += 1
                    amount = round(rng.uniform(9, 420), 2)
                    app_idx = f"shopfast-app-{day_suffix(dt)}"
                    yield (app_idx, {
                        "@timestamp": iso_ts, "service": "checkout",
                        "level": "INFO", "order": str(order_no),
                        "amount": amount, "country": country,
                        "message": "checkout started",
                    })
                    if fail:
                        msg = INCIDENT_MSG if incident else BASELINE_FAIL_MSG
                        yield (app_idx, {
                            "@timestamp": iso_ts, "service": "payment",
                            "level": "ERROR", "order": str(order_no),
                            "amount": amount, "country": country,
                            "message": msg,
                        })
                        yield (app_idx, {
                            "@timestamp": iso_ts, "service": "checkout",
                            "level": "WARN", "order": str(order_no),
                            "country": country,
                            "message": "payment failed, cart preserved",
                        })
                    else:
                        yield (app_idx, {
                            "@timestamp": iso_ts, "service": "payment",
                            "level": "INFO", "order": str(order_no),
                            "amount": amount, "country": country,
                            "message": "payment captured",
                        })
                        yield ("shopfast-orders", {
                            "@timestamp": iso_ts, "order": str(order_no),
                            "country": country,
                            "items": rng.randint(1, 6),
                            "amount": amount,
                            "payment_method": rng.choice(PAYMENT_METHODS),
                        })

                # ---- incident: failed checkouts + retries from DE --------
                if in_incident(dt, day) and rng.random() < 0.35:
                    order_no += 1
                    amount = round(rng.uniform(9, 420), 2)
                    dt2 = dt + timedelta(seconds=rng.uniform(0, 30))
                    iso2 = iso(dt2)
                    app_idx = f"shopfast-app-{day_suffix(dt2)}"
                    yield (f"shopfast-web-{day_suffix(dt2)}", {
                        "@timestamp": iso2,
                        "ip": rand_ip(rng),
                        "method": "POST",
                        "path": "/checkout",
                        "status": 502,
                        "bytes": rng.randint(180, 1200),
                        "user_agent": rng.choice(UAS),
                        "geo": {
                            "country_iso_code": INCIDENT_COUNTRY,
                            "city_name": "Berlin",
                            "location": {"lat": round(52.52 + rng.uniform(-0.4, 0.4), 4),
                                         "lon": round(13.40 + rng.uniform(-0.4, 0.4), 4)},
                        },
                    })
                    yield (app_idx, {
                        "@timestamp": iso2, "service": "checkout",
                        "level": "INFO", "order": str(order_no),
                        "amount": amount, "country": INCIDENT_COUNTRY,
                        "message": "checkout started",
                    })
                    yield (app_idx, {
                        "@timestamp": iso2, "service": "payment",
                        "level": "ERROR", "order": str(order_no),
                        "amount": amount, "country": INCIDENT_COUNTRY,
                        "message": INCIDENT_MSG,
                    })
                    yield (app_idx, {
                        "@timestamp": iso2, "service": "checkout",
                        "level": "WARN", "order": str(order_no),
                        "country": INCIDENT_COUNTRY,
                        "message": "payment failed, cart preserved",
                    })

    if burst:
        rng2 = random.Random()  # non-deterministic on purpose: "live" errors
        for i in range(45):
            dt = now - timedelta(seconds=rng2.uniform(0, 270))
            yield (f"shopfast-app-{day_suffix(dt)}", {
                "@timestamp": iso(dt), "service": "payment",
                "level": "ERROR", "order": str(900000 + i),
                "amount": round(rng2.uniform(9, 420), 2),
                "country": rng2.choices(COUNTRIES, weights=C_WEIGHTS)[0][0],
                "message": INCIDENT_MSG,
            })


# ---------------------------------------------------------------- ES I/O
TEMPLATES = {
    "shopfast-web": {
        "index_patterns": ["shopfast-web-*"],
        "template": {"settings": {"number_of_replicas": 0}, "mappings": {"properties": {
            "@timestamp": {"type": "date"},
            "ip": {"type": "ip"},
            "method": {"type": "keyword"},
            "path": {"type": "keyword"},
            "status": {"type": "integer"},
            "bytes": {"type": "long"},
            "user_agent": {"type": "keyword"},
            "geo": {"properties": {
                "country_iso_code": {"type": "keyword"},
                "city_name": {"type": "keyword"},
                "location": {"type": "geo_point"},
            }},
        }}},
    },
    "shopfast-app": {
        "index_patterns": ["shopfast-app-*"],
        "template": {"settings": {"number_of_replicas": 0}, "mappings": {"properties": {
            "@timestamp": {"type": "date"},
            "service": {"type": "keyword"},
            "level": {"type": "keyword"},
            "order": {"type": "keyword"},
            "amount": {"type": "float"},
            "country": {"type": "keyword"},
            "message": {"type": "text",
                        "fields": {"keyword": {"type": "keyword", "ignore_above": 256}}},
        }}},
    },
    "shopfast-orders": {
        "index_patterns": ["shopfast-orders"],
        "template": {"settings": {"number_of_replicas": 0}, "mappings": {"properties": {
            "@timestamp": {"type": "date"},
            "order": {"type": "keyword"},
            "country": {"type": "keyword"},
            "items": {"type": "integer"},
            "amount": {"type": "float"},
            "payment_method": {"type": "keyword"},
        }}},
    },
}


def es_request(es, method, path, body=None, ndjson=False):
    data = None
    headers = {}
    if body is not None:
        if ndjson:
            data = body.encode()
            headers["Content-Type"] = "application/x-ndjson"
        else:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
    req = urllib.request.Request(f"{es}{path}", data=data, headers=headers,
                                 method=method)
    with urllib.request.urlopen(req) as resp:
        return json.load(resp)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--es", default="http://localhost:9200")
    ap.add_argument("--burst", action="store_true",
                    help="also inject a fresh payment-error burst (last 5 min)")
    ap.add_argument("--dry-run", action="store_true",
                    help="write ndjson instead of loading into ES")
    ap.add_argument("--out", default="replay-dry-run.ndjson",
                    help="output file for --dry-run")
    args = ap.parse_args()

    if args.dry_run:
        counts = {}
        with open(args.out, "w", encoding="utf-8") as f:
            for idx, doc in generate(burst=args.burst):
                doc["_index"] = idx
                f.write(json.dumps(doc, ensure_ascii=False) + "\n")
                key = idx.rsplit("-", 1)[0] if idx != "shopfast-orders" else idx
                counts[key] = counts.get(key, 0) + 1
        for k, v in sorted(counts.items()):
            print(f"{k:24s} {v:>8d} docs")
        print(f"wrote {sum(counts.values())} docs to {args.out}")
        return

    print(f"target: {args.es}")
    for name, tpl in TEMPLATES.items():
        es_request(args.es, "PUT", f"/_index_template/{name}", tpl)
        print(f"index template {name}: ok")

    buf, total = [], 0
    for idx, doc in generate(burst=args.burst):
        buf.append(json.dumps({"index": {"_index": idx}}))
        buf.append(json.dumps(doc, ensure_ascii=False))
        if len(buf) >= 2 * BATCH:
            resp = es_request(args.es, "POST", "/_bulk",
                              "\n".join(buf) + "\n", ndjson=True)
            if resp.get("errors"):
                sys.exit("bulk reported item errors, aborting")
            total += len(buf) // 2
            buf.clear()
            print(f"\rloaded {total} docs...", end="", flush=True)
    if buf:
        resp = es_request(args.es, "POST", "/_bulk",
                          "\n".join(buf) + "\n", ndjson=True)
        if resp.get("errors"):
            sys.exit("bulk reported item errors, aborting")
        total += len(buf) // 2
    print(f"\rloaded {total} docs      ")

    es_request(args.es, "POST", "/shopfast-*/_refresh")
    for pat in ("shopfast-web-*", "shopfast-app-*", "shopfast-orders"):
        c = es_request(args.es, "GET", f"/{pat}/_count")["count"]
        print(f"{pat:24s} {c:>8d} docs")
    print("done.")


if __name__ == "__main__":
    main()
