# e2e-browser probe

Drives a scripted user flow through `gsd-browser` (the Rust CDP CLI at
`/usr/local/bin/gsd-browser`) and asserts that each step lands as
expected. Use this when an HTTP probe isn't enough — e.g. a marketing
page hydrates client-side, or a flow requires a real cookie / login.

## What it can do

- Navigate to any number of URLs in sequence.
- Click selectors, fill inputs, wait for selectors / network idle.
- Assert a final selector exists and contains a substring.
- Capture a screenshot per step into `runs/<timestamp>/` for debugging.

## Files

- `probe.py` — wraps `gsd-browser` and walks the steps from `config.yaml`.
- `config.example.yaml` — template config; copy and adapt per project.

## Run

```bash
cd probes/e2e-browser/
cp config.example.yaml config.yaml
python3 probe.py
```

Exits 0 when every step passes, 1 otherwise. Per-step screenshots and
the gsd-browser stderr go to `runs/<iso-timestamp>/`.

## Schedule

Daily is usually enough for marketing flows; hourly for checkout-style
flows. Keep step count <10 to stay under typical CI/headless-Chrome
budgets.
