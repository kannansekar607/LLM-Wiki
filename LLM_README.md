# Azure OpenAI — setup and invocation

This folder contains a small Python project to verify connectivity to Azure OpenAI (chat completions) and to reuse the same pattern in your own code.

## Prerequisites

- Python 3.8 or newer
- An Azure OpenAI resource with a **deployment** (e.g. `gpt-4.1`) and an **API key**
- The **endpoint** base URL (from Azure Portal: *Azure OpenAI* → *Deployments + Endpoint*). It looks like `https://<resource-name>.openai.azure.com/` — use the base URL only, not the full `/openai/deployments/...` path.

## 1. Install dependencies

From this directory:

```powershell
pip install -r requirements.txt
```

Equivalent one-liner:

```powershell
pip install openai python-dotenv
```

## 2. Configure credentials (`.env`)

Create or edit `.env` in the project root with:

| Variable | Description |
|----------|-------------|
| `AZURE_OPENAI_ENDPOINT` | Base endpoint URL, with trailing slash (e.g. `https://bc-openai-rg.openai.azure.com/`) |
| `AZURE_OPENAI_API_KEY` | Key from *Deployments + Endpoint* (or Keys blade) |
| `AZURE_OPENAI_DEPLOYMENT` | **Deployment name** in Azure (must match the deployment you use in the portal) |
| `AZURE_OPENAI_API_VERSION` | API version string (e.g. `2025-01-01-preview`; must be supported by your resource) |

Example (replace placeholders with your values):

```env
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/
AZURE_OPENAI_API_KEY=your-api-key-here
AZURE_OPENAI_DEPLOYMENT=gpt-4.1
AZURE_OPENAI_API_VERSION=2025-01-01-preview
```

Do not commit `.env` to source control if it contains secrets. Add `.env` to `.gitignore` if you use Git.

## 3. Test the connection

```powershell
python test_connection.py
```

The script runs three checks: a simple completion, a short multi-turn exchange, and a streamed response. If configuration is wrong, the error message from the API is printed to help you fix endpoint, key, deployment name, or API version.

## 4. Invoking the model in your own code

Use the official `openai` package with `AzureOpenAI`. Load settings from environment variables (or `.env` via `python-dotenv`) the same way as `test_connection.py`.

**Create the client:**

```python
from openai import AzureOpenAI

client = AzureOpenAI(
    azure_endpoint="https://your-resource.openai.azure.com/",
    api_key="your-api-key",
    api_version="2025-01-01-preview",
)
```

**Chat completion (non-streaming):**

```python
response = client.chat.completions.create(
    model="your-deployment-name",  # same as AZURE_OPENAI_DEPLOYMENT
    messages=[
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "Your question here."},
    ],
    max_completion_tokens=500,
    temperature=0.7,
)

print(response.choices[0].message.content)
```

**Streaming:**

```python
stream = client.chat.completions.create(
    model="your-deployment-name",
    stream=True,
    messages=[{"role": "user", "content": "Hello."}],
)

for chunk in stream:
    if chunk.choices:
        print(chunk.choices[0].delta.content or "", end="", flush=True)
```

For multi-turn chat, append each assistant reply and the next user message to the `messages` list and call `create` again with the full history.

## Files in this project

| File | Purpose |
|------|---------|
| `requirements.txt` | Python dependencies |
| `.env` | Local credentials (not committed) |
| `test_connection.py` | Runnable tests for basic, multi-turn, and streaming calls |

## Troubleshooting

- **401 / authentication errors** — Check `AZURE_OPENAI_API_KEY` and that the key is for the correct resource.
- **404 on deployment** — `AZURE_OPENAI_DEPLOYMENT` must exactly match the deployment name in Azure (not necessarily the model name alone).
- **400 on API version** — Try an API version listed in the [Azure OpenAI REST API documentation](https://learn.microsoft.com/azure/ai-services/openai/reference) for your operation.
