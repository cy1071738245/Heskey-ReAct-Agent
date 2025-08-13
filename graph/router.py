from graph.state import AgentState


def route_after_thinking(state: AgentState) -> str:
    """
    Router that decides the next step after the AGENT node (thinking).
    """
    last_message = state["messages"][-1]

    # 如果LLM决定调用工具...
    if hasattr(last_message, 'tool_calls') and last_message.tool_calls:
        # ...就去执行行动节点
        return "action"

    # 如果LLM没有调用工具，而是直接给出了最终答案...
    if state["th_count"] > 3:
        return "end"

    print("    - Router (after thinking): No tool calls detected. Forcing agent to rethink.")
    return "agent"


def route_after_action(state: AgentState) -> str:
    """
    Router that decides the next step after the ACTION node (tool execution).
    This is where your improved logic shines.
    """
    if state.get("is_finished", False):
        # ...则任务结束
        print("    - Decision: 'is_finished' is True. End of run.")
        return "end"

    # 如果没有结束信号，则必须回到Agent节点，让它处理工具执行的结果
    print("    - Decision: No termination signal. Return to agent for next thought.")
    return "agent"
