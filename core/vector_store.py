"""
向量数据库抽象接口
支持多种向量数据库后端的统一接口
"""
import json
import os
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Dict, Any, Optional


@dataclass
class VectorDocument:
    """向量文档数据结构"""
    id: str
    text: str
    metadata: Dict[str, Any]
    vector: Optional[List[float]] = None


class VectorStoreInterface(ABC):
    """向量数据库统一接口"""

    @abstractmethod
    async def add_documents(self, documents: List[VectorDocument]) -> bool:
        """添加文档到向量数据库"""
        pass

    @abstractmethod
    async def search(
            self,
            query: str,
            k: int = 5,
            filter_dict: Optional[Dict[str, Any]] = None
    ) -> List[VectorDocument]:
        """搜索相似文档"""
        pass

    @abstractmethod
    async def delete_documents(self, ids: List[str]) -> bool:
        """删除指定文档"""
        pass

    @abstractmethod
    async def update_document(self, doc_id: str, document: VectorDocument) -> bool:
        """更新文档"""
        pass


class SimpleFileVectorStore(VectorStoreInterface):
    """
    简单的基于文件的向量存储实现
    使用关键词匹配作为相似度计算的临时方案
    """

    def __init__(self, store_file: str = "knowledge_base.json"):
        self.store_file = store_file
        self._ensure_store_file()

    def _ensure_store_file(self):
        """确保存储文件存在"""
        if not os.path.exists(self.store_file):
            with open(self.store_file, 'w', encoding='utf-8') as f:
                json.dump([], f)

    def _load_documents(self) -> List[Dict[str, Any]]:
        """加载所有文档"""
        try:
            with open(self.store_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return []

    def _save_documents(self, documents: List[Dict[str, Any]]):
        """保存文档到文件"""
        with open(self.store_file, 'w', encoding='utf-8') as f:
            json.dump(documents, f, ensure_ascii=False, indent=2)

    async def add_documents(self, documents: List[VectorDocument]) -> bool:
        """添加文档"""
        try:
            existing_docs = self._load_documents()

            for doc in documents:
                doc_dict = {
                    "id": doc.id,
                    "text": doc.text,
                    "metadata": doc.metadata,
                    "vector": doc.vector
                }
                existing_docs.append(doc_dict)

            self._save_documents(existing_docs)
            return True
        except Exception as e:
            print(f"Error adding documents: {e}")
            return False

    async def search(
            self,
            query: str,
            k: int = 5,
            filter_dict: Optional[Dict[str, Any]] = None
    ) -> List[VectorDocument]:
        """搜索文档（简单关键词匹配）"""
        documents = self._load_documents()
        results = []
        query_lower = query.lower()

        for doc_dict in documents:
            # 应用过滤条件
            if filter_dict:
                metadata = doc_dict.get("metadata", {})
                if not all(metadata.get(k) == v for k, v in filter_dict.items()):
                    continue

            # 简单的关键词匹配评分
            text_lower = doc_dict["text"].lower()
            score = 0
            for word in query_lower.split():
                if word in text_lower:
                    score += text_lower.count(word)

            if score > 0:
                vector_doc = VectorDocument(
                    id=doc_dict["id"],
                    text=doc_dict["text"],
                    metadata=doc_dict.get("metadata", {}),
                    vector=doc_dict.get("vector")
                )
                results.append((score, vector_doc))

        # 按分数排序并返回前k个
        results.sort(key=lambda x: x[0], reverse=True)
        return [doc for _, doc in results[:k]]

    async def delete_documents(self, ids: List[str]) -> bool:
        """删除文档"""
        try:
            documents = self._load_documents()
            filtered_docs = [doc for doc in documents if doc["id"] not in ids]
            self._save_documents(filtered_docs)
            return True
        except Exception as e:
            print(f"Error deleting documents: {e}")
            return False

    async def update_document(self, doc_id: str, document: VectorDocument) -> bool:
        """更新文档"""
        try:
            documents = self._load_documents()
            for i, doc in enumerate(documents):
                if doc["id"] == doc_id:
                    documents[i] = {
                        "id": document.id,
                        "text": document.text,
                        "metadata": document.metadata,
                        "vector": document.vector
                    }
                    break
            else:
                # 如果没找到，添加新文档
                documents.append({
                    "id": document.id,
                    "text": document.text,
                    "metadata": document.metadata,
                    "vector": document.vector
                })

            self._save_documents(documents)
            return True
        except Exception as e:
            print(f"Error updating document: {e}")
            return False


class VectorStoreFactory:
    """向量数据库工厂类"""

    @staticmethod
    def create_store(store_type: str = "simple_file", **kwargs) -> VectorStoreInterface:
        """
        创建向量数据库实例
        
        Args:
            store_type: 数据库类型 ("simple_file", "chroma", "faiss" 等)
            **kwargs: 创建参数
            
        Returns:
            向量数据库实例
        """
        if store_type == "simple_file":
            return SimpleFileVectorStore(kwargs.get("store_file", "knowledge_base.json"))
        # 后续可扩展其他向量数据库
        # elif store_type == "chroma":
        #     return ChromaVectorStore(**kwargs)  
        # elif store_type == "faiss":
        #     return FaissVectorStore(**kwargs)
        else:
            raise ValueError(f"Unsupported vector store type: {store_type}")
