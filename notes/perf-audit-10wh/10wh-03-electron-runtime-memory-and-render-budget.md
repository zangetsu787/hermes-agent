# 10WH — Electron memory/rendering

Rank #3 · Win M · Risk Medium

Electron 1.58-1.72 GB RSS, 136-194% CPU during turn; renderer 462-530 MB @ 56-65%; GPU 170-251 MB; 3.55 MB browser-transport preload (89% of 4 MB preload graph); 25 Hz streaming commit; major render paths already optimized (content-visibility/memo). Propose lazy-load chunk, adaptive commits, heap-profile budget.