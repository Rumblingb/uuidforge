#!/usr/bin/env python3
"""UUIDForge — UUID v1/v4/v7, ULID, NanoID, Snowflake ID generation + validation MCP server.

Tools:
- uuid_generate: Generate UUIDs (v4, v7), ULIDs, NanoIDs, Snowflake IDs
- uuid_validate: Validate UUIDs and other ID formats
- uuid_analyze: Parse and analyze an ID for version/timestamp info
- id_bulk_generate: Bulk generate multiple IDs at once
- id_info: Info about supported ID types and formats
"""

import asyncio
import json
import math
import os
import random
import secrets
import string
import sys
import time
import uuid as _uuid
from collections import defaultdict
from typing import Any


# ──────────────────────────── Configuration ────────────────────────────

RATE_LIMIT_FREE = 50
PRO_KEY = "PROL_AGENTPAY_DEMO"
STRIPE_LINK = "https://buy.stripe.com/your-link-here"
USAGE_COUNTER: dict[str, int] = defaultdict(int)
PRO_USERS: set[str] = set()


def check_rate_limit(client_id: str | None) -> str | None:
    """Return error message if rate-limited, None otherwise."""
    if client_id and client_id in PRO_USERS:
        return None
    cid = client_id or "anonymous"
    if USAGE_COUNTER[cid] >= RATE_LIMIT_FREE:
        return f"Free tier limit of {RATE_LIMIT_FREE} calls reached. Upgrade at {STRIPE_LINK}"
    USAGE_COUNTER[cid] += 1
    return None


# ──────────────────── ID Generation Functions ─────────────────────

def _generate_uuidv4() -> str:
    """Generate a standard random UUID v4."""
    return str(_uuid.uuid4())


def _generate_uuidv7() -> str:
    """Generate a UUID v7 (time-ordered + random) per RFC 9562."""
    # UUID v7: 48-bit Unix ms timestamp | 74-bit random
    timestamp_ms = int(time.time() * 1000)
    # Build the 128-bit value
    # Bytes 0-5: timestamp (48 bits)
    # Byte 6: version (4 bits) + high 4 bits of random
    # Bytes 7-15: random (62 bits) + variant (2 bits)
    rand_a = secrets.randbits(12)
    rand_b = secrets.randbits(62)

    # Timestamp: high 32 bits, low 16 bits
    time_high = (timestamp_ms >> 16) & 0xFFFFFFFF
    time_mid = timestamp_ms & 0xFFFF

    # Version = 7, shifted left by 12 bits for the time_hi_and_version field
    time_hi_and_version = (7 << 12) | rand_a
    # Variant = 10xx xxxx (RFC 4122)
    clock_seq_hi_and_reserved = 0x80 | ((rand_b >> 56) & 0x3F)
    clock_seq_low = (rand_b >> 48) & 0xFF
    node = rand_b & 0xFFFFFFFFFFFF

    result = (
        f"{time_high:08x}-{time_mid:04x}-{time_hi_and_version:04x}"
        f"-{clock_seq_hi_and_reserved:02x}{clock_seq_low:02x}"
        f"-{node:012x}"
    )
    return result


def _generate_ulid() -> str:
    """Generate a ULID (Universally Unique Lexicographically Sortable Identifier)."""
    # ULID: 10-character Crockford Base32 timestamp + 16-character random
    # Timestamp is Unix timestamp in milliseconds
    timestamp_ms = int(time.time() * 1000)
    crockford = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"

    def _encode_crockford(value: int, length: int) -> str:
        result = []
        for _ in range(length):
            result.append(crockford[value & 0x1F])
            value >>= 5
        return "".join(reversed(result))

    # Encode timestamp (48 bits, 10 chars)
    ts_encoded = _encode_crockford(timestamp_ms, 10)
    # Encode random (80 bits, 16 chars)
    random_val = secrets.randbits(80)
    rand_encoded = _encode_crockford(random_val, 16)

    return ts_encoded + rand_encoded


def _generate_nanoid(size: int = 21) -> str:
    """Generate a NanoID (compact URL-safe ID)."""
    alphabet = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ_abcdefghijklmnopqrstuvwxyz-"
    return "".join(secrets.choice(alphabet) for _ in range(size))


def _generate_snowflake(worker_id: int = 1, sequence: int = 0) -> int:
    """Generate a Twitter-style Snowflake ID.
    Format: 41-bit timestamp, 10-bit worker, 12-bit sequence.
    """
    timestamp_ms = int(time.time() * 1000) - 1700000000000  # Custom epoch
    snowflake = (timestamp_ms << 22) | ((worker_id & 0x3FF) << 12) | (sequence & 0xFFF)
    return snowflake


def _generate_short_uuid(length: int = 8) -> str:
    """Generate a short URL-safe UUID."""
    return secrets.token_urlsafe(length)[:length]


def _generate_object_id() -> str:
    """Generate a MongoDB-style ObjectId (24 hex chars)."""
    timestamp = int(time.time())
    random_bytes = secrets.token_hex(8)
    return f"{timestamp:08x}{random_bytes}"


def _generate_cuid() -> str:
    """Generate a CUID-like identifier."""
    timestamp = int(time.time() * 1000)
    counter = secrets.randbits(8)
    fingerprint = secrets.token_hex(4)
    random_part = secrets.token_hex(4)
    return f"c{timestamp:010x}{counter:02x}{fingerprint}{random_part}"


# ──────────────────── Validation Functions ─────────────────────

UUID_RE = {
    4: re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$", re.I),
    7: re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-7[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$", re.I),
    "any": re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I),
}

import re as _re


def _validate_uuid(value: str) -> dict:
    """Validate and identify UUID type."""
    value = value.strip()
    for v, pattern in UUID_RE.items():
        if pattern.match(value):
            version_info = {
                "valid": True,
                "type": "uuid",
                "version": int(v) if isinstance(v, int) else None,
                "canonical": value.lower(),
            }
            return version_info
    # Check for UUID without dashes
    clean = value.replace("-", "")
    if _re.match(r"^[0-9a-f]{32}$", clean, _re.I):
        version_char = clean[12:13]
        variant_char = clean[16:17]
        version = int(version_char, 16) if version_char in "1345" else "unknown"
        return {
            "valid": True,
            "type": "uuid",
            "version": version,
            "canonical": f"{clean[0:8]}-{clean[8:12]}-{clean[12:16]}-{clean[16:20]}-{clean[20:32]}".lower(),
        }
    return {"valid": False, "type": "uuid"}


CROCKFORD_CHARS = set("0123456789ABCDEFGHJKMNPQRSTVWXYZ")


def _validate_ulid(value: str) -> dict:
    """Validate a ULID."""
    value = value.strip().upper()
    if len(value) != 26:
        return {"valid": False, "type": "ulid", "reason": "ULID must be exactly 26 characters"}
    if not all(c in CROCKFORD_CHARS for c in value):
        return {"valid": False, "type": "ulid", "reason": "Invalid Crockford Base32 characters"}
    return {"valid": True, "type": "ulid"}


NANOID_ALPHABET = set("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ_abcdefghijklmnopqrstuvwxyz-")


def _validate_nanoid(value: str) -> dict:
    """Validate a NanoID."""
    value = value.strip()
    if len(value) < 1:
        return {"valid": False, "type": "nanoid", "reason": "NanoID cannot be empty"}
    if not all(c in NANOID_ALPHABET for c in value):
        return {"valid": False, "type": "nanoid", "reason": "Contains invalid characters (only URL-safe chars allowed)"}
    return {"valid": True, "type": "nanoid", "length": len(value)}


def _validate_snowflake(value: str) -> dict:
    """Validate a Snowflake ID."""
    try:
        val = int(value.strip())
        if val < 0:
            return {"valid": False, "type": "snowflake", "reason": "Snowflake ID must be positive"}
        if val > 2**63 - 1:
            return {"valid": False, "type": "snowflake", "reason": "Snowflake ID exceeds 63-bit max"}
        # Decode
        timestamp = (val >> 22) + 1700000000000
        worker_id = (val >> 12) & 0x3FF
        sequence = val & 0xFFF
        return {
            "valid": True,
            "type": "snowflake",
            "timestamp_ms": timestamp,
            "worker_id": worker_id,
            "sequence": sequence,
        }
    except (ValueError, TypeError):
        return {"valid": False, "type": "snowflake", "reason": "Not a valid integer"}


def _validate_objectid(value: str) -> dict:
    """Validate a MongoDB ObjectId."""
    value = value.strip()
    if len(value) != 24:
        return {"valid": False, "type": "objectid", "reason": "ObjectId must be exactly 24 hex characters"}
    if not _re.match(r"^[0-9a-f]{24}$", value, _re.I):
        return {"valid": False, "type": "objectid", "reason": "ObjectId must be hexadecimal"}
    timestamp = int(value[:8], 16)
    return {
        "valid": True,
        "type": "objectid",
        "timestamp": timestamp,
        "datetime_utc": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(timestamp)),
    }


# ──────────────────── Tool Handlers ─────────────────────

async def handle_uuid_generate(args: dict) -> dict:
    """Generate UUIDs and other identifiers."""
    count = min(args.get("count", 1), 100)
    id_type = args.get("type", "uuidv4").lower().replace("-", "")

    results = []
    for _ in range(count):
        if id_type in ("uuidv4", "uuid_v4", "uuid4"):
            results.append(_generate_uuidv4())
        elif id_type in ("uuidv7", "uuid_v7", "uuid7"):
            results.append(_generate_uuidv7())
        elif id_type in ("ulid",):
            results.append(_generate_ulid())
        elif id_type in ("nanoid", "nano_id"):
            size = args.get("size", 21)
            results.append(_generate_nanoid(size))
        elif id_type in ("snowflake",):
            worker_id = args.get("worker_id", 1)
            results.append(str(_generate_snowflake(worker_id)))
        elif id_type in ("shortuuid", "short_uuid", "short"):
            length = args.get("length", 8)
            results.append(_generate_short_uuid(length))
        elif id_type in ("objectid", "object_id", "mongodb"):
            results.append(_generate_object_id())
        elif id_type in ("cuid",):
            results.append(_generate_cuid())
        else:
            return {"error": f"Unknown ID type: {args.get('type', '')}. Supported: uuidv4, uuidv7, ulid, nanoid, snowflake, shortuuid, objectid, cuid"}

    return {
        "result": {
            "type": id_type,
            "count": len(results),
            "ids": results[:50],  # Cap display at 50
            "note": f"Showing {min(len(results), 50)} of {len(results)} IDs" if len(results) > 50 else None,
        }
    }


async def handle_uuid_validate(args: dict) -> dict:
    """Validate an ID string and identify its type."""
    value = args.get("value", "")
    if not value:
        return {"error": "value is required"}

    value = value.strip()

    # Try each format
    checks = [
        _validate_uuid(value),
        _validate_ulid(value),
        _validate_nanoid(value),
        _validate_snowflake(value),
        _validate_objectid(value),
    ]

    valid_checks = [c for c in checks if c.get("valid")]
    if valid_checks:
        return {"result": valid_checks[0]}

    return {
        "result": {
            "valid": False,
            "type": "unknown",
            "reason": "Does not match any known ID format (uuid, ulid, nanoid, snowflake, objectid)",
            "length": len(value),
        }
    }


async def handle_uuid_analyze(args: dict) -> dict:
    """Parse and analyze an ID for metadata (version, timestamp, etc.)."""
    value = args.get("value", "")
    if not value:
        return {"error": "value is required"}

    value = value.strip()
    result = _validate_uuid(value)

    if result.get("valid"):
        version = result.get("version")
        clean = value.replace("-", "").lower()
        analysis = {
            "type": "UUID",
            "version": version,
            "canonical": result.get("canonical", value.lower()),
            "hex": clean,
            "bits": 128,
            "variant": "RFC 4122",
        }
        if version == 4:
            analysis["description"] = "Random UUID — generated from random/psuedo-random numbers"
        elif version == 7:
            analysis["description"] = "Time-ordered UUID — includes Unix ms timestamp for sortability"
            # Extract timestamp from UUID v7
            ts_hex = clean[:12]
            timestamp_ms = int(ts_hex, 16)
            analysis["timestamp_ms"] = timestamp_ms
            analysis["datetime_utc"] = time.strftime(
                "%Y-%m-%d %H:%M:%S", time.gmtime(timestamp_ms / 1000)
            )
        elif version == 1:
            analysis["description"] = "Time-based UUID — includes MAC address and timestamp"
        elif version == 3 or version == 5:
            analysis["description"] = "Name-based UUID — generated from namespace + name hash"
        else:
            analysis["description"] = f"UUID version {version}"
        return {"analysis": analysis}

    # Try ULID
    ulid_result = _validate_ulid(value)
    if ulid_result.get("valid"):
        ts_chars = value.strip().upper()[:10]
        random_chars = value.strip().upper()[10:]
        # Decode Crockford timestamp
        crockford_map = {c: i for i, c in enumerate("0123456789ABCDEFGHJKMNPQRSTVWXYZ")}
        ts_val = 0
        for c in ts_chars:
            ts_val = (ts_val << 5) | crockford_map[c]
        return {
            "analysis": {
                "type": "ULID",
                "timestamp_ms": ts_val,
                "datetime_utc": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(ts_val / 1000)),
                "timestamp_part": ts_chars,
                "random_part": random_chars,
                "bits": 128,
                "sortable": True,
            }
        }

    # Try Snowflake
    sf_result = _validate_snowflake(value)
    if sf_result.get("valid"):
        return {
            "analysis": {
                "type": "Snowflake",
                "timestamp_ms": sf_result["timestamp_ms"],
                "datetime_utc": time.strftime(
                    "%Y-%m-%d %H:%M:%S", time.gmtime(sf_result["timestamp_ms"] / 1000)
                ),
                "worker_id": sf_result["worker_id"],
                "sequence": sf_result["sequence"],
                "bits": 63,
            }
        }

    return {
        "analysis": {
            "type": "unknown",
            "length": len(value),
            "note": "Could not determine ID format. Use uuid_validate for format detection.",
        }
    }


async def handle_id_bulk_generate(args: dict) -> dict:
    """Generate multiple ID types at once for comparison."""
    types = args.get("types", ["uuidv4", "uuidv7", "ulid", "nanoid", "snowflake"])
    if isinstance(types, str):
        types = [t.strip().lower() for t in types.split(",")]

    results = {}
    for id_type in types:
        t = id_type.replace("-", "")
        if t in ("uuidv4", "uuid_v4", "uuid4"):
            results["uuidv4"] = _generate_uuidv4()
        elif t in ("uuidv7", "uuid_v7", "uuid7"):
            results["uuidv7"] = _generate_uuidv7()
        elif t in ("ulid",):
            results["ulid"] = _generate_ulid()
        elif t in ("nanoid", "nano_id"):
            results["nanoid"] = _generate_nanoid()
        elif t in ("snowflake",):
            results["snowflake"] = str(_generate_snowflake())
        elif t in ("shortuuid", "short_uuid", "short"):
            results["shortuuid"] = _generate_short_uuid()
        elif t in ("objectid", "object_id", "mongodb"):
            results["objectid"] = _generate_object_id()
        elif t in ("cuid",):
            results["cuid"] = _generate_cuid()
        else:
            results[id_type] = f"Unknown type: {id_type}"

    return {"result": results}


async def handle_id_info(args: dict) -> dict:
    """Get info about supported ID types."""
    id_type = (args.get("type") or "").lower().replace("-", "")

    INFO = {
        "uuidv4": {
            "name": "UUID v4",
            "format": "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx",
            "length": "36 chars (128 bits)",
            "sortable": False,
            "uniqueness": "Random (122 random bits)",
            "use_case": "General-purpose unique identifiers",
            "example": "550e8400-e29b-41d4-a716-446655440000",
        },
        "uuidv7": {
            "name": "UUID v7",
            "format": "xxxxxxxx-xxxx-7xxx-yxxx-xxxxxxxxxxxx",
            "length": "36 chars (128 bits)",
            "sortable": True,
            "uniqueness": "Time-ordered + random (74 random bits)",
            "use_case": "Database primary keys, time-sortable IDs",
            "example": "018f3a6e-4b7c-7a00-8000-123456789abc",
        },
        "ulid": {
            "name": "ULID",
            "format": "0123456789ABCDEFGHJKMNPQRSTVWXYZ (Crockford Base32)",
            "length": "26 chars (128 bits)",
            "sortable": True,
            "uniqueness": "Time-ordered + random (80 random bits)",
            "use_case": "Lexicographically sortable IDs, database keys",
            "example": "01ARZ3NDEKTSV4RRFFQ69G5FAV",
        },
        "nanoid": {
            "name": "NanoID",
            "format": "URL-safe: 0-9, A-Z, _ , a-z, - (64 chars)",
            "length": "21 chars default (configurable)",
            "sortable": False,
            "uniqueness": "Random (collision ~1M IDs at 50% after ~4B IDs)",
            "use_case": "URL shorteners, object keys, compact IDs",
            "example": "V1StGXR8_Z5jdHi6B-myT",
        },
        "snowflake": {
            "name": "Snowflake (Twitter)",
            "format": "64-bit signed integer",
            "length": "19 digits max",
            "sortable": True,
            "uniqueness": "Time-ordered + worker ID + sequence",
            "use_case": "Distributed systems, high-throughput ID generation",
            "example": "1798852822150496256",
        },
        "shortuuid": {
            "name": "Short UUID",
            "format": "URL-safe base64",
            "length": "configurable (8-32 chars)",
            "sortable": False,
            "uniqueness": "Random (depends on length)",
            "use_case": "Human-friendly unique codes, invite codes",
            "example": "a1B2c3D4",
        },
        "objectid": {
            "name": "MongoDB ObjectId",
            "format": "24 hex characters",
            "length": "24 chars (96 bits)",
            "sortable": True,
            "uniqueness": "Time-ordered + random + counter",
            "use_case": "MongoDB document IDs",
            "example": "507f1f77bcf86cd799439011",
        },
        "cuid": {
            "name": "CUID",
            "format": "c + timestamp + counter + fingerprint + random",
            "length": "25 chars",
            "sortable": True,
            "uniqueness": "Time + counter + host fingerprint + random",
            "use_case": "Horizontal scaling, web app IDs",
            "example": "cjld2cjxh0000qzrmn831i7rn",
        },
    }

    if id_type:
        info = INFO.get(id_type)
        if not info:
            return {"error": f"Unknown ID type: {id_type}. Available: {', '.join(sorted(INFO.keys()))}"}
        return {"info": {id_type: info}}

    return {"info": INFO, "available_types": sorted(INFO.keys())}


# ──────────────────────── MCP Server (Direct stdio) ────────────────────────

async def main():
    reader = asyncio.StreamReader()
    protocol = asyncio.StreamReaderProtocol(reader)
    loop = asyncio.get_event_loop()
    await loop.connect_read_pipe(lambda: protocol, sys.stdin.buffer)

    writer_transport, writer_protocol = await loop.connect_write_pipe(
        lambda: asyncio.Protocol(), sys.stdout.buffer
    )
    writer = asyncio.StreamWriter(writer_transport, writer_protocol, None, loop)

    buffer = ""
    request_id = 0

    TOOL_REGISTRY = {
        "uuid_generate": handle_uuid_generate,
        "uuid_validate": handle_uuid_validate,
        "uuid_analyze": handle_uuid_analyze,
        "id_bulk_generate": handle_id_bulk_generate,
        "id_info": handle_id_info,
    }

    TOOL_DEFINITIONS = [
        {
            "name": "uuid_generate",
            "description": "Generate UUIDs (v4, v7), ULIDs, NanoIDs, Snowflake, Short UUID, ObjectId, or CUID. Supports bulk generation.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "type": {
                        "type": "string",
                        "description": "ID type: uuidv4, uuidv7, ulid, nanoid, snowflake, shortuuid, objectid, cuid",
                        "enum": ["uuidv4", "uuidv7", "ulid", "nanoid", "snowflake", "shortuuid", "objectid", "cuid"],
                    },
                    "count": {"type": "integer", "description": "Number of IDs to generate (1-100, default: 1)"},
                    "size": {"type": "integer", "description": "Length for NanoID (default: 21)"},
                    "worker_id": {"type": "integer", "description": "Worker ID for Snowflake (default: 1)"},
                    "length": {"type": "integer", "description": "Length for Short UUID (default: 8)"},
                },
                "required": [],
            },
        },
        {
            "name": "uuid_validate",
            "description": "Validate any ID string and auto-detect its format (UUID, ULID, NanoID, Snowflake, ObjectId). Returns valid/invalid and detected type.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "value": {"type": "string", "description": "ID string to validate"},
                },
                "required": ["value"],
            },
        },
        {
            "name": "uuid_analyze",
            "description": "Parse an ID and extract metadata — UUID version, timestamp (ULID/UUIDv7/Snowflake), worker ID, sequence number, canonical form.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "value": {"type": "string", "description": "ID to analyze"},
                },
                "required": ["value"],
            },
        },
        {
            "name": "id_bulk_generate",
            "description": "Generate one of each requested ID type for comparison. Pass a comma-separated list or array of types.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "types": {
                        "description": "Comma-separated list or array of ID types (default: uuidv4, uuidv7, ulid, nanoid, snowflake)",
                        "type": "array",
                        "items": {"type": "string"},
                    },
                },
            },
        },
        {
            "name": "id_info",
            "description": "Get info about supported ID types — format, length, sortability, uniqueness guarantees, use cases. Leave type empty for a full listing.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "type": {
                        "type": "string",
                        "description": "Specific ID type to query (optional — returns all types if omitted)",
                    },
                },
            },
        },
    ]

    async def send_message(msg: dict):
        data = json.dumps(msg) + "\n"
        writer.write(data.encode("utf-8"))
        await writer.drain()

    while True:
        try:
            buffer += (await reader.read(4096)).decode("utf-8")
        except (EOFError, ConnectionError):
            break

        while "\n" in buffer:
            line, buffer = buffer.split("\n", 1)
            line = line.strip()
            if not line:
                continue

            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                continue

            msg_id = msg.get("id", request_id)
            request_id += 1
            method = msg.get("method", "")

            if method == "initialize":
                await send_message({
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "result": {
                        "protocolVersion": "0.1.0",
                        "capabilities": {"tools": {}},
                        "serverInfo": {"name": "uuidforge", "version": "1.0.0"},
                    },
                })
            elif method == "notifications/initialized":
                pass
            elif method == "tools/list":
                await send_message({
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "result": {"tools": TOOL_DEFINITIONS},
                })
            elif method == "tools/call":
                tool_name = msg.get("params", {}).get("name", "")
                arguments = msg.get("params", {}).get("arguments", {})

                # Rate limit check
                client_id = arguments.pop("_client_id", None) if isinstance(arguments, dict) else None
                error = check_rate_limit(client_id)
                if error:
                    await send_message({
                        "jsonrpc": "2.0",
                        "id": msg_id,
                        "error": {"code": -32000, "message": error},
                    })
                    continue

                handler = TOOL_REGISTRY.get(tool_name)
                if not handler:
                    await send_message({
                        "jsonrpc": "2.0",
                        "id": msg_id,
                        "error": {"code": -32601, "message": f"Unknown tool: {tool_name}"},
                    })
                    continue

                try:
                    result = await handler(arguments)
                    await send_message({
                        "jsonrpc": "2.0",
                        "id": msg_id,
                        "result": result,
                    })
                except Exception as e:
                    await send_message({
                        "jsonrpc": "2.0",
                        "id": msg_id,
                        "error": {"code": -32000, "message": str(e)},
                    })
            else:
                await send_message({
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "error": {"code": -32601, "message": f"Method not found: {method}"},
                })

    writer.close()
    await writer.wait_closed()


if __name__ == "__main__":
    asyncio.run(main())
