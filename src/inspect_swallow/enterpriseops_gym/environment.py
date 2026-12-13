"""Sandbox initialization and dynamic MCP tool bindings for EnterpriseOps-Gym v1.1."""

import json
import uuid
from pathlib import Path
from typing import Any

from inspect_ai.solver import TaskState
from inspect_ai.tool import Tool, ToolDef, ToolError, ToolParams, ToolResult
from inspect_ai.util import SandboxEnvironment, SandboxUnavailableError, sandbox

RELAY_SANDBOX_PATH = "/tmp/eops_client.py"
SEED_SQL_SANDBOX_PATH = "/tmp/eops_seed.sql"

STORE_DB_ID_KEY = "eops_database_id"
STORE_INIT_OK_KEY = "eops_initialized"

_LOCAL_RELAY_PATH = Path(__file__).parent / "eops_client.py"
_TOOL_PARAM_KEYS = set(ToolParams.model_fields.keys())


async def run_relay(
    payload: dict[str, Any],
    *,
    timeout: int = 180,
    sb: SandboxEnvironment | None = None,
) -> dict[str, Any]:
    """Execute one operation via the in-sandbox eops_client.py relay script.

    Usage:
        resp = await run_relay({"op": "list", "headers": headers})

    Arguments:
        payload: JSON-serializable dict passed to eops_client.py on stdin, including `op`.
        timeout: Timeout in seconds for the relay operation.
        sb: Optional sandbox instance; defaults to Inspect's current sample sandbox().

    Returns:
        Parsed JSON response dict from eops_client.py when ok is True.
    """
    env = sb or sandbox()
    try:
        res = await env.exec(
            ["python3", RELAY_SANDBOX_PATH],
            input=json.dumps(payload),
            timeout=timeout + 15,
            timeout_retry=payload.get("op") != "call",
        )
    except (SandboxUnavailableError, TimeoutError) as exc:
        raise RuntimeError(f"Sandbox exec failed for op={payload.get('op')!r}: {exc}") from exc

    if not res.success:
        detail = (res.stderr or res.stdout or "").strip()
        raise RuntimeError(f"eops_client.py exited with {res.returncode} for op={payload.get('op')!r}: {detail}")

    stdout = (res.stdout or "").strip()
    if not stdout:
        raise RuntimeError(f"eops_client.py returned empty stdout for op={payload.get('op')!r}.")

    try:
        out = json.loads(stdout.splitlines()[-1])
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"eops_client.py returned non-JSON output for op={payload.get('op')!r}: {stdout[:300]}") from exc

    if not out.get("ok"):
        raise RuntimeError(
            f"MCP relay error for op={payload.get('op')!r} ({out.get('error_type')}): {out.get('error')}"
        )

    return out


def _schema_to_tool_params(raw_schema: dict[str, Any]) -> ToolParams:
    filtered = {k: v for k, v in raw_schema.items() if k in _TOOL_PARAM_KEYS}
    params = ToolParams.model_validate(filtered)
    for pname, prop in params.properties.items():
        prop.description = prop.description or pname
    return params


def _extract_mcp_text(result: dict[str, Any]) -> str:
    content = result.get("content")
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, dict) and isinstance(item.get("text"), str):
                parts.append(item["text"])
            else:
                parts.append(json.dumps(item))
        if parts:
            return "\n".join(parts)
    return json.dumps(result)


def build_inspect_tool(spec: dict[str, Any], headers: dict[str, str], timeout: int = 180) -> Tool:
    """Wrap one MCP tool definition dict as an Inspect Tool calling the sandbox relay.

    Usage:
        tool = build_inspect_tool(spec, headers={"x-database-id": db_id})

    Arguments:
        spec: Tool specification dict returned by MCP tools/list.
        headers: HTTP headers forwarded on every tools/call request.
        timeout: Per-call timeout in seconds.

    Returns:
        Inspect Tool object with max_output=0 and parallel=False.
    """
    tool_name = spec["name"]
    tool_description = spec.get("description") or tool_name
    tool_params = _schema_to_tool_params(spec["inputSchema"])

    async def execute(**kwargs: Any) -> ToolResult:
        resp = await run_relay(
            {
                "op": "call",
                "name": tool_name,
                "arguments": kwargs,
                "headers": headers,
                "timeout": timeout,
            },
            timeout=timeout,
        )
        status = resp.get("status", 0)
        data = resp.get("data")
        if status >= 400 or not isinstance(data, dict):
            raise ToolError(f"MCP HTTP {status} calling '{tool_name}': {(resp.get('raw') or '')[:500]}")
        if "error" in data:
            err = data["error"]
            msg = err.get("message", str(err)) if isinstance(err, dict) else str(err)
            raise ToolError(msg)

        result = data.get("result")
        if not isinstance(result, dict):
            return json.dumps(result) if result is not None else ""
        text = _extract_mcp_text(result)
        if result.get("isError"):
            raise ToolError(text or f"Tool '{tool_name}' returned an error.")
        return text

    return ToolDef(
        tool=execute,
        name=tool_name,
        description=tool_description,
        parameters=tool_params,
        max_output=0,
        parallel=False,
    ).as_tool()


async def initialize_environment(state: TaskState) -> list[Tool]:
    """Upload relay and seed SQL, start and seed the MCP server, and return dynamic Inspect tools.

    Usage:
        tools = await initialize_environment(state)

    Arguments:
        state: Current Inspect TaskState carrying domain metadata and seed_sql_path.

    Returns:
        List of Inspect Tool objects matching the task's selected_tools.
    """
    env = sandbox()
    await env.write_file(RELAY_SANDBOX_PATH, _LOCAL_RELAY_PATH.read_text(encoding="utf-8"))
    seed_sql_path = Path(state.metadata["seed_sql_path"])
    await env.write_file(SEED_SQL_SANDBOX_PATH, seed_sql_path.read_text(encoding="utf-8"))

    await run_relay({"op": "start", "timeout": 60}, timeout=60, sb=env)

    database_id = f"inspect_{uuid.uuid4().hex}"
    seed_resp = await run_relay(
        {
            "op": "seed",
            "database_id": database_id,
            "sql_path": SEED_SQL_SANDBOX_PATH,
            "timeout": 120,
        },
        timeout=120,
        sb=env,
    )
    if seed_resp.get("status", 0) >= 400:
        raise RuntimeError(
            f"Failed to seed database '{database_id}' (HTTP {seed_resp.get('status')}): {(seed_resp.get('raw') or '')[:500]}"
        )

    headers = {
        **dict(state.metadata.get("context_headers") or {}),
        "x-database-id": database_id,
    }
    list_resp = await run_relay({"op": "list", "headers": headers, "timeout": 60}, timeout=60, sb=env)
    list_data = list_resp.get("data")
    if list_resp.get("status", 0) >= 400 or not isinstance(list_data, dict) or "error" in list_data:
        raise RuntimeError(
            f"MCP tools/list failed (HTTP {list_resp.get('status')}): {(list_resp.get('raw') or '')[:500]}"
        )

    raw_tools = (list_data.get("result") or {}).get("tools") or []
    listed_names = {t["name"] for t in raw_tools}
    selected_names = set(state.metadata["selected_tools"])
    if not selected_names or listed_names != selected_names:
        missing = sorted(selected_names - listed_names)
        extra = sorted(listed_names - selected_names)
        raise RuntimeError(
            f"MCP tools/list mismatch for sample '{state.sample_id}': missing={missing}, extra={extra}"
        )

    state.store.set(STORE_DB_ID_KEY, database_id)
    state.store.set(STORE_INIT_OK_KEY, True)

    return [build_inspect_tool(spec, headers=headers) for spec in raw_tools]
