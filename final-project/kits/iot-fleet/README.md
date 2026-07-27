# Kit: IoT Fleet — "SenseGrid"

You are the new data team of **SenseGrid**, which operates ~200 environmental
sensors (temperature, battery-powered) across 4 sites (lyon, nantes, berlin,
porto), connected through one gateway per site.

Nobody documented the log formats. Below is what the systems actually emit —
reverse-engineering them is your job. The generator (`generator/generate.py`)
produces all three sources into `logs/`. Around 2 % of lines are garbage
(truncated writes, encoding accidents): **account for every line**.

## Sources (by example — that's all you get)

**1. Device telemetry** — `logs/telemetry.log`

```
2026-07-26T00:00:12Z|telemetry|device=dev-0042|site=lyon|temp_c=21.4|battery_pct=87|fw=2.4.1
```

**2. Gateway syslog** — `logs/gateway.log`

```
Jul 26 00:00:14 gw-lyon-1 iotgw[212]: INFO device dev-0042 checkin rssi=-71dBm latency=45ms
Jul 26 00:03:02 gw-berlin-1 iotgw[212]: WARN device dev-0117 retry count=3
```

**3. Device registry (exported nightly)** — `logs/registry.csv`

```
device_id,site,model,installed
dev-0042,lyon,TH-200,2024-11-03
```

## Generator

```bash
python3 generator/generate.py --batch 5000   # 5000 events then exit (deterministic)
python3 generator/generate.py                # continuous mode (~20 events/s)
```

## The 8 questions your dashboard must answer

1. How many devices reported in the selected time range, per site?
2. What is the average temperature per site over time?
3. Which 10 devices have the lowest battery right now (latest value)?
4. What is the distribution of firmware versions across the fleet?
5. What is the gateway WARN/ERROR rate per site over time?
6. Which devices have the worst radio link (avg rssi)?
7. **Something happened to one site's temperatures. Which site, when, and how many devices were affected?**
8. What share of telemetry lines were unparseable (dead-letter) today?

## The alert

Raise an alert when **more than 5 distinct devices report `temp_c` above 75 °C
within 5 minutes**. Action: write to an `alerts` index. You must demonstrate it
firing (the generator's data will give you the opportunity — see question 7).

## Suggested enrichment

The registry CSV tells you the `model` and `installed` date of each device —
telemetry events don't. A dashboard that can break temperature down by
hardware model will impress the COO.
