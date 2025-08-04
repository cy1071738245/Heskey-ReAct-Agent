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
