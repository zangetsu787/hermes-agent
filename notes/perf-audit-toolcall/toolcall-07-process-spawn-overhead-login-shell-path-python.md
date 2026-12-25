# TOOL CALL WINS #7 — Process spawn overhead

Rank #7 · Win M · Risk Low

bash -lc 1,978ms vs --noprofile --norc 135ms (14.6x) from /etc/profile MSYS helpers; PATH 4,695 chars/96 entries → 297ms vs 79ms (3.8x); python -c 291ms vs execute_code kernel ~20ms; cmd /c 95ms. Use non-login shells, dedupe PATH, prefer execute_code. (TL1/TL5/TL7)