# Contributing to GurenLagun

Thanks for helping improve **GurenLagun**!

## Architecture Rules
- Single-process modular skeleton (`core/`) + pluggable organs (`organs/{avatar, console, ide_bridge, autopilot, host_link}`).
- Zero telemetry, zero hidden code, zero hardcoded personal paths or secrets.
- Every optional visual feature (avatar, animations, tooltips) must be toggleable via `core/settings.py` & `profiles/`.
- Keep internal names strictly aligned with `GurenLagun`.

## Local Checks
```powershell
python -m unittest discover -s tests -v
python run.py --check
```

## Pull Requests
1. Keep changes minimal and scoped to a single organ or core module.
2. Add or update unit tests in `tests/`.
3. Never commit `data/`, `tmp/`, `dist/`, `build/`, `.env*`, or local binaries.
