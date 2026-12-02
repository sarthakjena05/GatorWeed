# GatorWeed

A multimedia expert system for identifying common Gainesville lawn weeds: **Dollarweed**, **Florida betony**,
**Chamberbitter** and **Crabgrass**. UF CIS4930, Fall 2026.

The user uploads a close-up and a wide photo, which are checked for quality (resolution, sharpness and
brightness, using OpenCV and Pillow). The user then answers a short botanical questionnaire. A forward-chaining,
rule-based inference engine with certainty factors combines the answers. It returns an identification, a
discriminating follow-up question, or "unable to identify", with a full explanation of the rules that fired.

## Quick start
```bash
python -m pip install -r requirements.txt
python app.py            # open http://127.0.0.1:5000
python -m pytest -q
```

## Team
- Sarthak Jena: expert system and backend
- Rushil: frontend and multimedia

See `CLAUDE.md` for the project rules, `docs/api_contract.md` for the API, and `CONTRIBUTING.md` for the workflow.
