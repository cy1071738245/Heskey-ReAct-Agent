"""
ContextFileManager - 文件系统上下文管理器

采用文件系统作为外部上下文存储，支持：
- 多种类型的上下文文件管理
- 文件模板和自动创建
- 简单的CRUD操作
- 人机协作友好的文件结构
"""

from pathlib import Path
from typing import Optional


class ContextFileManager:
    """
    文件系统上下文管理器
    
    管理项目的各种上下文文件，每种文件有明确的用途：
    - plan.md: 执行计划
    - requirements.md: 需求分析和整理  
    - tech_stack.md: 技术栈选择和配置
    - architecture.md: 系统架构设计
    - progress.md: 开发进度记录
    - issues.md: 问题和bug记录
    - decisions.md: 重要决策记录
    - notes.md: 临时笔记和想法
    """

    # 支持的文件类型和默认模板
    FILE_TYPES = {
        "plan": {
            "filename": "plan.md",
            "title": "项目执行计划",
            "description": "详细的任务分解和执行步骤",
            "template": """# 项目执行计划

## 项目概述
<!-- 项目的基本信息和目标 -->

## 任务分解
<!-- 详细的任务步骤 -->

## 当前状态
<!-- 执行进度和当前状态 -->

## 备注
<!-- 其他重要信息 -->
"""
        },
        "requirements": {
            "filename": "requirements.md",
            "title": "需求文档",
            "description": "需求分析、整理和澄清",
            "template": """# 需求文档

## 功能需求
<!-- 系统需要实现的功能 -->

## 非功能需求
<!-- 性能、安全性、可用性等要求 -->

## 约束条件
<!-- 技术约束、时间约束等 -->

## 用户故事
<!-- 从用户角度描述需求 -->

## 验收标准
<!-- 需求完成的判断标准 -->
"""
        },
        "tech_stack": {
            "filename": "tech_stack.md",
            "title": "技术栈文档",
            "description": "技术选择、配置和说明",
            "template": """# 技术栈文档

## 后端技术
- **语言**: 
- **框架**: 
- **数据库**: 
- **其他工具**: 

## 前端技术
- **框架**: 
- **UI库**: 
- **构建工具**: 
- **其他工具**: 

## 开发工具
- **IDE**: 
- **版本控制**: 
- **部署**: 
- **测试**: 

## 技术决策理由
<!-- 为什么选择这些技术 -->
"""
        },
        "architecture": {
            "filename": "architecture.md",
            "title": "系统架构文档",
            "description": "系统设计和架构说明",
            "template": """# 系统架构文档

## 整体架构
<!-- 系统的整体架构图和说明 -->

## 模块设计
<!-- 各个模块的职责和接口 -->

## 数据流
<!-- 数据在系统中的流转 -->

## API设计
<!-- 接口设计和规范 -->

## 数据库设计
<!-- 数据模型和表结构 -->
"""
        },
        "progress": {
            "filename": "progress.md",
            "title": "开发进度",
            "description": "开发进度记录和里程碑",
            "template": """# 开发进度

## 里程碑
- [ ] 需求分析完成
- [ ] 架构设计完成  
- [ ] 核心功能开发
- [ ] 测试完成
- [ ] 部署上线

## 进度记录
<!-- 按日期记录开发进度 -->

### YYYY-MM-DD
- 完成的工作
- 遇到的问题
- 下一步计划
"""
        },
        "issues": {
            "filename": "issues.md",
            "title": "问题记录",
            "description": "bug记录和问题追踪",
            "template": """# 问题记录

## 待解决问题
<!-- 当前需要解决的问题 -->

## 已解决问题
<!-- 已经解决的问题及解决方案 -->

## 问题模板
### 问题标题
- **发现时间**: YYYY-MM-DD
- **问题描述**: 
- **重现步骤**: 
- **期望结果**: 
- **实际结果**: 
- **解决方案**: 
- **状态**: 待解决/已解决
"""
        },
        "decisions": {
            "filename": "decisions.md",
            "title": "决策记录",
            "description": "重要技术和业务决策记录",
            "template": """# 决策记录

## 决策模板
### ADR-001: 决策标题
- **日期**: YYYY-MM-DD
- **状态**: 提议/已接受/已拒绝/已替代
- **决策者**: 
- **背景**: 需要做决策的背景和问题
- **选项**: 考虑过的选项
- **决策**: 最终选择及理由
- **后果**: 决策的影响和后果
"""
        },
        "notes": {
            "filename": "notes.md",
            "title": "临时笔记",
            "description": "临时想法、笔记和待办事项",
            "template": """# 临时笔记

## 待办事项
- [ ] 待办事项1
- [ ] 待办事项2

## 想法记录
<!-- 随时记录的想法和灵感 -->

## 学习笔记
<!-- 开发过程中的学习记录 -->

## 其他
<!-- 其他临时信息 -->
"""
        }
    }

    def __init__(self, work_dir: str = "workspace"):
        """
        初始化上下文文件管理器
        
        Args:
            work_dir: 上下文文件存储目录
        """
        self.context_dir = Path(work_dir)
        self._ensure_context_dir()

    def _ensure_context_dir(self):
        """确保上下文目录存在"""
        self.context_dir.mkdir(parents=True, exist_ok=True)

    def create_file(self, file_type: str, content: str = None) -> str:
        """
        创建上下文文件
        
        Args:
            file_type: 文件类型 (plan, requirements, tech_stack, etc.)
            content: 文件内容，如果为None则使用默认模板
            
        Returns:
            操作结果信息
        """
        if file_type not in self.FILE_TYPES:
            return f"错误：不支持的文件类型 '{file_type}'. 支持的类型: {list(self.FILE_TYPES.keys())}"

        file_info = self.FILE_TYPES[file_type]
        file_path = self.context_dir / file_info["filename"]

        if file_path.exists():
            return f"文件已存在: {file_path}"

        # 使用提供的内容或默认模板
        file_content = content if content is not None else file_info["template"]

        try:
            file_path.write_text(file_content, encoding='utf-8')
            return f"已创建 {file_info['title']}: {file_path}"
        except Exception as e:
            return f"创建文件失败: {e}"

    def read_file(self, file_type: str) -> str:
        """
        读取上下文文件
        
        Args:
            file_type: 文件类型
            
        Returns:
            文件内容或错误信息
        """
        if file_type not in self.FILE_TYPES:
            return f"错误：不支持的文件类型 '{file_type}'"

        file_info = self.FILE_TYPES[file_type]
        file_path = self.context_dir / file_info["filename"]

        if not file_path.exists():
            return f"文件不存在: {file_path}. 使用 create_file 命令创建。"

        try:
            return file_path.read_text(encoding='utf-8')
        except Exception as e:
            return f"读取文件失败: {e}"

    def update_file(self, file_type: str, content: str, append: bool = False) -> str:
        """
        更新上下文文件
        
        Args:
            file_type: 文件类型
            content: 新内容
            append: 是否追加模式
            
        Returns:
            操作结果信息
        """
        if file_type not in self.FILE_TYPES:
            return f"错误：不支持的文件类型 '{file_type}'"

        file_info = self.FILE_TYPES[file_type]
        file_path = self.context_dir / file_info["filename"]

        try:
            if append and file_path.exists():
                existing_content = file_path.read_text(encoding='utf-8')
                full_content = existing_content + "\n\n" + content
            else:
                full_content = content

            file_path.write_text(full_content, encoding='utf-8')
            action = "已追加到" if append else "已更新"
            return f"{action} {file_info['title']}: {file_path}"
        except Exception as e:
            return f"更新文件失败: {e}"

    def list_files(self) -> str:
        """
        列出所有上下文文件的状态
        
        Returns:
            文件状态信息
        """
        result = "上下文文件状态:\n\n"

        for file_type, file_info in self.FILE_TYPES.items():
            file_path = self.context_dir / file_info["filename"]
            status = "✅ 存在" if file_path.exists() else "❌ 不存在"
            result += f"📁 {file_info['title']} ({file_info['filename']}) - {status}\n"
            result += f"   {file_info['description']}\n\n"

        return result

    def delete_file(self, file_type: str) -> str:
        """
        删除上下文文件
        
        Args:
            file_type: 文件类型
            
        Returns:
            操作结果信息
        """
        if file_type not in self.FILE_TYPES:
            return f"错误：不支持的文件类型 '{file_type}'"

        file_info = self.FILE_TYPES[file_type]
        file_path = self.context_dir / file_info["filename"]

        if not file_path.exists():
            return f"文件不存在: {file_path}"

        try:
            file_path.unlink()
            return f"已删除 {file_info['title']}: {file_path}"
        except Exception as e:
            return f"删除文件失败: {e}"

    def get_file_path(self, file_type: str) -> Optional[str]:
        """
        获取文件的完整路径
        
        Args:
            file_type: 文件类型
            
        Returns:
            文件路径或None
        """
        if file_type not in self.FILE_TYPES:
            return None

        file_info = self.FILE_TYPES[file_type]
        file_path = self.context_dir / file_info["filename"]
        return str(file_path)
