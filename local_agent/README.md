# Local PC Agent (`local_agent/`)

Modular, Windows-first local telemetry and allowlisted action service for AssistantOS.

## Security Model
- **Loopback Only**: Binds strictly to `127.0.0.1` (default port `8765`), never `0.0.0.0`.
- **Pairing Token**: Requires `X-Agent-Token` matching the runtime server token (never embedded in frontend JavaScript).
- **Origin Validation**: Rejects browser origins outside `127.0.0.1` / `localhost` (`403 Forbidden`).
- **Least Privilege**: Read-only system/process telemetry by default; actions are strictly allowlisted (`open_app`, `open_url`, `open_folder`, `refresh_metrics`, `get_system_info`).
- **Process Safety**: System-critical Windows processes and cross-user processes cannot be terminated; user-owned process termination requires explicit `confirm=true` plus live PID + process name revalidation.

## Manual Launch (Optional)
```bash
python -m local_agent.server
```
Or pair/start directly from the authenticated PC Monitoring page (`Connect Agent`).
