import asyncio
import traceback
from typing import Optional, Dict, Any, List

from langchain_core.tools.base import BaseTool as LangchainBaseTool
from langchain_mcp_adapters.client import MultiServerMCPClient

from core.types import BaseTool


class LangchainToolWrapper(BaseTool):
    """包装 LangChain BaseTool 使其兼容 BaseTool 接口"""

    def __init__(self, langchain_tool: LangchainBaseTool):
        self.langchain_tool = langchain_tool
        self.name = langchain_tool.name
        self.description = langchain_tool.description

        # 转换 args_schema 为 parameters 格式
        if hasattr(langchain_tool, 'args_schema') and langchain_tool.args_schema:
            if isinstance(langchain_tool.args_schema, dict):
                # 如果是字典形式的 JSON schema
                self.parameters = langchain_tool.args_schema
            else:
                # 如果是 Pydantic 模型
                schema = langchain_tool.args_schema.model_json_schema()
                self.parameters = {
                    "type": "object",
                    "properties": schema.get("properties", {}),
                    "required": schema.get("required", [])
                }
        else:
            # 从工具的 args 属性获取
            try:
                args = langchain_tool.args
                self.parameters = {
                    "type": "object",
                    "properties": args,
                    "required": list(args.keys()) if args else []
                }
            except:
                self.parameters = {"type": "object", "properties": {}}

    async def run(self, **kwargs: Any) -> str:
        """异步运行工具，将调用委托给 LangChain 工具"""
        try:
            # 检查工具是否有异步运行方法
            if hasattr(self.langchain_tool, 'arun'):
                result = await self.langchain_tool.arun(kwargs)
            else:
                # 使用同步运行方法
                result = self.langchain_tool.run(kwargs)

            # 确保返回字符串
            if isinstance(result, str):
                return result
            else:
                return str(result)
        except Exception as e:
            return f"工具执行失败: {str(e)}"


class MCPToolManager:
    """MCP 工具管理器，负责连接 MCP 服务并转换工具"""

    def __init__(self):
        self.client: Optional[MultiServerMCPClient] = None

    async def initialize_tools(self, mcp_servers_config: Dict[str, Dict[str, Any]]) -> List[BaseTool]:
        """
        初始化 MCP 工具
        
        Args:
            mcp_servers_config: MCP 服务器配置字典，格式如：
            {
                "context7": {
                    "command": "npx",
                    "args": ["-y", "@upstash/context7-mcp@latest"]
                }
            }
        
        Returns:
            包装后的 BaseTool 列表
        """
        wrapped_tools = []
        if not mcp_servers_config:
            return wrapped_tools

        try:
            self.client = MultiServerMCPClient(mcp_servers_config)

            # 直接获取所有工具
            langchain_tools = await self.client.get_tools()

            print(f"从 MCP 获取到 {len(langchain_tools)} 个原始工具")

            # 包装每个工具
            for langchain_tool in langchain_tools:
                try:
                    wrapped_tool = LangchainToolWrapper(langchain_tool)
                    wrapped_tools.append(wrapped_tool)
                    print(f"✅ 成功包装工具: {langchain_tool.name}")
                except Exception as e:
                    print(f"⚠️ 包装工具 {getattr(langchain_tool, 'name', 'unknown')} 时出错: {e}")

            return wrapped_tools

        except Exception as e:
            print(f"初始化 MCP 工具时出错: {str(e)}")
            traceback.print_exc()
            return []

    async def close(self) -> None:
        """关闭底层 MCP 连接，释放资源"""
        # MultiServerMCPClient 本身没有 close，但会话会在上下文退出时自动关闭
        # 这里把引用丢掉，让 GC 回收即可
        self.client = None


# 便捷函数
async def get_mcp_tools(mcp_servers_config: Dict[str, Dict[str, Any]]) -> List[BaseTool]:
    """
    便捷函数：获取 MCP 工具列表
    
    Args:
        mcp_servers_config: MCP 服务器配置
    
    Returns:
        BaseTool 列表
    """
    manager = MCPToolManager()
    try:
        tools = await manager.initialize_tools(mcp_servers_config)
        return tools
    finally:
        # 确保资源被释放
        await manager.close()


# 使用示例
if __name__ == "__main__":
    async def main():
        config = {
            "context7": {
                "command": "npx",
                "args": [
                    "-y",
                    "@upstash/context7-mcp@latest"
                ],
                "transport": "stdio"
            },
            "shadcn-ui-server": {
                "command": "npx",
                "args": [
                    "-y",
                    "shadcn-ui-mcp-server"
                ],
                "transport": "stdio"
            }
        }

        tools = await get_mcp_tools(config)
        print(f"成功加载 {len(tools)} 个工具: ")
        for tool in tools:
            print(f"- 工具名: {tool.name}\n工具描述: {tool.description}\n参数: {tool.get_schema()}")


    asyncio.run(main())
