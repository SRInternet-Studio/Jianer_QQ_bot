from __future__ import annotations

import asyncio
import inspect
import json
import math
import os
import uuid
from collections.abc import Mapping, Sequence
from typing import Any

from plugins.JianerAI.tools.contracts import (
    ToolCall,
    ToolContext,
    ToolExecutionError,
    ToolRegistration,
    ToolPluginRegistration,
    ToolResult,
    ToolRisk,
    ToolSpec,
)


class ToolRegistry:
    """A reload-generation-scoped registry for model-callable tools."""

    def __init__(
        self,
        *,
        allowed_risks: frozenset[ToolRisk] = frozenset({ToolRisk.READ_ONLY}),
        allowed_mutating_tools: frozenset[str] | None = None,
    ) -> None:
        self._allowed_risks = frozenset(allowed_risks)
        self._allowed_mutating_tools = (
            None
            if allowed_mutating_tools is None
            else frozenset(str(name) for name in allowed_mutating_tools)
        )
        self._tools: dict[str, tuple[str, ToolSpec]] = {}
        self._plugins: dict[str, ToolPluginRegistration] = {}
        self._plugin_providers: dict[str, Any] = {}
        self._active_tasks: set[asyncio.Task[Any]] = set()
        self._disabled: dict[str, float] = {}
        self._content_store: Any | None = None
        self._disabled_state_path: Any | None = None
        self._closed = False

    def register(self, spec: ToolSpec) -> ToolRegistration:
        if self._closed:
            raise RuntimeError("tool registry is closed")
        if not isinstance(spec, ToolSpec):
            spec = _coerce_spec(spec)
        _validate_schema_definition(spec.input_schema)
        if spec.name in self._tools:
            raise ValueError(f"tool already registered: {spec.name}")
        token = uuid.uuid4().hex
        self._tools[spec.name] = (token, spec)
        return ToolRegistration(token=token, name=spec.name)

    def set_content_store(self, store: Any) -> None:
        self._content_store = store

    def set_disabled_state_path(self, path: Any) -> None:
        self._disabled_state_path = path
        self._load_disabled_state()

    def register_decorated(
        self,
        instance: Any,
    ) -> tuple[ToolRegistration, ...]:
        from plugins.JianerAI.tools.decorators import (
            AgentToolBase,
            bind_decorated_tools,
        )

        if not isinstance(instance, AgentToolBase):
            raise TypeError("decorated tool instance must inherit AgentToolBase")
        return tuple(
            self.register(spec)
            for spec in bind_decorated_tools(instance)
        )

    def unregister(self, registration: ToolRegistration | str) -> bool:
        token_value = getattr(registration, "token", registration)
        token = str(token_value or "")
        for name, (current_token, _) in tuple(self._tools.items()):
            if current_token == token:
                del self._tools[name]
                return True
        return False

    def registration_for(self, name: str) -> ToolRegistration | None:
        """Return the opaque registration for a loaded tool, if present."""

        stored = self._tools.get(str(name))
        if stored is None:
            return None
        return ToolRegistration(token=stored[0], name=stored[1].name)

    @property
    def specs(self) -> tuple[ToolSpec, ...]:
        """Snapshot of registered specs for composing a tool provider."""

        return tuple(spec for _, spec in self._tools.values())

    def register_plugin(
        self,
        plugin: Any,
        *,
        context: Mapping[str, Any] | None = None,
        plugin_id: str | None = None,
    ) -> ToolPluginRegistration:
        """Load a ToolPlugin and attach all of its tools to this registry."""

        from plugins.JianerAI.tools.plugin_registry import ToolPluginManager

        manager = ToolPluginManager(self)
        return manager.load(plugin, context=context, plugin_id=plugin_id)

    def unregister_plugin(self, plugin: ToolPluginRegistration | str) -> bool:
        """Unload a plugin previously loaded through ``register_plugin``."""

        from plugins.JianerAI.tools.plugin_registry import ToolPluginManager

        manager = ToolPluginManager(self)
        return manager.unload(plugin)

    def available(
        self,
        context: ToolContext,
        actor: Any | None = None,
    ) -> tuple[ToolSpec, ...]:
        if self._closed:
            return ()
        if actor is None:
            actor = getattr(context, "actor", None)
        protocol = str(context.conversation.protocol).casefold()
        conversation = context.conversation
        conversation_kind = str(
            getattr(
                getattr(conversation, "kind", ""),
                "value",
                getattr(conversation, "kind", ""),
            )
        ).casefold()
        capabilities = frozenset(getattr(context.actions, "capabilities", ()))
        permission_rank = {
            "member": 0,
            "whitelist": 1,
            "any_admin": 2,
            "bot_owner": 3,
        }
        current_permission = str(
            getattr(context, "perm_group", "member") or "member"
        )
        output: list[ToolSpec] = []
        for _, spec in sorted(self._tools.values(), key=lambda item: item[1].name):
            if self.is_disabled(spec.name):
                continue
            if not _visible_for_role(
                spec,
                str(getattr(context, "role", "main") or "main"),
            ):
                continue
            permissions = getattr(context, "tool_permissions", None)
            if permissions is not None and spec.name not in permissions:
                continue
            if spec.risk not in self._allowed_risks:
                continue
            if (
                getattr(spec, "required_privilege", False)
                and (
                    actor is None
                    or not getattr(actor, "is_privileged", False)
                )
            ):
                continue
            if spec.perm not in permission_rank or (
                permission_rank[spec.perm]
                > permission_rank.get(current_permission, -1)
            ):
                continue
            if (
                spec.risk is ToolRisk.MUTATING
                and self._allowed_mutating_tools is not None
                and spec.name not in self._allowed_mutating_tools
            ):
                continue
            if spec.supported_protocols and protocol not in spec.supported_protocols:
                continue
            if (
                conversation_kind
                and spec.scenes
                and conversation_kind not in spec.scenes
            ):
                continue
            if not spec.required_capabilities.issubset(capabilities):
                continue
            output.append(spec)
        return tuple(output)

    def schema(self, role: str = "main") -> list[dict[str, Any]]:
        """Return HypeR/OpenAI tool declarations for one Agent role."""

        normalized_role = str(role or "main").strip().casefold()
        output: list[dict[str, Any]] = []
        for _, spec in sorted(self._tools.values(), key=lambda item: item[1].name):
            if self.is_disabled(spec.name) or not _visible_for_role(spec, normalized_role):
                continue
            output.append(
                {
                    "type": "function",
                    "function": {
                        "name": spec.name,
                        "description": spec.description,
                        "parameters": dict(spec.input_schema),
                    },
                }
            )
        return output

    async def dispatch(
        self,
        name: str,
        params: Mapping[str, Any],
        context: ToolContext,
    ) -> Any:
        """HypeR-style dispatch that returns a model-facing result."""

        stored = self._tools.get(str(name))
        if stored is None:
            return "工具不存在或当前不可用。"
        spec = stored[1]
        perm_level = {
            "member": 0,
            "whitelist": 1,
            "any_admin": 2,
            "bot_owner": 3,
        }
        if spec.perm not in perm_level:
            return "工具权限声明非法。"
        if perm_level[spec.perm] > perm_level.get(
            str(getattr(context, "perm_group", "member") or "member"),
            -1,
        ):
            return f"调用不合法：工具 {spec.name} 需要 {spec.perm} 权限。"
        if (
            spec.scenes
            and str(getattr(context, "ev_type", "") or "").casefold()
            not in spec.scenes
        ):
            return f"调用不合法：工具 {spec.name} 不适用于当前场景。"
        call = ToolCall(
            id=f"local-{uuid.uuid4().hex}",
            name=str(name),
            arguments=dict(params),
        )
        result = await self.execute(call, context)
        return result.content

    async def execute(self, call: ToolCall, context: ToolContext) -> ToolResult:
        if self._closed:
            return _error_result(call, "registry_closed", "工具系统正在关闭。")
        stored = self._tools.get(str(call.name))
        if stored is None:
            return _error_result(call, "unknown_tool", "请求的工具不存在或不可用。")
        spec = stored[1]
        if spec not in self.available(context, getattr(context, "actor", None)):
            return _error_result(call, "tool_not_allowed", "当前上下文不允许使用该工具。")
        try:
            arguments = _normalize_arguments(call.arguments)
            _validate_value(arguments, spec.input_schema, path="$", definition=True)
        except (TypeError, ValueError) as exc:
            return _error_result(call, "invalid_arguments", str(exc)[:500])
        try:
            async with asyncio.timeout(spec.timeout_seconds):
                task = asyncio.create_task(
                    _invoke_handler(spec, context, arguments),
                    name=f"jianer-ai-tool-{spec.name}",
                )
                self._active_tasks.add(task)
                try:
                    value = await task
                finally:
                    self._active_tasks.discard(task)
        except TimeoutError:
            return _error_result(call, "tool_timeout", "工具执行超时。")
        except asyncio.CancelledError:
            raise
        except ToolExecutionError as exc:
            return _error_result(call, exc.code, exc.safe_message)
        except Exception:
            return _error_result(call, "tool_failed", "工具执行失败。")
        payload = {"ok": True, "data": _json_safe(value)}
        content = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        if len(content) > spec.max_output_chars:
            if spec.preserve and self._content_store is not None:
                metadata = self._content_store.put(
                    content,
                    source=spec.name,
                    title=spec.name,
                    kind=spec.group,
                )
                preview = self._content_store.preview(
                    content,
                    max(256, spec.max_output_chars - 500),
                )
                content = json.dumps(
                    {
                        "ok": True,
                        "content_id": metadata["content_id"],
                        "chars": metadata["chars"],
                        "preview": preview,
                        "truncated": True,
                        "hint": "使用 content_search / content_read 读取全文",
                    },
                    ensure_ascii=False,
                    separators=(",", ":"),
                )
            else:
                content = json.dumps(
                    {
                        "ok": True,
                        "data": content[: spec.max_output_chars - 100],
                        "truncated": True,
                    },
                    ensure_ascii=False,
                    separators=(",", ":"),
                )
        return ToolResult(
            call_id=str(call.id),
            name=spec.name,
            ok=True,
            content=content,
        )

    def disable(
        self,
        name: str,
        *,
        seconds: float | None = None,
    ) -> bool:
        if str(name) not in self._tools:
            return False
        until = (
            -1.0
            if seconds is None
            else max(0.0, float(seconds)) + __import__("time").time()
        )
        self._disabled[str(name)] = until
        self._save_disabled_state()
        return True

    def enable(self, name: str) -> bool:
        changed = self._disabled.pop(str(name), None) is not None
        if changed:
            self._save_disabled_state()
        return changed

    def is_disabled(self, name: str) -> bool:
        until = self._disabled.get(str(name))
        if until is None:
            return False
        if until < 0:
            return True
        if until <= __import__("time").time():
            self._disabled.pop(str(name), None)
            self._save_disabled_state()
            return False
        return True

    def _load_disabled_state(self) -> None:
        path = self._disabled_state_path
        if path is None:
            return
        try:
            with path.open("r", encoding="utf-8") as stream:
                raw = json.load(stream)
        except (OSError, json.JSONDecodeError):
            return
        others = raw.get("others") if isinstance(raw, Mapping) else None
        disabled = (
            others.get("agent_func_disabled")
            if isinstance(others, Mapping)
            else None
        )
        if not isinstance(disabled, Mapping):
            return
        self._disabled = {
            str(name): float(value)
            for name, value in disabled.items()
            if isinstance(value, (int, float)) and not isinstance(value, bool)
        }

    def _save_disabled_state(self) -> None:
        path = self._disabled_state_path
        if path is None:
            return
        try:
            with path.open("r", encoding="utf-8") as stream:
                raw = json.load(stream)
        except (OSError, json.JSONDecodeError):
            raw = {}
        if not isinstance(raw, dict):
            raw = {}
        others = raw.setdefault("others", {})
        if not isinstance(others, dict):
            others = {}
            raw["others"] = others
        others["agent_func_disabled"] = {
            str(name): float(until)
            for name, until in self._disabled.items()
        }
        temporary = path.with_name(f"{path.name}.tmp-{os.getpid()}")
        try:
            with temporary.open("w", encoding="utf-8") as stream:
                json.dump(raw, stream, ensure_ascii=False, indent=2)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        except OSError:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass

    def close(self) -> None:
        self._closed = True
        self._plugins.clear()
        self._tools.clear()
        self._disabled.clear()
        for task in tuple(self._active_tasks):
            task.cancel()

    async def shutdown(self) -> None:
        plugin_providers = tuple(self._plugin_providers.values())
        callbacks = tuple(
            spec.shutdown
            for _, spec in self._tools.values()
            if spec.shutdown is not None
        )
        self.close()
        pending = tuple(self._active_tasks)
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)
        self._active_tasks.clear()
        seen: set[tuple[int, int]] = set()
        for callback in callbacks:
            identity = (
                id(getattr(callback, "__self__", None)),
                id(getattr(callback, "__func__", callback)),
            )
            if identity in seen:
                continue
            seen.add(identity)
            try:
                await _invoke_shutdown(callback)
            except Exception:
                continue
        for provider in plugin_providers:
            callback = getattr(provider, "shutdown", None)
            if not callable(callback):
                continue
            try:
                value = callback()
                if inspect.isawaitable(value):
                    await value
            except Exception:
                continue
        self._plugin_providers.clear()

    @property
    def plugins(self) -> tuple[str, ...]:
        """Loaded plugin IDs, useful for diagnostics and reload UIs."""

        return tuple(sorted(item.plugin_id for item in self._plugins.values()))


def _visible_for_role(spec: ToolSpec, role: str) -> bool:
    if role == "system":
        return bool(spec.system_visible)
    if role == "sub":
        return bool(spec.sub_visible) and spec.group not in {"memory", "context"}
    return bool(spec.main_visible)


def _normalize_arguments(arguments: Any) -> Mapping[str, Any]:
    if isinstance(arguments, Mapping):
        return dict(arguments)
    if isinstance(arguments, str):
        try:
            decoded = json.loads(arguments)
        except json.JSONDecodeError as exc:
            raise ValueError("工具参数不是有效 JSON。") from exc
        if isinstance(decoded, Mapping):
            return dict(decoded)
    raise TypeError("工具参数必须是 JSON 对象。")


async def _invoke_handler(
    spec: ToolSpec,
    context: ToolContext,
    arguments: Mapping[str, Any],
) -> Any:
    if inspect.iscoroutinefunction(spec.handler):
        return await spec.handler(context, arguments)
    value = await asyncio.to_thread(spec.handler, context, arguments)
    if inspect.isawaitable(value):
        return await value
    return value


async def _invoke_shutdown(callback: Any) -> None:
    if inspect.iscoroutinefunction(callback):
        await callback()
        return
    value = callback()
    if inspect.isawaitable(value):
        await value


def _coerce_spec(value: Any) -> ToolSpec:
    try:
        risk_value = getattr(value, "risk", ToolRisk.READ_ONLY)
        risk = ToolRisk(getattr(risk_value, "value", risk_value))
        return ToolSpec(
            name=getattr(value, "name"),
            description=getattr(value, "description"),
            input_schema=getattr(value, "input_schema"),
            handler=getattr(value, "handler"),
            risk=risk,
            timeout_seconds=float(getattr(value, "timeout_seconds", 10.0)),
            max_output_chars=int(getattr(value, "max_output_chars", 8192)),
            supported_protocols=frozenset(
                getattr(value, "supported_protocols", ())
            ),
            required_capabilities=frozenset(
                getattr(value, "required_capabilities", ())
            ),
            required_privilege=bool(
                getattr(value, "required_privilege", False)
            ),
            shutdown=getattr(value, "shutdown", None),
        )
    except (AttributeError, TypeError, ValueError) as exc:
        raise TypeError("spec must provide the ToolSpec contract") from exc


def _error_result(call: ToolCall, code: str, message: str) -> ToolResult:
    content = json.dumps(
        {"ok": False, "error_code": code, "message": str(message)},
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return ToolResult(
        call_id=str(call.id),
        name=str(call.name),
        ok=False,
        content=content,
        error_code=code,
    )


def duplicate_call_result(call: ToolCall) -> ToolResult:
    return _error_result(
        call,
        "duplicate_tool_call_id",
        "模型重复使用了同一个工具调用 ID。",
    )


def _json_safe(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, bool)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else str(value)
    if isinstance(value, Mapping):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        return [_json_safe(item) for item in value]
    if hasattr(value, "__dict__"):
        return {
            str(key): _json_safe(item)
            for key, item in vars(value).items()
            if not str(key).startswith("_")
        }
    return str(value)


def _validate_schema_definition(schema: Mapping[str, Any]) -> None:
    _validate_value({}, schema, path="$schema", definition=True, check_required=False)


def _validate_value(
    value: Any,
    schema: Mapping[str, Any],
    *,
    path: str,
    definition: bool,
    check_required: bool = True,
) -> None:
    if not isinstance(schema, Mapping):
        raise TypeError(f"{path} schema must be an object")
    allowed_keywords = {
        "type",
        "description",
        "properties",
        "required",
        "additionalProperties",
        "enum",
        "anyOf",
        "minimum",
        "maximum",
        "minLength",
        "maxLength",
        "items",
        "minItems",
        "maxItems",
        "default",
    }
    unsupported = set(schema) - allowed_keywords
    if unsupported:
        raise ValueError(f"{path} uses unsupported schema keywords: {sorted(unsupported)}")
    expected = schema.get("type")
    if expected not in {
        "object",
        "array",
        "string",
        "integer",
        "number",
        "boolean",
        "null",
        None,
    }:
        raise ValueError(f"{path} has unsupported type: {expected}")
    if definition:
        properties = schema.get("properties", {})
        if properties is not None and not isinstance(properties, Mapping):
            raise TypeError(f"{path}.properties must be an object")
        for name, child in (properties or {}).items():
            _validate_value(None, child, path=f"{path}.{name}", definition=True, check_required=False)
        items = schema.get("items")
        if items is not None:
            _validate_value(None, items, path=f"{path}[]", definition=True, check_required=False)
        any_of = schema.get("anyOf", ())
        if not isinstance(any_of, Sequence) or isinstance(any_of, (str, bytes)):
            raise TypeError(f"{path}.anyOf must be an array")
        for index, child in enumerate(any_of):
            _validate_value(
                None,
                child,
                path=f"{path}.anyOf[{index}]",
                definition=True,
                check_required=False,
            )
        required = schema.get("required", ())
        if not isinstance(required, Sequence) or isinstance(required, (str, bytes)):
            raise TypeError(f"{path}.required must be an array")
        unknown_required = set(required) - set(properties or {})
        if unknown_required:
            raise ValueError(f"{path} requires unknown properties: {sorted(unknown_required)}")
        if value is None or not check_required:
            return
    if expected == "object":
        if not isinstance(value, Mapping):
            raise TypeError(f"{path} must be an object")
        properties = schema.get("properties", {}) or {}
        required = schema.get("required", ()) or ()
        if check_required:
            missing = [name for name in required if name not in value]
            if missing:
                raise ValueError(f"{path} is missing required properties: {missing}")
        if schema.get("additionalProperties", True) is False:
            unexpected = set(value) - set(properties)
            if unexpected:
                raise ValueError(f"{path} has unexpected properties: {sorted(unexpected)}")
        for name, item in value.items():
            child = properties.get(name)
            if child is not None:
                _validate_value(item, child, path=f"{path}.{name}", definition=False)
    elif expected == "array":
        if not isinstance(value, Sequence) or isinstance(value, (str, bytes, bytearray)):
            raise TypeError(f"{path} must be an array")
        _check_numeric_bound(len(value), schema, path, "minItems", "maxItems")
        if schema.get("items") is not None:
            for index, item in enumerate(value):
                _validate_value(item, schema["items"], path=f"{path}[{index}]", definition=False)
    elif expected == "string":
        if not isinstance(value, str):
            raise TypeError(f"{path} must be a string")
        _check_numeric_bound(len(value), schema, path, "minLength", "maxLength")
    elif expected == "integer":
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError(f"{path} must be an integer")
        _check_numeric_bound(value, schema, path, "minimum", "maximum")
    elif expected == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError(f"{path} must be a number")
        _check_numeric_bound(value, schema, path, "minimum", "maximum")
    elif expected == "boolean" and not isinstance(value, bool):
        raise TypeError(f"{path} must be a boolean")
    elif expected == "null" and value is not None:
        raise TypeError(f"{path} must be null")
    any_of = schema.get("anyOf")
    if any_of is not None:
        errors = []
        for child in any_of:
            try:
                _validate_value(value, child, path=path, definition=False)
                break
            except (TypeError, ValueError) as exc:
                errors.append(str(exc))
        else:
            detail = "; ".join(errors[:3])
            raise ValueError(f"{path} does not match any allowed schema: {detail}")
    if "enum" in schema and value not in schema["enum"]:
        raise ValueError(f"{path} is not one of the allowed values")


def _check_numeric_bound(
    value: float,
    schema: Mapping[str, Any],
    path: str,
    minimum_key: str,
    maximum_key: str,
) -> None:
    if minimum_key in schema and value < schema[minimum_key]:
        raise ValueError(f"{path} is below {minimum_key}")
    if maximum_key in schema and value > schema[maximum_key]:
        raise ValueError(f"{path} exceeds {maximum_key}")
