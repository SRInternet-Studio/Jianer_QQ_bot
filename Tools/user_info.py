import json
import asyncio
from pathlib import Path
import aiohttp
from aiohttp import ClientTimeout

_DEFAULT_WS_URL = "ws://127.0.0.1:8080"


def _load_ws_config(config_path: str | Path = "config.json") -> tuple[str, str, dict[str, str]]:
    """按需读取 config.json 中的协议、WebSocket 地址与认证头，缺失时回退默认值。"""
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            config = json.load(f)
    except (FileNotFoundError, OSError, json.JSONDecodeError):
        return "onebot", _DEFAULT_WS_URL, {}

    if not isinstance(config, dict):
        return "onebot", _DEFAULT_WS_URL, {}

    protocol = config.get("protocol", "OneBot")
    connections = config.get("connections", config.get("Connections", {}))
    if not isinstance(connections, dict):
        connections = {}
    conn_config = connections.get(protocol, connections.get("OneBot", {}))
    if not isinstance(conn_config, dict):
        conn_config = {}
    is_milky = str(protocol).lower() == "milky"
    ws_path = "/event" if is_milky else ""
    url = f"ws://{conn_config.get('host', '127.0.0.1')}:{conn_config.get('port', 8080)}{ws_path}"
    headers: dict[str, str] = {}
    if conn_config.get("auth"):
        headers["Authorization"] = f"Bearer {conn_config.get('auth')}"
    return str(protocol).strip().lower(), url, headers


_CONFIG_PROTOCOL, WEBSOCKET_URL, WS_HEADERS = _load_ws_config()


async def get_user_info_from_websocket(user_id, Manager=None, actions=None):
    """
    通过WebSocket获取用户信息
    
    Args:
        user_id (int): 用户QQ号
        Manager: Manager对象（保持兼容性，实际不使用）
        actions: actions对象（保持兼容性，实际不使用）
        
    Returns:
        tuple: (是否成功, 用户信息字典)
    """
    try:
        if actions is not None:
            try:
                result = await actions.get_stranger_info(user_id=user_id)
                data = getattr(result, "data", None)
                raw = getattr(data, "raw", None)
                if isinstance(raw, dict) and raw:
                    return True, raw
            except Exception as exc:
                print(f"actions.get_stranger_info 获取用户 {user_id} 失败: {exc}")
        protocol, ws_url, ws_headers = _load_ws_config()
        actions_protocol = str(getattr(actions, "protocol", "") or "").strip().lower()
        effective_protocol = actions_protocol or protocol
        if effective_protocol in {"feishu", "milky"}:
            return False, None
        # 设置超时时间：连接超时10秒，总超时30秒
        timeout = ClientTimeout(total=30, connect=10)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            connect_kwargs = {"headers": ws_headers} if ws_headers else {}
            async with session.ws_connect(ws_url, **connect_kwargs) as ws:
                # 构造请求数据
                request_data = {
                    "action": "get_stranger_info",
                    "params": {
                        "user_id": user_id
                    },
                    "echo": f"get_user_info_{user_id}"
                }
                
                # 发送请求
                await ws.send_str(json.dumps(request_data))
                
                # 接收响应，设置接收超时
                try:
                    async with asyncio.timeout(20):  # 20秒接收超时
                        async for msg in ws:
                            if msg.type == aiohttp.WSMsgType.TEXT:
                                response = json.loads(msg.data)
                                if response.get('echo') == f"get_user_info_{user_id}":
                                    if response.get('status') == 'ok':
                                        return True, response.get('data')
                                    else:
                                        print(f"获取用户信息失败: {response.get('message', '未知错误')}")
                                        return False, None
                            elif msg.type == aiohttp.WSMsgType.ERROR:
                                print(f'WebSocket错误: {ws.exception()}')
                                return False, None
                except asyncio.TimeoutError:
                    print(f"接收用户信息超时 (用户ID: {user_id})")
                    return False, None
                        
    except Exception as e:
        print(f"连接WebSocket时出错: {e}")
        return False, None

async def get_nickname_by_userid(user_id, Manager=None, actions=None):
    """
    根据用户ID获取昵称
    
    Args:
        user_id (int): 用户QQ号
        Manager: Manager对象（保持兼容性，实际不使用）
        actions: actions对象（保持兼容性，实际不使用）
        
    Returns:
        str: 用户昵称，如果获取失败返回'未知用户'
    """
    success, user_info = await get_user_info_from_websocket(user_id, Manager, actions)
    if success and user_info and isinstance(user_info, dict):
        # 尝试多个可能的昵称字段
        nickname = user_info.get('nickname') or user_info.get('nick') or '未知用户'
        return f"{nickname}"
    else:
        return '未知用户'

