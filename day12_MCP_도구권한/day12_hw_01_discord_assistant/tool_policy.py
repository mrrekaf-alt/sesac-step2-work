"""에이전트에 공개하는 MCP 도구와 사용자 승인이 필요한 조건."""

from langchain.agents.middleware import HumanInTheLoopMiddleware

LIST_CHANNELS = "discord_discord_list_channels"
READ = "discord_discord_read_messages"
SEND = "discord_discord_send_message"
REACT = "discord_discord_add_reaction"
TODOS = {"assistant_list_todos", "assistant_find_public_holidays", "assistant_days_until"}
CHANGES = {"assistant_add_todo", "assistant_update_todo", "assistant_delete_todo"}
ALLOWED = TODOS | CHANGES | {LIST_CHANNELS, READ, SEND, REACT}


def allowed_tools(tools):
    """목록에 없는 신규 도구와 삭제·관리용 디스코드 도구는 전달하지 않습니다."""
    return [tool for tool in tools if tool.name in ALLOWED]


def interrupt_on(alert_id: str):
    def outside_alert(request):
        channel = request.tool_call["args"].get("channel_id")
        return not alert_id or channel != alert_id

    rules = {name: {"allowed_decisions": ["approve", "reject"]} for name in sorted(CHANGES)}
    rules[SEND] = {"allowed_decisions": ["approve", "reject"], "when": outside_alert}
    return rules


def approval(alert_id: str):
    return HumanInTheLoopMiddleware(interrupt_on=interrupt_on(alert_id))
