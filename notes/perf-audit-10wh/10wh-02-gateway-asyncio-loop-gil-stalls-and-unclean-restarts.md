# 10WH — Gateway loop GIL stalls

Rank #2 · Win L · Risk High

1,957 GIL-stall events in gui.log (median 9.4s, p90 28.3s; today 11 / ~93s / max 18.5s). gateway-exit-diag: 411 starts / 136 unclean (33%); 16 relay errors today from 2 unclean. Gateway has 196-205 threads, 60-165% CPU. Propose: lag watchdog with stack, move turn work off loop, fix named stall sources.