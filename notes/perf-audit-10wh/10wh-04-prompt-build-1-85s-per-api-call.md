# 10WH — prompt_build cost

Rank #4 · Win M · Risk Medium

prompt_build p50 1.85s, p90 7.4s, p95 13.0s, p99 90.5s, max 124.5s (n=1,078); 20,615 calls -> ~10.6h. Weak corr with input tokens (0.075). Contains system prompt/skills build, tool snapshot (check_fn TTL 30s), turn-start DB persist, compaction, memory prefetch. Instrument sub-phases then cache/offload.