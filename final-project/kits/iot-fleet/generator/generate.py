#!/usr/bin/env python3
"""SenseGrid log generator (final project kit: iot-fleet).

Usage:
    python3 generate.py --batch 5000    # deterministic batch, then exit
    python3 generate.py                 # continuous (~20 events/s), Ctrl-C to stop

Writes logs/telemetry.log, logs/gateway.log, logs/registry.csv.
~2% of telemetry/gateway lines are malformed. Do not edit.
"""
import argparse
import os
import random
import sys
import time
from datetime import datetime, timedelta, timezone

SEED = 20260726
SITES = ["lyon", "nantes", "berlin", "porto"]
MODELS = ["TH-200", "TH-200", "TH-350", "HX-9"]
FIRMWARES = ["2.3.9", "2.4.1", "2.4.1", "2.5.0-beta"]
N_DEVICES = 200
BASE = datetime(2026, 7, 26, 0, 0, 0, tzinfo=timezone.utc)

# The anomaly: devices of one site overheat in a window of the stream.
HOT_SITE = "berlin"
ANOMALY_WINDOW = (0.60, 0.80)  # fraction of the batch


def build_fleet(rng):
    fleet = []
    for i in range(N_DEVICES):
        fleet.append({
            "id": f"dev-{i:04d}",
            "site": SITES[i % len(SITES)],
            "model": rng.choice(MODELS),
            "fw": rng.choice(FIRMWARES),
            "installed": f"202{rng.randint(3, 5)}-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}",
            "battery": rng.uniform(20, 100),
        })
    return fleet


def write_registry(path, fleet):
    with open(path, "w") as f:
        f.write("device_id,site,model,installed\n")
        for d in fleet:
            f.write(f"{d['id']},{d['site']},{d['model']},{d['installed']}\n")


def mangle(rng, line):
    cut = rng.randint(5, max(6, len(line) - 10))
    return line[:cut] if rng.random() < 0.7 else line.replace("|", "?", 2)[:cut]


def emit(rng, fleet, t, frac, tele, gw):
    d = rng.choice(fleet)
    in_anomaly = ANOMALY_WINDOW[0] <= frac <= ANOMALY_WINDOW[1] and d["site"] == HOT_SITE
    temp = rng.gauss(82, 6) if in_anomaly else rng.gauss(21, 4)
    d["battery"] = max(1.0, d["battery"] - rng.uniform(0, 0.01))
    iso = t.strftime("%Y-%m-%dT%H:%M:%SZ")
    line = (f"{iso}|telemetry|device={d['id']}|site={d['site']}"
            f"|temp_c={temp:.1f}|battery_pct={d['battery']:.0f}|fw={d['fw']}")
    if rng.random() < 0.02:
        line = mangle(rng, line)
    tele.write(line + "\n")

    if rng.random() < 0.5:
        # syslog pads single-digit days with a space: "Jul  6", not "Jul 06"
        sys_ts = f"{t.strftime('%b')} {t.day:2d} {t.strftime('%H:%M:%S')}"
        level, msg = ("INFO", f"device {d['id']} checkin rssi={rng.randint(-95, -55)}dBm "
                              f"latency={rng.randint(8, 900)}ms")
        if rng.random() < (0.35 if in_anomaly else 0.06):
            level, msg = ("WARN", f"device {d['id']} retry count={rng.randint(1, 6)}")
        gline = f"{sys_ts} gw-{d['site']}-1 iotgw[212]: {level} {msg}"
        if rng.random() < 0.02:
            gline = mangle(rng, gline)
        gw.write(gline + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch", type=int, help="emit N telemetry events, then exit")
    args = ap.parse_args()
    rng = random.Random(SEED)
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "logs")
    os.makedirs(out, exist_ok=True)
    fleet = build_fleet(rng)
    write_registry(os.path.join(out, "registry.csv"), fleet)

    tele = open(os.path.join(out, "telemetry.log"), "a")
    gw = open(os.path.join(out, "gateway.log"), "a")
    try:
        if args.batch:
            t = BASE
            for i in range(args.batch):
                t += timedelta(seconds=rng.expovariate(20))
                emit(rng, fleet, t, i / args.batch, tele, gw)
        else:
            i = 0
            while True:
                # continuous mode: anomaly recurs periodically (every ~1000 events)
                emit(rng, fleet, datetime.now(timezone.utc), (i % 1000) / 1000, tele, gw)
                tele.flush(); gw.flush()
                time.sleep(0.05)
                i += 1
    except KeyboardInterrupt:
        pass
    finally:
        tele.close(); gw.close()
    print("done", file=sys.stderr)


if __name__ == "__main__":
    main()
