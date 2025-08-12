---

### **Phase 1 开发详细步骤计划**

**阶段目标:** 创建所有独立的、可测试的业务逻辑组件和数据模型。此阶段完成后，我们将拥有所有可供图（Graph）调用的、经过验证的“零件”。

**详细步骤：**

1. **【任务 1.1】安装并验证核心依赖**
    * **操作:** 在项目根目录下，确保您的 `poetry` 环境已激活，然后执行安装指令。
    * **指令:**
      ```bash
      # 激活环境 (如果尚未激活)
      poetry shell

      # 安装核心库
      poetry add pydantic python-dotenv

      # 安装LangChain/LangGraph生态系统
      poetry add langgraph langchain langchain_openai

      # 安装开发与测试工具
      poetry add --group dev pytest pytest-asyncio
      ```
    * **验收:**
        * 在Python交互式环境中（运行 `python`），执行 `import langgraph`, `import pydantic`, `from langchain_openai import ChatOpenAI`
          均能成功，无 `ModuleNotFoundError`。
        * `pyproject.toml` 文件中已包含上述所有依赖项。

2. **【任务 1.2】定义核心数据模型与接口**
    * **子任务 1.2.1: 定义`BaseTool`接口和`AgentState`枚举 (`core/types.py`)**
        * **操作:** 在 `core/` 目录下创建 `types.py` 文件，并填入以下完整内容。
        * **文件内容 (`core/types.py`):**
          ```python
          from abc import ABC, abstractmethod
          from enum import Enum
          from typing import Dict, Any

          class AgentStateEnum(Enum):
              IDLE = "IDLE"
              RUNNING = "RUNNING"
              FINISHED = "FINISHED"
              FAILED = "FAILED"

          class BaseTool(ABC):
              name: str
              description: str
              parameters: Dict[str, Any]

              @abstractmethod
              async def run(self, **kwargs: Any) -> str:
                  pass

              def get_schema(self) -> Dict[str, Any]:
                  return {
                      "type": "function",
                      "function": {
                          "name": self.name,
                          "description": self.description,
                          "parameters": self.parameters,
                      },
                  }
          ```
    * **子任务 1.2.2: 定义`Plan`和`Step`数据模型 (`core/plan.py`)**
        * **操作:** 在 `core/` 目录下创建 `plan.py` 文件，并填入以下完整内容。
        * **文件内容 (`core/plan.py`):**
          ```python
          from pydantic import BaseModel, Field
          from typing import List, Optional, Dict, Any
          import uuid

          class Step(BaseModel):
              id: int
              description: str
              status: str = Field(default="not_started", description="e.g., not_started, completed, failed")
              result: Optional[str] = Field(default=None, description="The observation or result of executing this step.")
              tool_calls: List[Dict[str, Any]] = Field(default_factory=list, description="Record of tool calls made for this step.")

          class Plan(BaseModel):
              id: str = Field(default_factory=lambda: f"plan_{uuid.uuid4().hex}")
              title: str
              user_request: str
              status: str = Field(default="not_started")
              steps: List[Step] = Field(default_factory=list)
          ```

3. **【任务 1.3】实现与`PlanningTool`完美对齐的`PlanManager`**
    * **子任务 1.3.1: 创建`PlanManager`类 (`core/plan_manager.py`)**
        * **操作:** 创建 `core/plan_manager.py` 文件。**关键：** `PlanManager` 的公共方法名将直接匹配 `PlanningTool` 的 `command`
          枚举值，以实现清晰的1对1映射。
        * **文件内容 (`core/plan_manager.py`):**
          ```python
          from typing import Optional, List, Dict, Any
          import os
          import json
          from .plan import Plan, Step

          class PlanManager:
              _plan: Optional[Plan] = None
              _output_file: str

              def __init__(self, output_file: str = "plan.md"):
                  self._output_file = output_file

              def create(self, title: str, user_request: str, steps: List[str]) -> str:
                  """Corresponds to the 'create' command."""
                  parsed_steps = [Step(id=i, description=desc) for i, desc in enumerate(steps)]
                  self._plan = Plan(title=title, user_request=user_request, steps=parsed_steps)
                  self.write_to_markdown()
                  return f"Plan '{title}' created with ID {self._plan.id} and {len(steps)} steps."

              def get(self) -> str:
                  """Corresponds to the 'get' command."""
                  if not self._plan:
                      return "No active plan found."
                  return self._plan.model_dump_json(indent=2)

              def get_next_step(self) -> str:
                  """Corresponds to the 'get_next_step' command."""
                  if not self._plan: return "Error: No active plan."
                  for step in self._plan.steps:
                      if step.status == "not_started":
                          return step.model_dump_json()
                  return "All steps have been completed. The task is finished."
              
              def mark_step(self, step_id: int, status: str, result: str) -> str:
                  """Corresponds to the 'mark_step' command."""
                  if not self._plan: return "Error: No active plan."
                  if not (0 <= step_id < len(self._plan.steps)): return "Error: Step ID out of bounds."
                  
                  step = self._plan.steps[step_id]
                  step.status = status
                  step.result = result
                  self.write_to_markdown()
                  return f"Step {step_id} of plan {self._plan.id} has been marked as '{status}'."

              def get_status_summary_for_prompt(self) -> str:
                  """A helper method to generate a status summary for the agent's prompt."""
                  if not self._plan: return "No active plan exists. A plan needs to be created first."
                  
                  completed = sum(1 for s in self._plan.steps if s.status == 'completed')
                  total = len(self._plan.steps)
                  summary = f"Plan '{self._plan.title}' is in progress. {completed}/{total} steps completed.\n"
                  
                  next_step_data = self.get_next_step()
                  if "Error" not in next_step_data and "All steps" not in next_step_data:
                      next_step = Step.model_validate_json(next_step_data)
                      summary += f"The next step to execute is ({next_step.id}): {next_step.description}"
                  else:
                      summary += next_step_data
                  return summary

              def write_to_markdown(self):
                  if not self._plan: return

                  if os.path.dirname(self._output_file):
                      os.makedirs(os.path.dirname(self._output_file), exist_ok=True)

                  content = f"# Plan: {self._plan.title} (ID: {self._plan.id})\n\n"
                  content += f"**User Request:** {self._plan.user_request}\n\n"
                  content += "## Steps\n"
                  for step in self._plan.steps:
                      status_icon = "✅" if step.status == "completed" else "❌" if step.status == "failed" else "⏳"
                      content += f"{status_icon} **Step {step.id}:** {step.description}\n"
                      if step.result:
                          content += f"   - **Result:** {step.result}\n"

                  with open(self._output_file, "w", encoding="utf-8") as f:
                      f.write(content)
      ```

4. **【任务 1.4】定义LangGraph的核心状态**
    * **子任务 1.4.1: 创建状态定义文件 (`graph/state.py`)**
        * **操作:** 在 `graph/` 目录下创建 `state.py` 文件。
        * **文件内容 (`graph/state.py`):**
          ```python
          from typing import List, Dict, TypedDict, Optional, Annotated, Any
          import operator
          from core.plan import Plan

          class AgentState(TypedDict):
              messages: Annotated[List[Dict[str, Any]], operator.add]
              plan: Optional[Plan]
              is_finished: bool 
              final_output: Optional[str]
          ```

5. **【任务 1.5】实现 `ToolCollection` 辅助类 (`core/tool_collection.py`)**
    * **操作:** 在`core/`目录下创建`tool_collection.py`文件。
    * **文件内容 (`core/tool_collection.py`):**
      ```python
      from typing import List, Dict, Any
      from .types import BaseTool

      class ToolCollection:
          """A helper class to manage a collection of tools."""
          
          def __init__(self, tools: List[BaseTool] = None):
              # 使用列表推导式以避免在默认参数中使用可变类型
              self._tools: Dict[str, BaseTool] = {tool.name: tool for tool in tools} if tools else {}

          def add(self, tool: BaseTool):
              """Adds a single tool to the collection."""
              self._tools[tool.name] = tool

          def get_tool(self, name: str) -> BaseTool:
              """Retrieves a tool by its name."""
              if name not in self._tools:
                  raise ValueError(f"Tool '{name}' not found in the collection. Available tools: {list(self._tools.keys())}")
              return self._tools[name]
          
          def get_all_tools(self) -> List[BaseTool]:
              """Returns a list of all tool instances."""
              return list(self._tools.values())

          def get_schemas(self) -> List[Dict[str, Any]]:
              """Returns a list of all tool schemas formatted for the LLM API."""
              return [tool.get_schema() for tool in self.get_all_tools()]
      ```

---

### **Phase 2 开发详细步骤计划**

**阶段目标：** 将`think`和`act`的逻辑封装成独立的、可测试的节点函数，并定义图的“路由器”——条件边函数。此阶段完成后，我们将拥有构成整个工作流图的所有功能单元。

**详细步骤：**

1. **【任务 2.1】创建并组织Prompt模板 (`prompts/templates.py`)**
    * **操作:** 在 `prompts/` 目录下创建 `templates.py` 文件。集中管理Prompt可以极大地提升可维护性。
    * **文件内容 (`prompts/templates.py`):**
      ```python
      # 1. 定义Agent的系统级身份和高级指令
      PLANNING_SYSTEM_PROMPT = """You are an expert AI project manager and a world-class software architect. Your primary goal is to autonomously complete user requests by creating and executing a detailed, step-by-step plan.

      - You MUST use the 'planning' tool to manage the plan.
      - First, create a plan using `planning.create`.
      - Then, iteratively get the next step using `planning.get_next_step`.
      - Execute the step using other available tools (e.g., `filesystem`, `shell`).
      - After successful execution, mark the step as completed using `planning.mark_step`.
      - If a tool execution fails, you must mark the step as 'failed' and decide whether to revise the plan or terminate.
      - When all steps are completed, you MUST call the 'terminate' tool to signal the end of the task.
      """

      # 2. 定义在每个思考周期注入的“思考检查清单”模板
      NEXT_STEP_PROMPT_TEMPLATE = """
      ## CURRENT STATE & NEXT ACTION

      **Current Plan Status:**
      {plan_status}

      **Decision Guide:**
      1.  **If no plan exists:** Your immediate priority is to create one. Use the `planning` tool with the `create` command. Analyze the user request to formulate a comprehensive list of steps.
      2.  **If a plan exists:**
          a.  First, use `planning.get_next_step` to identify your immediate task.
          b.  Based on the task description, select the most appropriate tool to execute it.
          c.  If the previous step's tool execution was successful, your next action is to use `planning.mark_step` to record the success.
          d.  If all steps are done, call `terminate`.

      Based on this guide and the message history, determine and call the single next tool.
      """
      ```

2. **【任务 2.2】创建图的逻辑文件 (`graph/nodes.py`)**
    * **操作:** 在 `graph/` 目录下创建 `nodes.py` 文件。这里将存放我们图的“大脑”和“双手”。

3. **【任务 2.3】实现`AgentNode`类（包含思考节点逻辑）**
    * **操作:** 在 `graph/nodes.py` 中，创建一个类来封装与思考相关的逻辑和依赖。这比独立的函数更有利于组织代码。
    * **文件内容 (`graph/nodes.py`):**
      ```python
      import json
      from typing import List
      from langchain_openai import ChatOpenAI
      from .state import AgentState
      from core.plan_manager import PlanManager
      from core.tool_collection import ToolCollection
      from prompts.templates import PLANNING_SYSTEM_PROMPT, NEXT_STEP_PROMPT_TEMPLATE

      class AgentNode:
          def __init__(self, llm: ChatOpenAI, tools: ToolCollection):
              self.llm = llm
              self.tools = tools

          async def call_model(self, state: AgentState, plan_manager: PlanManager) -> dict:
              print("\n--- AGENT: THINKING ---")
              
              messages = state["messages"]
              
              # 注入系统身份 (仅在对话开始时)
              if not any(m["role"] == "system" for m in messages):
                  system_message = {"role": "system", "content": PLANNING_SYSTEM_PROMPT}
                  messages = [system_message] + messages

              # 准备并注入动态的“思考检查清单”
              current_plan_status = plan_manager.get_status_summary_for_prompt()
              next_step_prompt = NEXT_STEP_PROMPT_TEMPLATE.format(
                  plan_status=current_plan_status
              )
              
              # 将思考清单作为最后一条user消息注入
              prompt_injection = {"role": "user", "content": next_step_prompt}
              
              # 准备绑定了工具的LLM
              llm_with_tools = self.llm.bind_tools(self.tools.get_all_tools())
              
              # 调用LLM
              response = await llm_with_tools.ainvoke(messages + [prompt_injection])
              
              # 返回对状态的更新：只返回新的assistant消息
              return {"messages": [response]}
      ```

4. **【任务 2.4】实现`ActionNode`类（包含行动节点逻辑）**
    * **操作:** 在 `graph/nodes.py` 文件中追加`ActionNode`类的实现。
    * **文件内容 (`graph/nodes.py` - 追加):**
      ```python
      import json
      from typing import List
      from .state import AgentState
      from core.tool_collection import ToolCollection

      class ActionNode:
          def __init__(self, tools: ToolCollection):
              self.tools = tools

          async def execute_tools(self, state: AgentState) -> dict:
              print("\n--- ACTION: EXECUTING TOOLS ---")
              
              last_message = state["messages"][-1]
              if not hasattr(last_message, 'tool_calls') or not last_message.tool_calls:
                  return {}

              tool_calls = last_message.tool_calls
              print(f"Found {len(tool_calls)} tool calls to execute.")

              is_finished = False
              final_output = None
              results = []
              for tool_call in tool_calls:
                  tool_name = tool_call["name"]
                  tool_args = tool_call["args"]
                  
                  print(f"  - Executing: {tool_name}({json.dumps(tool_args)})")
                  
                  try:
                      tool_instance = self.tools.get_tool(tool_name)
                      observation = await tool_instance.run(**tool_args)
                  except Exception as e:
                      observation = f"Error executing tool '{tool_name}': {e}"
                      print(f"  - Error: {observation}")

                  results.append({
                      "tool_call_id": tool_call["id"],
                      "role": "tool",
                      "name": tool_name,
                      "content": str(observation),
                  })
      
                  if tool_name == "terminate":
                      is_finished = True
                      final_output = observation
              
              return {
                "messages": results,
                "is_finished": is_finished,
                "final_output": final_output,
            }
      ```

5. **【任务 2.5】实现基于状态的条件边函数 (`graph/router.py`)**
    * **操作:** 创建`graph/router.py`文件，并实现我们新的、更优越的路由器逻辑。
    * **文件内容 (`graph/router.py`):**
      ```python
      from .state import AgentState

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
          # ...就结束循环
          return "end"

      def route_after_action(state: AgentState) -> str:
          """
          Router that decides the next step after the ACTION node (tool execution).
          This is where your improved logic shines.
          """
          # **关键逻辑：检查状态中的final_output字段**
          # 如果 `final_output` 被设置了（由TerminateTool完成）...
          if state.get("is_finished", False):
              # ...则任务结束
              print("    - Decision: 'is_finished' is True. End of run.")
              return "end"
          
          # 如果没有结束信号，则必须回到Agent节点，让它处理工具执行的结果
          print("    - Decision: No termination signal. Return to agent for next thought.")
          return "agent"
      ```

6. **【任务 2.6 `TerminateTool` 实现**

* **操作:** 实现通过构造函数注入 `AgentState` 的 `TerminateTool`。
* **文件内容 (`tools/terminate.py`):**
    ```python
        from core.types import BaseTool

        class TerminateTool(BaseTool):
            name = "terminate"
            description = "Call this to signal that the user's request has been fully completed. Use it as the very last step."
            parameters = {
                "type": "object",
                "properties": {
                    "final_message": {
                        "type": "string",
                        "description": "The final summary message for the user."
                    }
                },
                "required": ["final_message"]
            }

            async def run(self, final_message: str = "Task completed successfully.") -> str:
                # 它只返回最终消息。状态变更的职责完全交给了ActionNode。
                return f"Termination signal received. Final output: {final_message}"
   ```

7. **【任务 2.7 实现功能丰富的 `PlanningTool`**

* **操作:** 在 `tools/` 目录下创建 `planning.py` 文件。
* **文件内容 (`tools/planning.py`):**
    ```python
    from core.types import BaseTool
    from core.plan_manager import PlanManager
    from typing import Any, List

    # 1. 定义与参考图片完全对齐的JSON Schema
    # 这个Schema现在将由PlanningTool自己持有
    PLANNING_TOOL_PARAMETERS = {
        "type": "object",
        "properties": {
            "command": {
                "description": "The specific planning command to execute.",
                "type": "string",
                "enum": [
                    "create",
                    "get",
                    "get_next_step",
                    "mark_step",
                    # 在此可以继续添加 update, list, delete 等命令
                ],
            },
            "title": { "type": "string", "description": "The title for a new plan (used with 'create')." },
            "user_request": { "type": "string", "description": "The original user request (used with 'create')." },
            "steps": {
                "type": "array",
                "items": {"type": "string"},
                "description": "A list of plan steps (used with 'create')."
            },
            "step_id": { "type": "integer", "description": "The ID of the step to operate on." },
            "status": { "type": "string", "description": "The new status for a step (e.g., 'completed')." },
            "result": { "type": "string", "description": "The observation or result for a completed step." }
        },
        "required": ["command"],
    }

    # 2. 实现工具类
    class PlanningTool(BaseTool):
        name: str = "planning"
        description: str = "Manages the entire lifecycle of a task plan, including creation, status tracking, and step-by-step progression."
        parameters: dict = PLANNING_TOOL_PARAMETERS

        def __init__(self, plan_manager: PlanManager):
            self.plan_manager = plan_manager

        async def run(self, command: str, **kwargs: Any) -> str:
            """
            Dynamically dispatches the command to the corresponding method in PlanManager.
            """
            print(f"\n--- PLANNING TOOL: Executing command '{command}' ---")
            try:
                # 使用getattr动态调用PlanManager中与command同名的方法
                method_to_call = getattr(self.plan_manager, command)
                return method_to_call(**kwargs)
            except AttributeError:
                return f"Error: The command '{command}' is not a valid method of PlanManager."
            except Exception as e:
                return f"An error occurred while executing command '{command}': {e}"
    ```

---

### **第三部分：Phase 3 开发详细步骤计划**

**阶段目标：** 将`Phase 1`的所有组件（工具、PlanManager）和`Phase 2`的所有逻辑单元（节点、路由器）**正确地**组装成一个完整、可运行、可演示的LangGraph工作流。

**详细步骤：**

1. **【任务 3.1】创建图的工作流构建文件 (`graph/workflow.py`)**
    * **操作:** 在 `graph/` 目录下创建 `workflow.py` 文件。这里将是我们用声明式代码“绘制”Agent工作流程图的地方。这个文件将是整个框架的“总装图纸”。
    * **文件内容 (`graph/workflow.py`):**
      ```python
      from langgraph.graph import StateGraph, END
      from functools import partial
      from typing import List

      # 导入所有需要的组件
      from .state import AgentState
      from .nodes import AgentNode, ActionNode
      from .router import route_after_thinking, route_after_action
      from core.tool_collection import ToolCollection
      from core.plan_manager import PlanManager
      from langchain_openai import ChatOpenAI
      from core.types import BaseTool

      def build_graph(
          llm: ChatOpenAI, 
          plan_manager: PlanManager, 
          tools: List[BaseTool]
      ):
          """
          Builds and compiles the LangGraph workflow with corrected dependencies.
          """
          # 1. 初始化工具集合
          tool_collection = ToolCollection(tools)

          # 2. 初始化节点类的实例
          agent_node = AgentNode(llm, tool_collection)
          action_node = ActionNode(tool_collection)

          # 3. 使用functools.partial来绑定额外的、运行时才有的依赖 (plan_manager)
          # 这使得AgentNode的定义保持通用，而在这里进行具体的绑定
          think = partial(agent_node.call_model, plan_manager=plan_manager)
          act = action_node.execute_tools
          # 4. 初始化图
          workflow = StateGraph(AgentState)
          
          # 5. 添加节点
          # 节点名与绑定的函数/方法相关联
          workflow.add_node("agent", think)
          workflow.add_node("action", act)
          
          # 6. 设置图的入口点
          workflow.set_entry_point("agent")
          
          # 7. 添加条件边
          workflow.add_conditional_edges(
              "agent",
              route_after_thinking,
              {
                  "action": "action",
                  "end": END,
              }
          )
          workflow.add_conditional_edges(
              "action",
              route_after_action,
              {
                  "agent": "agent",
                  "end": END,
              }
          )
          
          # 8. 编译图，生成一个可运行的应用实例
          print("Graph compiled successfully.")
          return workflow.compile()
      ```

---