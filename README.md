# UUIDForge 🔨 — Universal ID Generator for MCP

**Generate, validate, analyze, and compare every major ID format — all from your AI assistant or IDE.**

---

## 🛠️ Tools

| Tool | Description |
|------|-------------|
| `uuid_generate` | Generate UUIDs (v4, v7), ULIDs, NanoIDs, Snowflake, Short UUIDs, ObjectIds, CUIDs |
| `uuid_validate` | Auto-detect and validate any ID format — UUID, ULID, NanoID, Snowflake, ObjectId |
| `uuid_analyze` | Parse an ID to extract version, timestamp, worker ID, sequence, and other metadata |
| `id_bulk_generate` | Generate one of each requested ID type side-by-side for comparison |
| `id_info` | Full reference — formats, lengths, sortability, uniqueness, and use cases |

## 🏗️ Installation

### With MCP-compatible client (Claude, VS Code, etc.)

Add to your MCP configuration:

```json
{
  "mcpServers": {
    "uuidforge": {
      "command": "python",
      "args": ["-m", "pip", "install", "mcp"]
    }
  }
}
```

Then clone and run:

```bash
git clone https://github.com/Rumblingb/uuidforge.git
cd uuidforge
pip install -r requirements.txt
python server.py
```

### Deploy on Smithery

[![Deploy on Smithery](https://smithery.ai/serve/@agentpaylabs/uuidforge)](https://smithery.ai/server/@agentpaylabs/uuidforge)

## 💰 Pricing

| Tier | Price | Limit |
|------|-------|-------|
| **Free** | $0 | 50 calls/month |
| **Pro** | **$5/month** | Unlimited calls |
| **Pro Key** | `PROL_AGENTPAY_DEMO` | Testing |

[⬆️ Upgrade to Pro](https://buy.stripe.com/your-link-here)

## 🚀 Usage Examples

### Generate a UUID v7 (time-sortable)

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "tools/call",
  "params": {
    "name": "uuid_generate",
    "arguments": {
      "type": "uuidv7"
    }
  }
}
```

**Response:**
```json
{
  "result": {
    "type": "uuidv7",
    "count": 1,
    "ids": ["018f3a6e-4b7c-7a00-8000-123456789abc"]
  }
}
```

### Validate any ID

```json
{
  "name": "uuid_validate",
  "arguments": {
    "value": "01ARZ3NDEKTSV4RRFFQ69G5FAV"
  }
}
```

**Response:**
```json
{
  "result": {
    "valid": true,
    "type": "ulid"
  }
}
```

### Bulk generate for comparison

```json
{
  "name": "id_bulk_generate",
  "arguments": {
    "types": ["uuidv4", "uuidv7", "ulid", "nanoid", "snowflake"]
  }
}
```

### Generate 10 NanoIDs

```json
{
  "name": "uuid_generate",
  "arguments": {
    "type": "nanoid",
    "count": 10,
    "size": 12
  }
}
```

## 🏛️ Architecture

```
┌─────────────┐     JSON-RPC 2.0     ┌────────────────┐
│  AI Client  │ ◄───── stdio ──────► │  UUIDForge     │
│  (Claude,   │                      │  MCP Server    │
│   VS Code,  │                      │                │
│   Cursor)   │                      │  uuid_generate │
└─────────────┘                      │  uuid_validate │
                                     │  uuid_analyze  │
                                     │  id_bulk_gen   │
                                     │  id_info       │
                                     └────────────────┘
```

## ⚠️ Error Handling

The server follows the MCP error-as-result pattern. Errors are returned as structured JSON:

```json
{
  "error": "Unknown ID type: mytype. Supported: uuidv4, uuidv7, ulid, nanoid, snowflake, shortuuid, objectid, cuid"
}
```

| Error | Cause |
|-------|-------|
| `Unknown ID type` | Invalid `type` parameter in `uuid_generate` |
| `value is required` | Missing `value` in `uuid_validate` or `uuid_analyze` |
| Rate limit error | Free tier exceeded (50 calls/month) |
| `Method not found` | Unknown MCP method called |

## 📦 Supported ID Formats

| Format | Bits | Sortable | Example |
|--------|------|----------|---------|
| UUID v4 | 128 | No | `550e8400-e29b-41d4-a716-446655440000` |
| UUID v7 | 128 | ✅ Yes | `018f3a6e-4b7c-7a00-8000-123456789abc` |
| ULID | 128 | ✅ Yes | `01ARZ3NDEKTSV4RRFFQ69G5FAV` |
| NanoID | ~128 (variable) | No | `V1StGXR8_Z5jdHi6B-myT` |
| Snowflake | 63 | ✅ Yes | `1798852822150496256` |
| Short UUID | variable | No | `a1B2c3D4` |
| ObjectId | 96 | ✅ Yes | `507f1f77bcf86cd799439011` |
| CUID | ~128 | ✅ Yes | `cjld2cjxh0000qzrmn831i7rn` |

## 📄 License

MIT — see [LICENSE](LICENSE).
