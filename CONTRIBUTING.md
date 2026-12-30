# Contributing to OpticsFlow

Start from an up-to-date main branch and use a short-lived branch for one change. Explain the problem, expected behavior and how to reproduce it. Add a failing regression test before fixing a defect.

Use Python 3.12 or 3.14 and run these checks from the repository root.

```bash
python3 -BS -W error::ResourceWarning -m unittest discover -s tests -v
git diff --check
docker compose config --quiet
bash scripts/check-docker.sh
```

See the [development guide](docs/DEVELOPMENT.md) for prerequisites. Report checks you could not run. Keep domain rules independent of HTTP and SQLite. Record significant design decisions in docs/decisions.

Use synthetic data and temporary databases. Review staged files and Office metadata. Never submit real invoices, customer details, credentials, business data or unredacted screenshots. Preserve the label geometry and verify PDF and ZPL references when changing rendering.

Open a pull request against main with the motivation, scope, test evidence and migration or rollback notes. Keep unrelated changes separate.
