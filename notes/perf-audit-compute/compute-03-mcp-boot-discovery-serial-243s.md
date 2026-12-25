# 10WH — MCP boot discovery

Rank #3 · Win L · Risk Medium

Boot 20:53:51→20:58:02 = 243.8 s serial discovery over 6 profiles (default 9.57, amane 8.68, architect 17.09, builder 18.04, strategist 89.27, verifier 101.12 s). strategist/verifier have no mcp_servers yet wait ~90-101 s ≈ full lock retry budget (`_MCP_DISCOVERY_LOCK_RETRY_DELAY_S=0.5`). 20 boots/7d. See gateway/run.py:1724-1749, tools/mcp/manager.py:604.