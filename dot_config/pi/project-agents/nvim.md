# Neovim configuration: toolchain rules

These rules apply when a change touches `lua/toolchain`, its integrations, or its tests. Read `docs/toolchain.md` before changing declarations or aggregation.

## Ownership

- `init.lua`: thin public API exposed through `require("toolchain")`; `setup()` enables LSP and `setup_debug(opts)` registers DAP declarations.
- `lang/specs/*.lua`: language relationships: filetypes, formatters, linters, lint_filetypes, LSP, Treesitter and debug adapters.
- `lang/init.lua`: language aggregation and on-demand LSP enabling.
- `format/init.lua`, `format/specs/*.lua`: `FormatSpec.formatter` overrides and Conform availability conditions.
- `lint/init.lua`, `lint/specs/*.lua`: `LintSpec.linter` overrides and nvim-lint availability conditions.
- `debug/init.lua`, `debug/specs/*.lua`: shared adapters, default configurations, language additions/replacements, registration and project launch configuration resolution.
- `debug/context.lua`: language-independent roots, executable lookup, prompts and validation. Language markers, interpreter selection and protocol port defaults belong in the relevant specs.
- `mason.lua`: explicit runtime-name/package mapping, per-filetype installation requirements, deduplication and `extra_packages` (empty by default).
- `specs.lua`: deterministic automatic discovery and validation; no manual indexes.

LSP commands, roots and settings remain in top-level `lsp/<name>.lua`. Treesitter install/start behavior remains in its plugin configuration. UI and keymaps belong in `lua/plugins/debug.lua`, using nvim-dap-view's native lifecycle. Do not implement DAP sessions, test or coverage frameworks here.

## Specification Rules

- Language specs require a non-empty array of filetype strings; optional tool fields are arrays. Use `lint_filetypes` only to narrow lint execution.
- Formatter and linter conditions remain independent from similarly named LSP root rules.
- `debug = { "gdb" }` uses shared defaults. `{ adapter = "gdb", configurations = {...} }` appends; `defaults = false` explicitly replaces defaults. Do not merge by display name.
- Debug specs define native adapter tables/factories, default configurations, and optionally a DAP `type` distinct from the spec ID. Shared adapters must register once, with isolated per-filetype configuration tables.
- Preserve user DAP entries and initialization idempotency. `override = true` explicitly replaces registered conflicts; `launch_json = false` restores the prior native provider.
- Every `.lua` in each `specs/` directory must be valid. Keep helpers, tests and templates elsewhere. Invalid specs must identify their source clearly.
- Never hard-code project paths. Resolve roots without requiring LSP startup.
- Add explicit Mason mappings for tools requiring automatic installation. GDB is system-provided; unmapped tools remain usable through native configuration/PATH.
- Use English types and code comments. Add no extra Neovim debug dependencies without authorization.

## Where to Change Things

- Language/filetype/tool relationships: `lang/specs/<language>.lua`.
- Formatter condition/override: `format/specs/<tool>.lua`.
- Linter condition/override: `lint/specs/<tool>.lua`.
- Shared adapter startup/default configurations: `debug/specs/<adapter>.lua`.
- Language-specific debug configurations: the language spec.
- Mason mappings and auxiliary packages: `mason.lua`.
- UI lifecycle and debug keys: `lua/plugins/debug.lua`.

## Verification

Preserve and run these commands:

```sh
stylua --check lua/toolchain lua/plugins/highlight/treesitter.lua lua/sources/language.lua
git diff --check
nvim --headless -u NONE \
  '+lua vim.opt.rtp:prepend(vim.fn.stdpath("config"))' \
  '+lua local tc=require("toolchain"); assert(#tc.lang.source_items() > 0); assert(tc.get_formatter_configs().prettier); print("toolchain specs passed")' \
  '+qa!'
nvim --headless -u NONE -l tests/toolchain_regression.lua
nvim --headless -u NONE -l tests/toolchain_debug.lua
```

Debug tests require nvim-dap and nvim-dap-view in the default lazy data directory. They check sharing, multiple adapters, additions/replacements, isolation, user entries, idempotency, cancellation, missing tools, Mason, project switching, UI APIs and multi-session close guards.

For installed adapters, use `tests/debug_session.lua` with `TOOLCHAIN_DEBUG_LANGUAGE`, `TOOLCHAIN_DEBUG_SOURCE`, `TOOLCHAIN_DEBUG_PROGRAM` and `TOOLCHAIN_DEBUG_LINE`. Optional `TOOLCHAIN_DEBUG_CONFIG` selects the configuration and `TOOLCHAIN_DEBUG_MODE=exec` launches a prebuilt Go binary. The harness checks a real breakpoint, continue, termination and UI lifecycle. Keep C and Go fixtures in separate directories.

Distinguish static checks, mocked/headless aggregation checks, adapter startup and full live sessions. Do not install missing tools solely for testing. Verify affected formatter/linter/LSP/Treesitter behavior as applicable; see the known limits in `docs/toolchain.md`.
