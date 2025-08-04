from tavily import TavilyClient

from core.types import BaseTool

SEARCH_TOOL_PARAMETERS = {
    "type": "object",
    "properties": {
        "query": {
            "type": "string",
            "description": "The search query to find information on the internet. "
                           "Should be a concise question or a set of keywords.",
        },
        "include_answer": {
            "type": "boolean",
            "description": "Set to True to get a direct answer to the query if available. Defaults to False.",
            "default": False
        },
        "max_results": {
            "type": "integer",
            "description": "The maximum number of search results to return. Defaults to 5.",
            "default": 5
        }
    },
    "required": ["query"],
}


class SearchTool(BaseTool):
    name: str = "search"
    description: str = "Performs an internet search to find real-time information, " \
                       "answer questions about current events, or look up facts."
    parameters: dict = SEARCH_TOOL_PARAMETERS

    _tavily_client: TavilyClient

    def __init__(self, api_key: str):
        if not api_key:
            raise ValueError("tavily api_key is required.")
        self._tavily_client = TavilyClient(api_key=api_key)

    async def run(self, query: str, include_answer: bool = False, max_results: int = 5) -> str:
        """
        Executes the search using the Tavily client.
        """
        print(f"\n--- SEARCH TOOL: Searching for '{query}' ---")
        try:
            # Tavily SDK是同步的，我们需要在异步方法中调用它
            # 在真实应用中，可以使用 asyncio.to_thread 来避免阻塞事件循环
            # 但对于快速实现，直接调用通常也可以
            response = self._tavily_client.search(
                query=query,
                search_depth="advanced",  # 使用更深度的搜索
                include_answer=include_answer,
                max_results=max_results
            )

            # 格式化输出，使其对LLM更友好
            if include_answer and response.get("answer"):
                return f"Answer: {response['answer']}\nSources: {response['results']}"

            # 如果没有直接答案，返回格式化的搜索结果
            formatted_results = "\n\n".join(
                [f"Title: {res['title']}\nURL: {res['url']}\nSnippet: {res['content']}" for res in
                 response.get("results", [])]
            )
            return f"Found {len(response.get('results', []))} results: \n{formatted_results}"

        except Exception as e:
            return f"Error during search: {e}"
