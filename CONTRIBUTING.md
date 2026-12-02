# Contributing

1. Branch from `main`: Sarthak uses `feature/expert-engine`, Rushil uses `feature/multimedia-ui`.
2. Only edit files you own (see the ownership table in `CLAUDE.md`). Ask in chat before touching the other person's files.
3. Changes to the API contract: open a small PR against `main` that edits `docs/api_contract.md`. Both developers approve.
4. Before pushing, run `python -m pytest -q`. Every test must pass.
5. Open a PR to `main`. The other developer reviews it. Merge with "Create a merge commit". No force-pushes.
6. Media assets must be licensed for reuse. Record the source, author and license of each one in `static/images/ATTRIBUTION.md`.
