# 10WH — SQLite synchronous default

Rank #1 (notes) · Win M · Risk Medium

Live DBs: WAL + synchronous=2 (FULL) from compile-time default (nothing sets PRAGMA synchronous off-Darwin when config unset).
- 90 KB insert+commit: FULL 8.6 ms median vs NORMAL 1.1 ms → 7.8× (OFF 1.4 ms).
- 6 concurrent writers p50 5.7 → 1.6 ms.
- ~90 `writer mutex unavailable ... held 2.1 s p50 / 34.1 s p90` warnings.
Propose: default synchronous=NORMAL on non-macOS when unset (config override + macOS FULL floor unchanged); update the pragma test.
Not applicable: slow network / dropped connection. Huge account = 484 MB, 43,064 msgs.