from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from jianer.adapters import ConversationKey, ConversationKind

from plugins.JianerAI.agent_runtime.context_tools import context_tools
from plugins.JianerAI.agent_runtime.core import AgentCore
from plugins.JianerAI.agent_runtime.models import AgentRole, SessionKey
from plugins.JianerAI.agent_runtime.store import ContextStore
from plugins.JianerAI.agent_runtime.subagents import SubAgentManager, subagent_tools
from plugins.JianerAI.memorix_adapter import JianerMemoryAdapter
from plugins.JianerAI.memorix_console.adapter import _redact_config
from plugins.JianerAI.memorix_console.app import create_app
from plugins.JianerAI.providers import (
    AssistantTurn,
    ProviderResponse,
    ProviderToolCall,
)
from plugins.JianerAI.service import (
    _batch_item_sender,
    _batch_item_text,
    JianerAIService,
)
from plugins.JianerAI.tools.contracts import (
    ToolCall,
    ToolContext,
    ToolExecutionError,
    ToolRisk,
    ToolSpec,
)
from plugins.JianerAI.tools.platform_api import register_platform_api_tools
from plugins.JianerAI.tools.registry import ToolRegistry
from plugins.JianerAI.tools.reverse_image_search import reverse_image_search_tool
from plugins.JianerAI.tools.stickers import _download_image


def _ctx(*, perm_group: str = "member", actor=None, group_id: str = "group-1") -> ToolContext:
    return ToolContext(
        event=SimpleNamespace(user_id="u1", group_id=group_id, self_id="b1"),
        actions=SimpleNamespace(protocol="onebot", capabilities=frozenset()),
        conversation=ConversationKey(
            protocol="onebot",
            self_id="b1",
            kind=ConversationKind.GROUP,
            conversation_id=group_id,
            preset="default",
        ),
        canonical_user_id="qq:u1",
        runtime={},
        memory=None,
        actor=actor,
        ev_type="group",
        scene_id=group_id,
        perm_group=perm_group,
        principal_id="u1",
        self_id="b1",
    )


def test_context_tools_require_bot_owner_and_system_scene(tmp_path: Path):
    specs = context_tools(SimpleNamespace(), SimpleNamespace())
    by_name = {spec.name: spec for spec in specs}
    for name in (
        "context_list",
        "context_status",
        "context_read",
        "context_send",
        "context_request",
        "context_reply",
    ):
        assert by_name[name].perm == "bot_owner"
        assert by_name[name].main_visible is False
        assert by_name[name].scenes == frozenset({"system"})


def test_platform_api_fail_closed_and_cross_group_blocked():
    registry = ToolRegistry(
        allowed_risks=frozenset({ToolRisk.READ_ONLY, ToolRisk.MUTATING}),
        allowed_mutating_tools={"onebot_set_group_ban", "onebot_get_cookies"},
    )
    specs = {s.name: s for s in register_platform_api_tools(registry)}

    # actor=None must fail closed both via registry and direct handler
    res_none = asyncio.run(
        registry.execute(
            ToolCall(id="1", name="onebot_get_group_info", arguments={"group_id": 100}),
            _ctx(actor=None),
        )
    )
    assert not res_none.ok
    assert res_none.error_code in {"permission_denied", "tool_not_allowed"}
    with pytest.raises(ToolExecutionError) as direct_err:
        asyncio.run(
            specs["onebot_get_group_info"].handler(
                _ctx(actor=None),
                {"group_id": 100},
            )
        )
    assert direct_err.value.code == "permission_denied"

    # group admin cannot call get_cookies (bot_admin only)
    grp_admin = SimpleNamespace(is_privileged=True, is_bot_admin=False)
    res_cookie = asyncio.run(
        registry.execute(
            ToolCall(id="2", name="onebot_get_cookies", arguments={}),
            _ctx(actor=grp_admin, perm_group="any_admin"),
        )
    )
    assert not res_cookie.ok
    assert res_cookie.error_code == "permission_denied"

    # group admin cannot target another group_id
    res_other = asyncio.run(
        registry.execute(
            ToolCall(
                id="3",
                name="onebot_set_group_ban",
                arguments={"group_id": 999999, "user_id": 2},
            ),
            _ctx(actor=grp_admin, perm_group="any_admin", group_id="group-1"),
        )
    )
    assert not res_other.ok
    assert res_other.error_code == "permission_denied"


def test_registry_fails_closed_on_unknown_perm():
    registry = ToolRegistry(allowed_risks=frozenset({ToolRisk.READ_ONLY}))
    registry.register(
        ToolSpec(
            name="bad_perm_tool",
            description="x",
            input_schema={"type": "object", "properties": {}, "required": []},
            handler=lambda _c, _a: "ok",
            perm="typo_admin",  # type: ignore[arg-type]
        )
    )
    assert [s.name for s in registry.available(_ctx())] == []


def test_stickers_and_reverse_image_search_block_local_and_private_urls(tmp_path: Path):
    secret = tmp_path / "secret.png"
    secret.write_bytes(b"secret")

    assert asyncio.run(_download_image(f"file://{secret}", allow_local=False)) is None
    assert asyncio.run(_download_image(str(secret), allow_local=False)) is None
    assert asyncio.run(_download_image("base64:YWJj", allow_local=False)) is None

    with pytest.raises(ToolExecutionError):
        asyncio.run(_download_image("http://127.0.0.1:8787/test.png", allow_local=False))

    tool = reverse_image_search_tool(environ={})
    for bad_url in (
        "http://127.0.0.1/a.png",
        "http://localhost/a.png",
        "file:///etc/passwd",
    ):
        with pytest.raises(ToolExecutionError) as err:
            tool.handler(SimpleNamespace(attachments=()), {"image_url": bad_url})
        assert err.value.code == "reverse_image_search_bad_image"


def test_memorix_adapter_closes_connections_and_accepts_conversation_id(tmp_path: Path):
    adapter = JianerMemoryAdapter(
        data_dir=tmp_path / "memorix",
        enabled=False,
    )
    with adapter._connect() as conn:
        conn.execute(
            """
            INSERT INTO memories (
                scope, preset, subject_id, canonical_user_id, protocol, self_id,
                group_id, content, canonical_fact, paragraph_hash, external_id,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "group",
                "default",
                "group:onebot:b1:g1",
                "",
                "onebot",
                "b1",
                "g1",
                "群记忆内容",
                "群事实",
                "hash-1",
                "ext-1",
                1,
                1,
            ),
        )
    with pytest.raises(Exception):
        conn.execute("SELECT 1")

    ok = adapter.add_scoped_memory_evidence(
        scope="group",
        canonical_user_id="qq:u1",
        preset="default",
        memory_id=1,
        excerpt="聊天证据",
        protocol="onebot",
        self_id="b1",
        conversation_kind="group",
        conversation_id="g1",
        message_id="m1",
    )
    assert ok is True


def test_memorix_console_graph_route_and_redaction_and_admin_bridge():
    redacted = _redact_config(
        {
            "jianer_ai_memory_console_token": "tok-123",
            "embedding_api_key": "sk-123",
            "max_tokens": 4096,
            "tokenizer": "cl100k",
        }
    )
    assert redacted["jianer_ai_memory_console_token"] == "[redacted]"
    assert redacted["embedding_api_key"] == "[redacted]"
    assert redacted["max_tokens"] == 4096
    assert redacted["tokenizer"] == "cl100k"

    bridge_calls: list[str] = []

    class FakeKernel:
        config = {}

        def is_runtime_ready(self) -> bool:
            return True

        async def memory_graph_admin(self, **kwargs):
            return {"nodes": [], "edges": [], "limit": kwargs.get("limit")}

        async def memory_source_admin(self, **kwargs):
            return {"ok": True, "action": kwargs.get("action")}

    class FakeStore:
        def _call_kernel(self, op):
            bridge_calls.append("bridge")
            return asyncio.run(op(FakeKernel()))

    app = create_app(kernel=FakeKernel(), memory_store=FakeStore(), token="secret")
    client = TestClient(app)

    graph_resp = client.get("/api/graph?limit=300", headers={"X-Memory-Token": "secret"})
    assert graph_resp.status_code == 200
    assert graph_resp.json()["limit"] == 300

    admin_resp = client.post(
        "/api/admin/source/list",
        json={},
        headers={"X-Memory-Token": "secret"},
    )
    assert admin_resp.status_code == 200
    assert admin_resp.json()["ok"] is True
    assert bridge_calls


def test_agent_core_early_release_with_multiple_tool_calls_preserves_history(tmp_path: Path):
    calls_made = 0

    class FakeProviders:
        def supports_tools(self, _model: str) -> bool:
            return True

        async def complete_agent_turn(self, _model: str, _req):
            nonlocal calls_made
            calls_made += 1
            call1 = ProviderToolCall("tc-1", "send_now", {})
            call2 = ProviderToolCall("tc-2", "second_tool", {})
            return ProviderResponse(
                "",
                (call1, call2),
                AssistantTurn(tool_calls=(call1, call2)),
            )

    registry = ToolRegistry(allowed_risks=frozenset({ToolRisk.READ_ONLY}))
    registry.register(
        ToolSpec(
            name="send_now",
            description="release",
            input_schema={"type": "object", "properties": {}, "required": []},
            handler=lambda _c, _a: "sent",
            release=True,
        )
    )
    registry.register(
        ToolSpec(
            name="second_tool",
            description="second",
            input_schema={"type": "object", "properties": {}, "required": []},
            handler=lambda _c, _a: "should-skip",
        )
    )

    core = AgentCore(
        SessionKey(scene_type="group", scene_id="g1", protocol="onebot", self_id="b1"),
        role=AgentRole.MAIN,
        providers=FakeProviders(),
        tools=registry,
        store=ContextStore(tmp_path / "ctx"),
        model_resolver=lambda _k: "demo",
        prompt_builder=lambda _s: "sys",
    )

    result = asyncio.run(core.event_handler("hi", context=_ctx()))
    assert result.tool_calls == 1
    tool_entries = [m for m in core.history if m.get("role") == "tool"]
    assert [m["tool_call_id"] for m in tool_entries] == ["tc-1", "tc-2"]
    assert '"skipped":"released"' in tool_entries[1]["content"]


def test_batch_item_helpers_handle_none_sender():
    item = {"payload": {"sender": None, "text": "hello"}}
    assert _batch_item_sender(item) == {}
    assert _batch_item_text(item) == "hello"


def test_subagent_tools_isolate_owners(tmp_path: Path):
    manager = SubAgentManager(
        root=tmp_path / "sub",
        providers=SimpleNamespace(),
        tools=ToolRegistry(),
        model_resolver=lambda _k: "demo",
    )
    owner_a = SessionKey(scene_type="group", scene_id="g1", protocol="onebot", self_id="b1")
    asyncio.run(
        manager.create(
            name="helper",
            prompt="p",
            parent=_ctx(group_id="g1"),
            owner=owner_a,
        )
    )
    tools = {s.name: s for s in subagent_tools(manager)}
    other_ctx = _ctx(group_id="g2", perm_group="member")
    assert "暂无 Sub-Agent" in asyncio.run(tools["sub_list"].handler(other_ctx, {}))
    assert "无权访问" in asyncio.run(tools["sub_status"].handler(other_ctx, {"sub_id": 1}))
    assert "无权销毁" in asyncio.run(tools["sub_destroy"].handler(other_ctx, {"sub_id": 1}))
