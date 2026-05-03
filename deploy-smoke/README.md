# deploy-smoke probe

Post-deploy smoke test. Runs once the deploy pipeline reports green and
verifies that a few load-bearing contracts still hold:

- A short list of HTTP endpoints respond with the expected status & headers.
- A short list of read-only DB queries return non-empty results (e.g.
  "the projects table still has > 0 rows", "the latest migration is
  applied", "today's seed row exists").
- Optional: the project's git HEAD commit is what we just pushed.

This template is the **last guardrail** before the deploy is considered
"live". A failure should page the operator (file an escalation), not
just log.

## Files

- `probe.py` — runner. Reads `config.yaml`, runs all checks, exits 0/1.
- `config.example.yaml` — template config; copy and adapt per project.

## Run

Wire into the deploy pipeline:

```bash
/opt/infra/deploy/pipeline.sh vianow/<project> && \
  cd /opt/repos/vianow/<project>/probes/deploy-smoke && python3 probe.py
```

Or run on demand to verify a manual deploy:

```bash
cd probes/deploy-smoke/
python3 probe.py --expected-commit "$(git rev-parse HEAD)"
```

## Why a separate probe?

`http-health` runs forever on a schedule; `deploy-smoke` runs **once,
right after deploy**, and is allowed to be slower (a few seconds of DB
queries are fine post-deploy, not fine every 15 min).
