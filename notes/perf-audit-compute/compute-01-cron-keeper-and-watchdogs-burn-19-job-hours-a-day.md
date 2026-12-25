# COMPUTE WINS #1 — Cron waste

Rank #1 · Win size XL · Risk Low

- `first-ember-swarm-keeper` (`*/10`, agent LLM cron): 24 h → 44 runs / 42 failed / **903 job-min (15.0 h)** / **2.05 M prompt tokens**; 7 d → 667 runs / **1.38 B prompt tokens**.
- `Leviathan` (5 min), `hindsight` (20 min), `audio watchdog` (2 min): 24 h → 922 runs, 276 failed, 258 job-min (4.3 h), 922 spawns.
- Proposed: pause keeper, fix/pause Leviathan + hindsight, audio → 10 min (643→~144 spawns/day), add `auto-pause after 3 consecutive failures`.
- Sources: `~/.hermes/cron/executions.db`, `~/.hermes/cron/jobs.json`, `cron/scheduler.py`.
- Measured by runtime-background lane (findings X1, X2).