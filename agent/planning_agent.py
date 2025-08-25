"""
PlanningAgent - 一个基于ReAct架构的智能规划代理

这个代理能够：
1. 接收用户请求并创建详细的执行计划
2. 使用ReAct（推理-行动）循环逐步执行计划
3. 动态调整和更新计划状态
4. 提供完整的任务执行报告

采用简单稳定的上下文策略：
- 保持提示前缀稳定，优化缓存命中率
- 上下文只增不减，避免信息丢失
- 依靠文件系统作为外部上下文存储
"""

from typing import List, Dict, Any

from langchain_core.messages import SystemMessage, HumanMessage
from langgraph.types import Checkpointer

from core.plan_manager import PlanManager
from core.types import BaseTool, BaseLLM
from graph.state import AgentState
from graph.workflow import build_planning_agent_workflow_graph
from prompts.templates import create_planning_system_prompt, PlanningSystemPromptConfig
from tools.planning import PlanningTool
from tools.terminate import TerminateTool


class PlanningAgent:
    """
    一个基于ReAct架构的智能规划代理

    该代理结合了规划能力和执行能力，能够：
    - 自动将复杂任务分解为可执行的步骤
    - 使用工具执行具体操作
    - 跟踪任务进度并生成报告
    - 采用简单稳定的上下文策略
    """

    def __init__(
            self,
            llm: BaseLLM,
            plan_manager: PlanManager,
            system_prompt_config: PlanningSystemPromptConfig = None,
            additional_tools: List[BaseTool] = None,
            memory: Checkpointer = None
    ):
        """
        初始化规划代理

        Args:
            llm: OpenAI聊天模型实例
            plan_manager: 规划管理器
            system_prompt_config: 系统提示词配置项
            additional_tools: 额外的工具列表（除了内置的planning和terminate工具）
            memory: 记忆实例
        """
        if system_prompt_config is None:
            system_prompt_config = PlanningSystemPromptConfig()
        self.llm = llm
        self.plan_manager = plan_manager

        # 构建工具列表：核心工具 + 额外工具
        self.tools = self._build_tool_list(additional_tools or [])
        self.system_prompt = create_planning_system_prompt(
            role_definition=system_prompt_config.role_definition,
            task_context=system_prompt_config.task_context,
            available_tools=self.tools
        )

        # 构建工作流图
        self.workflow = build_planning_agent_workflow_graph(
            llm=self.llm,
            tools=self.tools,
            system_prompt=self.system_prompt,
            plan_manager=self.plan_manager,
            memory=memory
        )

    def _build_tool_list(self, additional_tools: List[BaseTool]) -> List[BaseTool]:
        """构建完整的工具列表"""
        core_tools: List[BaseTool] = [
            PlanningTool(self.plan_manager),
            TerminateTool()
        ]
        return core_tools + additional_tools

    async def invoke(
            self,
            user_request: str,
            session_id: str = "default",
            max_iterations: int = 50,
            verbose: bool = True
    ) -> Dict[str, Any]:
        """
        执行用户请求的任务

        Args:
            user_request: 用户的任务请求
            session_id: 会话ID，用于区分不同的任务执行上下文
            max_iterations: 最大迭代次数，防止无限循环
            verbose: 是否打印详细执行信息

        Returns:
            包含执行结果的字典：
            {
                "success": bool,
                "final_output": str,
                "plan_id": str,
                "iterations": int,
                "error": str (如果有错误)
            }
        """
        if verbose:
            print(f"\n🚀 开始执行任务: {user_request}")
            print("=" * 60)

        # 初始化状态
        initial_state: AgentState = {
            "messages": [SystemMessage(content=self.system_prompt), HumanMessage(content=user_request)],
            "plan": None,
            "th_count": 0,
            "is_finished": False,
            "final_output": None,
            "scratchpad": []
        }

        config = {
            "configurable": {
                "thread_id": session_id
            },
            "recursion_limit": max_iterations
        }

        if self.workflow.checkpointer:
            existing_state = await self.workflow.aget_state(config)
            if existing_state and existing_state.values.get("messages"):
                print(f"🔄 Resuming existing session: {session_id}")
                initial_state: AgentState = existing_state[0]

        iteration = 0

        try:
            # 执行工作流
            current_state = initial_state

            async for state in self.workflow.astream(initial_state, config):
                iteration += 1
                current_state = state

                if verbose:
                    PlanningAgent._print_iteration_info(iteration, state)

                # 检查是否超过最大迭代次数
                if iteration >= max_iterations:
                    if verbose:
                        print(f"\n⚠️  达到最大迭代次数 ({max_iterations})，停止执行")
                    break

                # 检查是否完成
                if state.get("is_finished", False):
                    if verbose:
                        print(f"\n✅ 任务完成！迭代次数: {iteration}")
                    break

            # 提取最终结果
            final_output = current_state.get("action", {}).get("final_output", "任务已完成，但没有具体输出")
            plan_id = self.plan_manager.plan.id if self.plan_manager.plan else "unknown"

            result = {
                "success": True,
                "final_output": final_output,
                "plan_id": plan_id,
                "iterations": iteration,
                "plan_file": self.plan_manager.output_file
            }

            if verbose:
                print("\n" + "=" * 60)
                print("📋 执行结果总结:")
                print(f"   ✅ 状态: {'成功' if result['success'] else '失败'}")
                print(f"   📝 计划ID: {result['plan_id']}")
                print(f"   🔄 迭代次数: {result['iterations']}")
                print(f"   📄 计划文件: {result['plan_file']}")
                print(f"   💬 最终输出: {result['final_output']}")
                print("=" * 60)

            return result

        except Exception as e:
            error_msg = f"执行过程中发生错误: {str(e)}"
            if verbose:
                print(f"\n❌ {error_msg}")

            return {
                "success": False,
                "final_output": None,
                "plan_id": None,
                "iterations": iteration,
                "error": error_msg
            }

    @staticmethod
    def _print_iteration_info(iteration: int, state: Dict[str, Any]) -> None:
        """打印迭代信息"""
        print(f"\n--- 迭代 {iteration} ---")

        # 打印最新消息
        agent = state.get("agent", {})
        if agent:
            messages = agent.get("messages", [])
            if messages:
                last_message = messages[-1]
                if hasattr(last_message, 'content') and last_message.content:
                    content = last_message.content[:100] + "..." if len(
                        last_message.content) > 100 else last_message.content
                    print(f"💭 最新消息: {content}")
