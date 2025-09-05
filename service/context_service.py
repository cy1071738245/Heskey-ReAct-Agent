"""
上下文检索服务
当Step.context为空时，根据Step.description检索相关上下文
"""
import logging

from tools.knowledge import KnowledgeTool

logger = logging.getLogger(__name__)


class ContextService:
    """上下文检索服务"""

    def __init__(self):
        """初始化上下文检索服务"""
        self.knowledge_tool = KnowledgeTool(
            chroma_db_path="./knowledge_base_db",
            embedding_model="./models/bge-small-zh-v1.5",
            rerank_model="./models/bge-reranker-base",
        )

    async def get_context_for_step(self, step_description: str, context_type: str) -> str:
        """
        根据步骤描述检索相关上下文
        
        Args:
            step_description: 步骤描述
            context_type: 上下文类型
            
        Returns:
            检索到的上下文信息
        """
        if not step_description:
            return ""

        try:
            logger.info(f"为步骤检索上下文: {step_description}")

            # 直接用步骤描述检索知识库
            result = await self.knowledge_tool.run(
                query=step_description,
                collection_name=context_type,
                top_k=3,
                rerank=True,
                rerank_top_k=2
            )

            if result and "找到" in result and "条相关知识库内容" in result:
                logger.info(f"成功检索到上下文，长度: {len(result)}")
                return result
            else:
                logger.warning(f"未检索到相关上下文: {step_description}")
                return ""

        except Exception as e:
            logger.error(f"检索上下文时发生错误: {e}")
            return ""


# 全局实例
context_service = ContextService()
