"""
可扩展上下文构建器接口
支持不同类型Agent的专用上下文构建策略
"""
from abc import ABC, abstractmethod
from typing import List, Dict, Any

from langchain_core.messages import BaseMessage

from graph.state import AgentState


class ContextBuilder(ABC):
    """
    上下文构建器抽象接口
    
    不同类型的Agent需要不同的上下文构建策略：
    - 编程Agent: 关注技术栈、代码规范、最佳实践
    - 数据分析Agent: 关注数据源、分析方法、可视化
    - 写作Agent: 关注写作风格、语法规范、参考资料
    - 客服Agent: 关注FAQ、产品信息、服务流程
    """

    @abstractmethod
    async def build_context(self, state: AgentState, system_prompt: str) -> List[BaseMessage]:
        """
        构建针对特定Agent类型的上下文
        
        Args:
            state: 当前Agent状态
            system_prompt: 基础系统提示词
            
        Returns:
            优化后的消息列表
        """
        pass

    @abstractmethod
    def get_builder_type(self) -> str:
        """
        获取构建器类型标识
        
        Returns:
            构建器类型字符串 (如: "programming", "data_analysis", "writing")
        """
        pass

    @abstractmethod
    async def _identify_current_focus(self) -> Dict[str, Any]:
        """
        识别当前任务焦点
        不同Agent类型会有不同的焦点识别逻辑
        
        Returns:
            包含焦点信息的字典
        """
        pass

    @abstractmethod
    async def _retrieve_relevant_context(
            self,
            focus_info: Dict[str, Any],
            state: AgentState
    ) -> Dict[str, Any]:
        """
        检索与当前焦点相关的上下文信息
        不同Agent类型需要不同的上下文信息
        
        Args:
            focus_info: 焦点信息
            state: Agent状态
            
        Returns:
            相关上下文信息
        """
        pass

    def _assemble_messages(
            self,
            original_messages: List[BaseMessage],
            system_prompt: str,
            focus_info: Dict[str, Any],
            relevant_context: Dict[str, Any]
    ) -> List[BaseMessage]:
        """
        组装最终的消息列表
        这是一个通用方法，子类可以重写以实现特定逻辑
        
        Args:
            original_messages: 原始消息列表
            system_prompt: 基础系统提示词
            focus_info: 焦点信息
            relevant_context: 相关上下文
            
        Returns:
            组装后的消息列表
        """
        from langchain_core.messages import SystemMessage

        # 默认实现：增强系统提示词 + 选择相关消息
        enhanced_system_prompt = self._create_enhanced_system_prompt(
            system_prompt, focus_info, relevant_context
        )

        # 构建消息列表
        focused_messages = [SystemMessage(content=enhanced_system_prompt)]

        # 选择相关的历史消息
        relevant_messages = self._select_relevant_messages(original_messages, focus_info)
        focused_messages.extend(relevant_messages)

        return focused_messages

    @abstractmethod
    def _create_enhanced_system_prompt(
            self,
            base_prompt: str,
            focus_info: Dict[str, Any],
            context: Dict[str, Any]
    ) -> str:
        """
        创建增强的系统提示词
        不同Agent类型需要不同的提示词增强策略
        
        Args:
            base_prompt: 基础提示词
            focus_info: 焦点信息
            context: 上下文信息
            
        Returns:
            增强后的系统提示词
        """
        pass

    def _select_relevant_messages(
            self,
            messages: List[BaseMessage],
            focus_info: Dict[str, Any]
    ) -> List[BaseMessage]:
        """
        选择与当前焦点最相关的消息
        默认实现，子类可以重写
        
        Args:
            messages: 原始消息列表
            focus_info: 焦点信息
            
        Returns:
            相关的消息列表
        """
        from langchain_core.messages import SystemMessage

        # 跳过SystemMessage，因为我们会创建新的
        non_system_messages = [msg for msg in messages if not isinstance(msg, SystemMessage)]

        # 保留最近的消息
        recent_count = min(4, len(non_system_messages))
        return non_system_messages[-recent_count:] if recent_count > 0 else []


class ContextBuilderFactory:
    """
    上下文构建器工厂
    根据Agent类型创建对应的上下文构建器
    """

    _builders = {}

    @classmethod
    def register(cls, builder_type: str, builder_class):
        """注册上下文构建器类型"""
        cls._builders[builder_type] = builder_class

    @classmethod
    def create(cls, builder_type: str, **kwargs) -> ContextBuilder:
        """
        创建指定类型的上下文构建器
        
        Args:
            builder_type: 构建器类型 ("programming", "data_analysis", "writing", etc.)
            **kwargs: 构建器初始化参数
            
        Returns:
            上下文构建器实例
            
        Raises:
            ValueError: 如果构建器类型未注册
        """
        if builder_type not in cls._builders:
            raise ValueError(f"Unknown context builder type: {builder_type}. "
                             f"Available types: {list(cls._builders.keys())}")

        builder_class = cls._builders[builder_type]
        return builder_class(**kwargs)

    @classmethod
    def get_available_types(cls) -> List[str]:
        """获取所有可用的构建器类型"""
        return list(cls._builders.keys())
