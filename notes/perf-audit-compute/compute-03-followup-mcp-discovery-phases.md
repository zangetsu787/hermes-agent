# COMPUTE WINS #3 follow-up — boot MCP discovery: phase timings + no-server short-circuit

Follow-up to compute-03 (2026-12-25: serial 243.8 s boot discovery across 6 profiles). Measured
2026-12-28 on Hermes Desktop Canary 26.1228.6.5539 (payload ref ad9875b) against upstream `main`
8b099e15. Code: NousResearch/hermes-agent PR #178221 (branch `perf/mcp-discovery-attribution`).

## What upstream already changed

`gateway/run_mcp_startup.py` + `hermes_cli/mcp_startup.py` now run each profile's discovery beside
the gateway start (off the readiness path), 4 profiles at a time. The Dec 25 serial 243.8 s boot does
not exist on that build.

## What still cost time (gateway.log, 6 profiles: default, amane-next, builder, architect, strategist, verifier)

- Warm boot 11:02: default 2.39 s, amane-next 2.96, builder 3.02, architect 2.85, strategist 1.80,
  verifier 1.48 → 4.5 s wall.
- First boot after an app update, 12:58 (cold disk): default 52.85, amane-next 46.55, builder 30.50,
  architect 32.50, strategist 27.68, verifier 25.05 → 59 s wall.
- builder / architect / strategist / verifier have **no `mcp_servers` entry**, yet every pass still
  paid for `_load_mcp_config()` → `_portable_mcp_servers()` → `discover_plugins()` (a full
  per-profile plugin sweep, warm 1.4–1.9 s) before reaching `if not servers: return []`. No plugin on
  this machine declares a portable MCP server. No lock wait was involved: the lock is taken after
  that check.
- default has 14 `mcp_servers`, only 2 enabled (`playwright`, `fastsh`); all 14 were handed to
  `register_mcp_servers()`, and the SDK import + discovery lock were taken even for an all-disabled
  config.

## Fix (PR #178221)

1. Per-profile summary line now names the phases: `scope`, `recall`, `config` (with `plugins`
   inside), `sdk`, `lock`, `connect` — context-local recorder
   (`hermes_cli.mcp_startup.record_discovery_phases` / `discovery_phase`), no-op outside the gateway.
2. Raw-config probe (`mcp_startup._has_configured_mcp_servers`) before `_load_mcp_config()`: no
   `mcp_servers` entry and no enabled plugin declaring a portable MCP server → return before the
   plugin sweep and SDK import.
3. Disabled servers are dropped right after `_load_mcp_config()` (and the `--toolsets` filter) and
   before `_ensure_mcp_sdk()`, the lock and registration.

## Measured offline (6-profile, 4-concurrent harness in one process, real profile configs, connects stubbed, back-to-back)

| profile | `mcp_servers` | before (s) | after (s) |
|---|---|---|---|
| default | yes (2 of 14 enabled) | 1.65 | 0.87 |
| amane-next | yes (3 enabled) | 3.00 | 1.61 |
| builder | none | 3.40 | 0.49 |
| architect | none | 3.40 | 0.49 |
| strategist | none | 2.44 | 0.12 |
| verifier | none | 2.12 | 0.12 |

Whole 4-slot batch wall: 5.12 s → 1.61 s (3.2×); the no-server passes 7–20× shorter (what remains is
the raw-config/manifest probe itself).

Tests: new `tests/tools/mcp/test_mcp_discovery_boot_cost.py` (6); 40 passed across
`test_boot_mcp_availability` + `test_mcp_pure_contracts` + `test_catalog_look_after_ready` + new file;
full `tests/tools/mcp`: 206 passed, 4 skipped, 16 failed — the same 16 fail on unpatched upstream
`main` in this local environment (child test servers resolve an older `mcp` package from user-site,
mTLS cert, Windows chmod).

## Open after #178221

- The phase line will show what remains on the next cold boot; default/amane-next still load the
  plugin sweep inside `_load_mcp_config()` even though no enabled plugin declares portable MCP servers.
