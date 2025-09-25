import logging
from typing import List, Dict, Any, Optional

import chromadb
from sentence_transformers import SentenceTransformer, CrossEncoder

from core.types import BaseTool

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

KNOWLEDGE_TOOL_PARAMETERS = {
    "type": "object",
    "properties": {
        "query": {
            "type": "string",
            "description": "The specific question or keyword phrase to search for in the knowledge base.",
        },
        "collection_name": {
            "type": "string",
            "description": "The specific knowledge base collection to search in. Defaults to 'knowledge_base'.",
            "default": "knowledge_base"
        },
        "top_k": {
            "type": "integer",
            "description": "The number of initial candidates to retrieve from the vector database. A larger 'k' increases recall but is slower. Defaults to 10.",
            "default": 10
        },
        "rerank": {
            "type": "boolean",
            "description": "Whether to use a more precise (but slower) cross-encoder model to rerank the initial results. Set to False for quick searches. Defaults to True.",
            "default": True
        },
        "rerank_top_k": {
            "type": "integer",
            "description": "The final number of top results to return after the reranking phase. Defaults to 3.",
            "default": 3
        },
        "metadata_filter": {
            "type": "object",
            "description": "metadata filtering conditions, such as {'category': 'testing'}",
            "default": None
        }
    },
    "required": ["query"],
}


class KnowledgeTool(BaseTool):
    name: str = "knowledge_search"
    description: str = (
        "Performs a two-stage search on a knowledge base to find the most relevant information. "
        "Stage 1 (Recall): A fast vector search retrieves an initial set of candidate documents. "
        "Stage 2 (Rerank): A more powerful cross-encoder model re-ranks these candidates for higher precision. "
        "Use this tool to get authoritative answers based on internal documentation, principles, and technical specifications."
        "Support result filtering through metadata."
    )
    parameters: dict = KNOWLEDGE_TOOL_PARAMETERS

    def __init__(
            self,
            chroma_db_path: str = None,
            embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2",
            rerank_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2",
            description: str = None
    ):
        """
        初始化知识检索工具
        
        Args:
            chroma_db_path: ChromaDB数据库路径
            embedding_model: 用于向量检索的embedding模型
            rerank_model: 用于重排序的模型
            description: 工具描述
        """
        self.chroma_db_path = chroma_db_path
        self.embedding_model_name = embedding_model
        self.rerank_model_name = rerank_model

        # 初始化ChromaDB客户端
        self.chroma_client = chromadb.PersistentClient(path=chroma_db_path) if chroma_db_path else chromadb.Client()

        # 初始化embedding模型
        self.embedding_model = SentenceTransformer(embedding_model)

        # 初始化重排序模型
        self.rerank_model = CrossEncoder(rerank_model)

        if description:
            self.description = description

        logger.info(f"KnowledgeTool initialized with embedding model: {embedding_model}")
        logger.info(f"Rerank model: {rerank_model}")

    async def run(
            self,
            query: str,
            collection_name: str = "knowledge_base",
            top_k: int = 10,
            rerank: bool = True,
            rerank_top_k: int = 3,
            metadata_filter: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        执行知识库检索
        
        Args:
            query: 查询文本
            collection_name: 知识库集合名称
            top_k: 检索返回的最大结果数
            rerank: 是否进行重排序
            rerank_top_k: 重排序后返回的最大结果数
            metadata_filter: metadata过滤条件，例如 {'category': 'testing'}
            
        Returns:
            格式化的检索结果
        """
        print(f"\n--- 知识库检索工具: 搜索 '{query}' ---")
        if metadata_filter:
            print(f"--- 使用metadata过滤: {metadata_filter} ---")

        try:
            # 步骤1: 从知识库中检索相关文档
            documents = self._retrieve_documents(query, collection_name, top_k, metadata_filter)

            if not documents:
                filter_msg = f" (使用过滤条件: {metadata_filter})" if metadata_filter else ""
                return f"在知识库集合 '{collection_name}' 中未找到与查询 '{query}' 相关的内容{filter_msg}。"

            # 步骤2: 如果启用重排序，对文档进行重排序
            if rerank and len(documents) > 1:
                documents = self._rerank_documents(query, documents, rerank_top_k)
            elif not rerank:
                documents = documents[:rerank_top_k]

            # 步骤3: 格式化并返回结果
            result = self._format_results(documents, rerank)

            print(f"知识库检索完成，返回 {len(documents)} 条结果")
            return result

        except Exception as e:
            error_msg = f"知识库检索过程中发生错误: {str(e)}"
            logger.error(error_msg)
            return error_msg

    def _get_or_create_collection(self, collection_name: str):
        """获取或创建集合"""
        try:
            collection = self.chroma_client.get_collection(name=collection_name)
            logger.info(f"Found existing collection: {collection_name}")
        except Exception:
            # 如果集合不存在，创建新集合
            collection = self.chroma_client.create_collection(
                name=collection_name,
                metadata={"hnsw:space": "cosine"}
            )
            logger.info(f"Created new collection: {collection_name}")
        return collection

    def _build_where_clause(self, metadata_filter: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        构建ChromaDB兼容的where子句
        
        Args:
            metadata_filter: 用户提供的metadata过滤条件
            
        Returns:
            ChromaDB兼容的where子句
        """
        if not metadata_filter:
            return None

        # 如果只有一个条件，直接返回
        if len(metadata_filter) == 1:
            return metadata_filter

        # 如果有多个条件，使用$and操作符
        conditions = []
        for key, value in metadata_filter.items():
            conditions.append({key: value})

        return {"$and": conditions}

    def _retrieve_documents(
            self,
            query: str,
            collection_name: str,
            top_k: int,
            metadata_filter: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        从知识库中检索相关文档
        
        Args:
            query: 查询文本
            collection_name: 集合名称
            top_k: 返回的文档数量
            metadata_filter: metadata过滤条件
            
        Returns:
            检索到的文档列表
        """
        try:
            collection = self._get_or_create_collection(collection_name)

            # 生成查询向量
            query_embedding = self.embedding_model.encode([query]).tolist()

            # 构建query参数
            query_params = {
                "query_embeddings": query_embedding,
                "n_results": top_k,
                "include": ["documents", "metadatas", "distances"]
            }

            # 如果有metadata过滤条件，构建where子句
            if metadata_filter:
                where_clause = self._build_where_clause(metadata_filter)
                if where_clause:
                    query_params["where"] = where_clause
                    logger.info(f"使用metadata过滤条件: {metadata_filter} -> where: {where_clause}")

            # 执行向量检索
            results = collection.query(**query_params)

            documents = []
            if results["documents"] and len(results["documents"]) > 0:
                for i in range(len(results["documents"][0])):
                    doc = {
                        "content": results["documents"][0][i],
                        "metadata": results["metadatas"][0][i] if results["metadatas"][0] else {},
                        "distance": results["distances"][0][i] if results["distances"][0] else 0.0,
                        "id": results["ids"][0][i] if results["ids"][0] else f"doc_{i}"
                    }
                    documents.append(doc)

            logger.info(f"Retrieved {len(documents)} documents from collection: {collection_name}")
            return documents

        except Exception as e:
            logger.error(f"Error retrieving documents: {str(e)}")
            return []

    def _rerank_documents(
            self,
            query: str,
            documents: List[Dict[str, Any]],
            rerank_top_k: int
    ) -> List[Dict[str, Any]]:
        """
        对检索到的文档进行重排序
        
        Args:
            query: 查询文本
            documents: 检索到的文档列表
            rerank_top_k: 重排序后返回的文档数量
            
        Returns:
            重排序后的文档列表
        """
        if not documents:
            return documents

        try:
            # 构建查询-文档对
            query_doc_pairs = []
            for doc in documents:
                query_doc_pairs.append([query, doc["content"]])

            # 计算重排序分数
            rerank_scores = self.rerank_model.predict(query_doc_pairs)

            # 为文档添加重排序分数
            for i, doc in enumerate(documents):
                doc["rerank_score"] = float(rerank_scores[i])

            # 按重排序分数排序并返回top_k结果
            reranked_docs = sorted(documents, key=lambda x: x["rerank_score"], reverse=True)
            reranked_docs = reranked_docs[:rerank_top_k]

            logger.info(f"Reranked documents, returning top {len(reranked_docs)} results")
            return reranked_docs

        except Exception as e:
            logger.error(f"Error reranking documents: {str(e)}")
            # 如果重排序失败，返回原始文档
            return documents[:rerank_top_k]

    def _format_results(self, documents: List[Dict[str, Any]], rerank: bool) -> str:
        """
        格式化检索结果
        
        Args:
            documents: 文档列表
            rerank: 是否进行了重排序
            
        Returns:
            格式化的结果字符串
        """
        if not documents:
            return "未找到相关的知识库内容。"

        formatted_results = [f"找到 {len(documents)} 条相关知识库内容：\n"]

        for i, doc in enumerate(documents, 1):
            result_text = f"## 结果 {i}\n"
            result_text += f"**内容**: {doc['content'][:500]}{'...' if len(doc['content']) > 500 else ''}\n"

            # 添加相似度信息
            if 'distance' in doc:
                similarity = 1 - doc['distance']  # 将距离转换为相似度
                result_text += f"**相似度**: {similarity: .3f}\n"

            # 如果有重排序分数，显示它
            if rerank and 'rerank_score' in doc:
                result_text += f"**重排序分数**: {doc['rerank_score']: .3f}\n"

            # 添加元数据
            if doc.get('metadata'):
                metadata_str = ", ".join([f"{k}: {v}" for k, v in doc['metadata'].items() if k and v])
                if metadata_str:
                    result_text += f"**元数据**: {metadata_str}\n"

            result_text += "\n"
            formatted_results.append(result_text)

        return "".join(formatted_results)

    def add_documents(
            self,
            documents: List[str],
            metadatas: Optional[List[Dict[str, Any]]] = None,
            collection_name: str = "knowledge_base"
    ) -> str:
        """
        向知识库添加文档
        
        Args:
            documents: 文档内容列表
            metadatas: 文档元数据列表
            collection_name: 集合名称
            
        Returns:
            操作结果描述
        """
        try:
            collection = self._get_or_create_collection(collection_name)

            # 生成文档向量
            embeddings = self.embedding_model.encode(documents).tolist()

            # 生成文档ID
            ids = [f"doc_{i}_{hash(doc) % 1000000}" for i, doc in enumerate(documents)]

            # 添加文档到集合
            collection.add(
                embeddings=embeddings,
                documents=documents,
                metadatas=metadatas or [{}] * len(documents),
                ids=ids
            )

            result = f"成功向集合 '{collection_name}' 添加了 {len(documents)} 个文档。"
            logger.info(result)
            return result

        except Exception as e:
            error_msg = f"添加文档时发生错误: {str(e)}"
            logger.error(error_msg)
            return error_msg
