# Shared Neovim plugin rules

These rules apply to the mapped Neovim plugin repositories. They override conflicting global instructions, while each repository's project-specific rules override conflicting rules here. Preserve all compatible broader rules.

- Preserve documented public APIs and existing runtime behavior unless the user explicitly requests a breaking change.
- Keep one guarded `plugin/<name>.lua` bootstrap; reusable behavior belongs under `lua/<name>/`.
- `setup()` must remain safe when called again with user options.
- Keep Lua 5.1/LuaJIT compatibility and the repository's stated minimum Neovim version.
- Do not mutate caller-owned option tables unexpectedly.
- Timer, request, window, autocmd, and scheduled-callback cleanup must be safe and idempotent; delayed callbacks revalidate objects.
- Use existing local dependencies and abstractions before adding code or dependencies.
- Keep a committed `.luarc.json.example` for LuaLS (LuaJIT runtime, Neovim/Luv types) and an identical local `.luarc.json` ignored by Git. Update the example when project diagnostics or runtime requirements change; never commit the local file.
- Keep `stylua.toml`, `selene.toml`, and `Makefile` targets `fmt`, `fmt-check`, `lint`, `test`, `health`, and `check`. Use `column_width = 100` and `collapse_simple_statement = "Never"` in Stylua; preserve each repository's existing indentation style. Prefer multiline tables for meaningful state/config records with several fields, and blank lines between setup, validation, work, and cleanup; leave small argument tables and connected branches compact. Do not insert blank lines mechanically or fight StyLua's stable output. Run `make check` as the authoritative aggregate (format check, lint, tests, health); use narrower targets only while debugging. Run the project's formatter before checking changed Lua files and fix lint findings rather than silencing them without cause.
- Keep `README.md` and `README.zh-CN.md` in sync for installation, setup, public behavior, limits, and verification. Change both when user-facing behavior or examples change; preserve project-specific documentation requirements.
- Add focused headless coverage for non-trivial lifecycle, parser, storage, or layout changes. Manually verify terminal UI behavior that headless tests cannot prove.
- Do not commit generated files, local `.luarc.json`, `.pi/`, credentials, histories, caches, or unrelated user configuration.
