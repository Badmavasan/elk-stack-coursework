# Session 0 — Environment check

**You must arrive at Lab 1 with everything on this page working.**
Budget 20 minutes (more if your network is slow: ~1.5 GB of images to pull).

## Prerequisites

- Docker Engine **≥ 24** with Docker Compose **v2** (`docker compose version` — note: `compose` as a subcommand, not the old `docker-compose` binary).
- **8 GB RAM** available to Docker (Docker Desktop users: check Settings → Resources).
- **Linux only:** Elasticsearch needs more virtual-memory map areas than the default:

  ```bash
  sudo sysctl -w vm.max_map_count=262144
  # to make it permanent:
  echo 'vm.max_map_count=262144' | sudo tee /etc/sysctl.d/99-elasticsearch.conf
  ```

## Start the stack

```bash
cd setup/
docker compose up -d
docker compose ps        # wait until elasticsearch is "healthy" (~1 min)
```

Note: the small `kibana-init` container runs once (it configures Kibana's
navigation) and then **exits — that is normal**, not a failure.

## Verify — one command

```bash
curl localhost:9200
```

A good answer looks like this (the two lines that matter are highlighted):

```json
{
  "name" : "...",
  "cluster_name" : "docker-cluster",
  "version" : {
    "number" : "9.4.4",          <-- the version we pinned
    ...
  },
  "tagline" : "You Know, for Search"   <-- ES is alive and answering
}
```

Then open **http://localhost:5601** in a browser: Kibana's home page must load
(first load takes ~30 s after the container starts).

## The 3 most common failures

| Symptom | Meaning | Fix |
|---|---|---|
| `Bind for 0.0.0.0:9200 failed: port is already allocated` | Something else (an old container? another ES?) already listens on 9200 or 5601 | `docker ps` and stop the offender, or reboot Docker |
| ES container keeps restarting; logs say `max virtual memory areas vm.max_map_count [65530] is too low` | The Linux sysctl above was not applied | Run the `sysctl -w` command, then `docker compose restart elasticsearch` |
| ES container exits with code 137, or `curl` hangs forever | Out of memory — Docker killed the JVM | Give Docker ≥ 8 GB RAM; close other containers; laptop on power, not battery-saver |
| Kibana loads but its home page shows a server error | The default "Search" homepage needs security APIs we run without; `kibana-init` did not run | `docker compose up kibana-init` again, or run the `curl -XPUT .../api/spaces/space/default` command from `docker-compose.yml` by hand |

Read container logs with `docker logs setup-es` — the answer is almost always in
the last 30 lines.

## Stop / reset

```bash
docker compose down        # stop, keep the data volume
docker compose down -v     # stop AND wipe all indexed data (fresh start)
```
