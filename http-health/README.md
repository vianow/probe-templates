# http-health probe

Hits a list of HTTP endpoints in sequence and asserts:

- Status code matches `expected_status` (default 200).
- Response body is valid JSON when `expect_json: true`.
- Optional `must_contain` keys exist in the JSON body.
- Round-trip latency is under `max_latency_ms` (default 2000).

The probe is **fast** (one HTTP call per endpoint) and **safe** (read-only).
Run every 15 minutes for live products, hourly for staging.

## Files

- `probe.py` — the runner. Reads `config.yaml` from CWD or `--config <path>`.
- `config.example.yaml` — template config; copy to `config.yaml` and edit.

## Run

```bash
cd probes/http-health/
cp config.example.yaml config.yaml   # first time only
python3 probe.py                      # exits 0 if all checks pass, 1 otherwise
```

## Schedule

Add to the project's `probes.cron`:

```cron
*/15 * * * * cd /opt/repos/vianow/<project>/probes/http-health && python3 probe.py
```
