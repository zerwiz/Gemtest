# Changelog

## [Unreleased]

### Added

- Product knowledge base (`systems/social-content-service/data/products.json`).
- Gemini-based content generator (`content_generator.py`).
- Product selector: sequential, random, manual by ID (`product_selector.py`).
- Social publishers: Instagram (Graph API), X (Twitter v2), LinkedIn (`publishers/`).
- Orchestration CLI `run.py` with `--draft-only`, `--product-id`, platform toggles.
- Boot layer: `boot/main.sh`, `boot/env-loader.sh`, `boot/services.yaml`.
- Config template `configs/dev.env.example`.
- Docs: PLANNING.md, ARCHITECTURE.md, API_MAP.md.

### Notes

- Use `--draft-only` or human review before enabling live publish.
- Store all API keys and tokens in environment; never commit real secrets.
