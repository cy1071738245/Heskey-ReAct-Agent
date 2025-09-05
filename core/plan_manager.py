import os
from typing import Optional, List

from .plan import Plan, Step


class PlanManager:
    _plan: Optional[Plan] = None
    _output_file: str

    def __init__(self, output_file: str = "plan.md"):
        self._output_file = output_file

    @property
    def plan(self):
        return self._plan

    @property
    def output_file(self):
        return self._output_file

    @property
    def current_step(self):
        if not self._plan:
            return None
        for step in self._plan.steps:
            if step.status != "completed":
                return step
        return self._plan.steps[-1]

    def create(self, title: str, user_request: str, steps: List[str]) -> str:
        """Corresponds to the 'create' command."""
        parsed_steps = [Step(id=i + 1, description=desc) for i, desc in enumerate(steps)]
        self._plan = Plan(title=title, user_request=user_request, steps=parsed_steps)
        self.write_to_markdown()
        return "Plan created."

    def get(self) -> str:
        """Corresponds to the 'get' command."""
        if not self._plan:
            return "No active plan found."
        return self._plan.model_dump_json(indent=2)

    def get_next_step(self) -> str:
        """Corresponds to the 'get_next_step' command."""
        if not self._plan:
            return "Error: No active plan."
        for step in self._plan.steps:
            if step.status != "completed":
                return step.model_dump_json()
        return "All steps have been completed. The task is finished."

    def mark_step(self, step_id: int, status: str, result: str = None, detailed_result: str = None) -> str:
        """标记步骤完成状态，支持记录详细执行信息"""
        if not self._plan:
            return "Error: No active plan."
        if not (0 < step_id <= len(self._plan.steps)):
            return f"Error: Step ID {step_id} out of bounds. The plan has {len(self._plan.steps)} steps."

        step = self._plan.steps[step_id - 1]
        old_status = step.status
        step.status = status
        if result:
            step.result = result

        # 记录详细执行信息到tool_calls字段中
        if detailed_result:
            from datetime import datetime
            detail_record = {
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "type": "execution_detail",
                "content": detailed_result
            }
            step.tool_calls.append(detail_record)

        self.write_to_markdown()
        return f"Step {step_id} status updated from {old_status} to {status}"

    def insert(self, step_id: int, step_description: str) -> str:
        """Inserts a new step after a given step_id and renumbers subsequent steps."""
        if not self._plan:
            return "Error: No active plan."
        if not (0 <= step_id <= len(self._plan.steps)):
            return f"Error: Step ID {step_id} out of bounds. The plan has {len(self._plan.steps)} steps."

        insert_index = step_id
        new_step = Step(id=0, description=step_description)
        self._plan.steps.insert(insert_index, new_step)

        self._renumber_steps()
        self.write_to_markdown()
        return "OK"

    def update(self, plan_title: str = None, plan_user_request: str = None,
               step_id: int = None, step_description: str = None) -> str:
        """Corresponds to the 'update' command."""
        if not self._plan:
            return "Error: No active plan to update."

        updates = []

        # 更新计划标题
        if plan_title:
            old_title = self._plan.title
            self._plan.title = plan_title
            updates.append(f"Title updated from '{old_title}' to '{plan_title}'")

        # 更新用户请求
        if plan_user_request:
            self._plan.user_request = plan_user_request
            updates.append(f"User request updated")

        # 更新特定步骤的描述
        if step_id is not None and step_description:
            if not (0 < step_id <= len(self._plan.steps)):
                return "Error: Step ID out of bounds."

            old_desc = self._plan.steps[step_id - 1].description
            self._plan.steps[step_id - 1].description = step_description
            updates.append(f"Step {step_id} description updated from '{old_desc}' to '{step_description}'")

        if not updates:
            return "Error: No valid update parameters provided."

        self.write_to_markdown()
        return "OK"

    def list(self) -> str:
        """Corresponds to the 'list' command."""
        if not self._plan:
            return "Error: No active plan to list."

        result = f"Plan: {self._plan.title} (ID: {self._plan.id})\n"
        result += f"User Request: {self._plan.user_request}\n"
        result += f"Total Steps: {len(self._plan.steps)}\n\n"

        if not self._plan.steps:
            result += "No steps defined."
        else:
            result += "Steps Overview:\n"
            for step in self._plan.steps:
                status_icon = "✅" if step.status == "completed" else "❌" if step.status == "failed" else "⏳"
                result += f"{status_icon} [{step.id}] {step.description} ({step.status})\n"
                if step.result:
                    result += f"    └─ Result: {step.result[:50]}{'...' if len(step.result) > 50 else ''}\n"

        return result

    def delete(self, step_id: int = None) -> str:
        """Corresponds to the 'delete' command."""
        if not self._plan:
            return "Error: No active plan to delete from."

        if step_id is None:
            return "Error: No step id provided."
            # # 删除整个计划
            # plan_title = self._plan.title
            # plan_id = self._plan.id
            # self._plan = None
            #
            # # 删除计划文件
            # if os.path.exists(self._output_file):
            #     os.remove(self._output_file)
            #
            # return f"Plan '{plan_title}' (ID: {plan_id}) has been completely deleted."

        else:
            # 删除特定步骤
            if not (0 < step_id <= len(self._plan.steps)):
                return f"Error: Step ID {step_id} is out of bounds."
            self._plan.steps.pop(step_id - 1)

            self._renumber_steps()
            self.write_to_markdown()
            return "OK"

    def _renumber_steps(self):
        """A private helper to renumber all steps after an insert or delete."""
        if not self._plan:
            return
        for i, step in enumerate(self._plan.steps):
            step.id = i + 1

    def get_status_summary_for_prompt(self) -> str:
        """A helper method to generate a status summary for the agent's prompt."""
        if not self._plan:
            return "Error: No active plan exists. A plan needs to be created first."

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
        """
        Writes the current plan to a markdown file.
        """
        if not self._output_file:
            return
        if not self._plan or not self._plan.steps:
            return

        if os.path.dirname(self._output_file):
            os.makedirs(os.path.dirname(self._output_file), exist_ok=True)

        content = f"# Plan: {self._plan.title} (ID: {self._plan.id})\n\n"
        content += f"**User Request:** {self._plan.user_request}\n\n"
        content += "## Steps\n"

        for step in self._plan.steps:
            status_icon = "✅" if step.status == "completed" else "❌" if step.status == "failed" \
                else "➡️" if step.status == "in_progress" else "⏳"
            content += f"{status_icon} **Step {step.id}:** {step.description}\n\n"

            if step.result:
                content += f" - **Result:** {step.result}\n\n"

            # 添加详细的执行信息
            if step.tool_calls:
                execution_details = [call for call in step.tool_calls if call.get("type") == "execution_detail"]
                if execution_details:
                    content += f" - **Execution Details:**\n"
                    for detail in execution_details[-10:]:
                        timestamp = detail.get("timestamp", "")
                        detail_content = detail.get("content", "")[:200]
                        if len(detail.get("content", "")) > 200:
                            detail_content += "..."
                        content += f"   - [{timestamp}] \n{detail_content}\n"
                    content += "\n"

                # 显示工具调用统计
                tool_calls = [call for call in step.tool_calls if call.get("type") != "execution_detail"]
                if tool_calls:
                    content += f" - **Tools Used:** {len(tool_calls)} tool calls\n\n"

        with open(self._output_file, "w", encoding="utf-8") as f:
            f.write(content)
