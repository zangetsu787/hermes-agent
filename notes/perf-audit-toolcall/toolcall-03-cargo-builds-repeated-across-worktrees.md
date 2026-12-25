# TOOL CALL WINS #3 — Cargo build dedupe / lock waits

Rank #3 · Win L · Risk Medium

terminal 145,127s; 51 calls >300s = 20,737s; 5 lock-wait failures 1,654s; same build 3x in one session. Shared target dir + cargo_slots lock. Acquire lock before spawn, dedupe identical builds, prefer check/targeted build. (LT2)