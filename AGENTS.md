# Migration guardrails

1. Treat `legacy/arslan-frontend/` as the visual and interaction source of truth.
2. Do not redesign, restyle, simplify, or remove existing frontend features.
3. Prefer Jinja-rendered HTML plus vanilla JavaScript. Retain React only if a demonstrated requirement cannot be met cleanly otherwise, and document the exact reason first.
4. Preserve the original backend business invariants, transaction boundaries, permissions, response semantics, and database constraints.
5. Consolidate Haris and Yousaf modules into one Flask app while preserving attribution in `CONTRIBUTORS.md`.
6. Do not treat placeholder pages or demo login as completed production functionality.
7. Design for Vercel's ephemeral function filesystem: database and uploaded files must use persistent external services.
8. Add tests alongside each migrated feature; do not declare a module complete until behavior is verified.
