# Nexid Biometrics client: Python 3.10+

```bash
pip install -e .
NEXID_URL=… NEXID_TOKEN_URL=… NEXID_CLIENT_ID=… NEXID_CLIENT_SECRET=… python example.py face.jpg
```

```python
client = NexidBiometricsClient(url, ClientCredentialsTokenProvider(token_url, client_id, secret, ["biometrics.verify"]))
r = client.modality(Modality.FACE).verify(subject_id, Capture([Image.from_file("face.jpg")], source="Camera"))
```

Responses are the API's JSON as dicts (camelCase). Errors are `NexidApiError`.

See [../README.md](../README.md) for the shared contract, authentication rules and the mock gateway.
