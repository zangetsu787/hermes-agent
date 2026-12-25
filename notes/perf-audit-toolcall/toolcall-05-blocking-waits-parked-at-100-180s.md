# TOOL CALL WINS #5 — Blocking waits at 100-180s

Rank #5 · Win M · Risk Low

process_manage 63 calls >=100s = 10,613s (spikes 180s); fastsh session 37 >=100s = 5,835s (spikes 170s); 13x 420s batch deadlines. Slice waits <=30s; use notify_on_complete. (LT4)