# Style Guide

- **Repo structure:** Follow the root layout (boot, systems, configs, docs, scripts, tests). No duplicate folders.
- **Documentation:** Every major directory and service has a README (purpose, setup, usage).
- **Secrets:** Never hardcode API keys or tokens; use environment variables or gitignored env files.
- **Python:** Prefer type hints and small modules; keep publishers in `publishers/` with a common result type.
- **APIs:** Do not change endpoints, ports, or integrations without explicit instruction; document in API_MAP.md.

## Dashboard UI (mobile-friendly)

All user-facing UIs (e.g. admin-dashboard) must be **mobile-friendly** and work on phones and tablets:

- **Viewport:** Use `<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover" />` and avoid horizontal scrolling.
- **Touch targets:** Buttons and links should have a minimum tap area of about 44×44px for fingers.
- **Layout:** Use fluid widths, `max-width: 100%` on images and inputs, and let button groups wrap (`flex-wrap`) on small screens.
- **Typography:** Use `clamp()` or relative units so text remains readable on small screens; avoid font sizes below ~14px for body text.
- **Safe areas:** Respect `env(safe-area-inset-*)` for notched devices so content is not hidden.
- **Inputs:** Use at least `font-size: 16px` on text inputs to avoid iOS zoom on focus.

See `systems/admin-dashboard/index.html` for the reference implementation.
