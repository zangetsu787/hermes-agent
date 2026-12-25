# TOOL CALL WINS #1 — Local tool orchestration overhead

Rank #1 · Win XL (potential 10-50x) · Risk Medium

read_file p50 4.26-5.47s (19,087 calls / 48.9h) vs 0.47ms raw 1MB read; write_file 6.9s; patch 9.6s; skill_view 0.33-2.0s; fastsh 0.59-1.14s vs 1.03ms server; echo hi terminal 7.96s under load. Middleware/gaurds/checkpoints + GIL/CPU saturation. Instrument stages, cache gateway-lifecycle probe, fast-path file tools.