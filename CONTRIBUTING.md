# Contributing

Thanks for helping! This project is used for real productions, so changes must stay safe and honest.

## Rules
1. **Safety first:** never write to existing CapCut projects, never change footage, never commit private media, brand
   data, personal paths, tokens or account names. Use `studio_config.py` for paths and profiles for brand values.
2. **Facts:** nothing may invent routes, places, prices or hours. Keep the L1/L2/L3 tiers (`effects-palette.md`).
3. **Honest status:** if something cannot be verified automatically, QA must say UNVERIFIED; update
   `docs/CAPABILITIES.md` in the same PR.
4. **Tests:** `python3 -I tests/test_portable.py` and `zsh tests/e2e.sh` must pass locally (CI runs both on macOS).

## Workflow
Fork or branch (`feat/…`, `fix/…`, `docs/…`) → commits with clear messages → PR to `main` using the template →
at least one maintainer review → squash merge. Maintainers tag releases (`vX.Y.Z`, see `docs/DEVELOPMENT.md`).

## Good first issues
Docs translations, more QA checks with tests, new design-kit components, styles documented with real (licensed) examples.

By contributing you agree your contribution is licensed under the MIT License.
