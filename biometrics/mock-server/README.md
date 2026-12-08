# Mock gateway

A contract mock of the Nexid Biometrics gateway for developing and testing clients without the platform,
models or a database. Standard-library Python 3.10+.

```bash
python3 mock_server.py --port 8080          # http://127.0.0.1:8080
```

- Same paths, multipart fields, camelCase JSON, string enums, status codes and problem details as the real API.
- Any bearer token is accepted; `POST /connect/token` issues one for the client-credentials samples.
- Matching is deterministic: identical image bytes match (score 0.93); anything else does not (0.12).
- In-memory and single-process. Not a biometric engine.
