"""
ContextFilesTool - 上下文文件操作工具

提供Agent操作上下文文件的接口：
- 创建和管理各种类型的上下文文件
- 支持文件的读写和更新
- 为Agent提供结构化的外部记忆
"""

from pathlib import Path
from typing import Optional

from core.types import BaseTool


class ContextFilesTool(BaseTool):
    """
    上下文文件操作工具
    
    管理4种核心上下文文件：
    - requirements: 需求分析（对决策至关重要）
    - tech_stack: 技术栈选择（影响所有开发决策）  
    - architecture: 系统架构（指导实现方向）
    - issues: 问题记录（避免重复踩坑）
    """

    name = "context_files"
    description = "Manage project context files: requirements analysis, technology stack, system architecture, problem records"
    parameters: dict = {
        "type": "object",
        "properties": {
            "operation": {
                "type": "string",
                "description": "Operation type",
                "enum": ["create", "read", "update", "append", "list", "delete"]
            },
            "file_type": {
                "type": "string",
                "description": "File types: requirements(Requirements), tech_stack(Technology Stack), architecture(Architecture), issues(Problems)",
                "enum": ["requirements", "tech_stack", "architecture", "issues"]
            },
            "content": {
                "type": "string",
                "description": "File content (for create, update, and append operations)"
            }
        },
        "required": ["operation"]
    }

    def __init__(self, work_dir: str = "workspace"):
        """
        初始化上下文文件工具
        
        Args:
            work_dir: 上下文文件存储目录
        """
        self.file_manager = ContextFileManager(work_dir)

    async def run(self, operation: str, **kwargs) -> str:
        """
        执行上下文文件操作
        
        支持的操作：
        - create: 创建文件
        - read: 读取文件
        - update: 更新文件
        - append: 追加内容
        - list: 列出文件状态
        - delete: 删除文件
        
        Args:
            operation: 操作类型
            **kwargs: 操作参数
            
        Returns:
            操作结果
        """
        if operation == "create":
            return self._create_file(
                file_type=kwargs.get("file_type", ""),
                content=kwargs.get("content", None)
            )
        elif operation == "read":
            return self._read_file(
                file_type=kwargs.get("file_type", "")
            )
        elif operation == "update":
            return self._update_file(
                file_type=kwargs.get("file_type", ""),
                content=kwargs.get("content", "")
            )
        elif operation == "append":
            return self._append_file(
                file_type=kwargs.get("file_type", ""),
                content=kwargs.get("content", "")
            )
        elif operation == "list":
            return self._list_files()
        elif operation == "delete":
            return self._delete_file(
                file_type=kwargs.get("file_type", "")
            )
        else:
            return f"未知操作: {operation}. 支持的操作: create, read, update, append, list, delete"

    def _create_file(self, file_type: str, content: str = None) -> str:
        """创建上下文文件"""
        if not file_type:
            return "错误：file_type 不能为空"
        return self.file_manager.create_file(file_type, content)

    def _read_file(self, file_type: str) -> str:
        """读取上下文文件"""
        if not file_type:
            return "错误：file_type 不能为空"
        return self.file_manager.read_file(file_type)

    def _update_file(self, file_type: str, content: str) -> str:
        """更新上下文文件（覆盖模式）"""
        if not file_type:
            return "错误：file_type 不能为空"
        if not content:
            return "错误：content 不能为空"
        return self.file_manager.update_file(file_type, content, append=False)

    def _append_file(self, file_type: str, content: str) -> str:
        """追加内容到上下文文件"""
        if not file_type:
            return "错误：file_type 不能为空"
        if not content:
            return "错误：content 不能为空"
        return self.file_manager.update_file(file_type, content, append=True)

    def _list_files(self) -> str:
        """列出所有上下文文件状态"""
        return self.file_manager.list_files()

    def _delete_file(self, file_type: str) -> str:
        """删除上下文文件"""
        if not file_type:
            return "错误：file_type 不能为空"
        return self.file_manager.delete_file(file_type)


class ContextFileManager:
    """
    文件系统上下文管理器

    管理项目的各种上下文文件，每种文件有明确的用途：
    - plan.md: 执行计划
    - requirements.md: 需求分析和整理
    - tech_stack.md: 技术栈选择和配置
    - architecture.md: 系统架构设计
    - issues.md: 问题和bug记录
    """

    # 支持的文件类型和默认模板
    FILE_TYPES = {
        "requirements": {
            "filename": "requirements.md",
            "title": "需求文档",
            "description": "需求分析、整理和澄清 - 对决策至关重要",
            "template": """# 需求文档

## 核心功能需求
<!-- 系统必须实现的核心功能 -->

## 技术要求  
<!-- 技术栈、性能、兼容性要求 -->

## 约束条件
<!-- 时间、资源、技术约束 -->

## 验收标准
<!-- 功能完成的判断标准 -->

## 用户交互
<!-- 用户如何使用该功能 -->
"""
        },
        "tech_stack": {
            "filename": "tech_stack.md",
            "title": "技术栈文档",
            "description": "技术选择和配置 - 影响所有开发决策",
            "template": """# 技术栈文档

## 技术选择概述

### 编程语言选择
- **选择**: <!-- 如：Python/Java/JavaScript/C#/Go等 -->
- **版本**: <!-- 如：Python 3.11+ -->
- **选择理由**: <!-- 基于性能、生态、团队熟悉度、项目需求等因素 -->

### 开发框架选择

#### 服务端框架
- **选择**: <!-- 如：FastAPI/Django/Spring Boot/Express.js/ASP.NET等 -->
- **版本**: <!-- 具体版本要求 -->
- **选择理由**: <!-- 性能、功能完备性、社区支持等 -->

#### 客户端框架（如果适用）
- **选择**: <!-- 如：React/Vue/Angular/Svelte/原生HTML等 -->
- **版本**: <!-- 具体版本要求 -->
- **选择理由**: <!-- 生态系统、开发效率、性能考虑等 -->

### 数据存储选择
- **类型**: <!-- 关系型数据库/文档数据库/键值存储/文件存储等 -->
- **具体技术**: <!-- 如：PostgreSQL/MySQL/MongoDB/Redis/SQLite等 -->
- **版本**: <!-- 版本要求 -->
- **选择理由**: <!-- 数据特性、并发需求、一致性要求等 -->

### 构建和包管理工具
- **包管理**: <!-- 如：npm/pip/maven/nuget/go mod等 -->
- **构建工具**: <!-- 如：Vite/Webpack/Maven/MSBuild等 -->
- **选择理由**: <!-- 构建速度、功能完备性、社区支持等 -->

## 开发环境配置

### 运行时环境
- **服务端运行环境**: <!-- 如：Node.js/Python虚拟环境/JVM/Docker等 -->
- **客户端运行环境**: <!-- 如：现代浏览器/移动端/桌面应用等 -->

### 开发工具
- **代码编辑器/IDE**: <!-- 推荐的开发工具 -->
- **调试工具**: <!-- 调试和性能分析工具 -->
- **版本控制**: <!-- Git及相关工作流 -->

## 部署架构

### 部署方式
- **服务端部署**: <!-- 云服务/容器化/传统服务器等 -->
- **客户端部署**: <!-- CDN/静态托管/应用商店等 -->
- **数据库部署**: <!-- 云数据库/自建数据库/嵌入式数据库等 -->

### 环境划分
- **开发环境**: <!-- 本地开发配置 -->
- **测试环境**: <!-- 测试环境配置 -->
- **生产环境**: <!-- 生产环境配置 -->

## 关键依赖列表

### 核心依赖
<!-- 项目必需的核心库和框架，按重要性排序 -->

### 开发依赖
<!-- 开发过程中需要的工具和辅助库 -->

### 可选依赖
<!-- 增强功能的可选组件 -->

## 技术约束和限制

### 性能要求
<!-- 响应时间、并发量、资源使用等约束 -->

### 兼容性要求
<!-- 浏览器兼容性、操作系统支持、向后兼容等 -->

### 安全要求
<!-- 数据加密、身份验证、访问控制等安全考虑 -->

## 技术风险评估

### 已知风险
<!-- 选择的技术栈可能带来的风险和挑战 -->

### 风险缓解策略
<!-- 针对已知风险的应对措施 -->

### 替代方案
<!-- 如果主要技术选择遇到问题时的备选方案 -->

## 学习和支持资源

### 官方文档
<!-- 各技术的官方文档链接 -->

### 社区资源
<!-- 相关的社区、论坛、教程等 -->

### 专家支持
<!-- 团队内部专家或外部技术支持资源 -->
"""
        },
        "architecture": {
            "filename": "architecture.md",
            "title": "系统架构文档",
            "description": "系统设计和架构 - 指导实现方向",
            "template": """# 系统架构文档

## 项目目录结构
```
project-root/
├── requirements.md    # 需求分析文档
├── tech_stack.md     # 技术栈选择文档  
├── architecture.md   # 系统架构文档
├── issues.md         # 问题追踪文档
├── <server-side>/    # 服务端代码目录
├── <client-side>/    # 客户端代码目录（如果适用）
└── docs/             # 其他项目文档
```

## 系统架构设计

### 总体架构模式
<!-- 选择的架构模式：分层架构/客户端-服务端/单体应用/微服务等 -->

### 模块划分
<!-- 系统的主要功能模块和职责分工 -->

### 数据流设计
<!-- 数据在各模块间的流动路径和处理逻辑 -->

## 待创建文件清单

### 服务端文件
- [ ] <应用入口文件> - 应用程序启动和基础配置
- [ ] <配置管理文件> - 环境配置和参数管理
- [ ] <数据模型文件> - 业务实体和数据结构定义
- [ ] <业务逻辑文件> - 核心业务处理逻辑
- [ ] <数据访问文件> - 数据持久化和查询操作
- [ ] <API接口文件> - 外部接口定义和路由控制

### 客户端文件（如果适用）
- [ ] <客户端入口文件> - 应用程序主入口
- [ ] <主要界面组件> - 核心用户界面组件
- [ ] <状态管理文件> - 应用状态和数据管理
- [ ] <工具类文件> - 通用工具和辅助函数
- [ ] <样式配置文件> - 界面样式和主题配置

### 配置和部署文件
- [ ] <依赖管理文件> - 项目依赖声明和版本管理
- [ ] <构建配置文件> - 构建脚本和编译配置
- [ ] <部署配置文件> - 部署环境和运行时配置

## 技术实现规范
<!-- 基于tech_stack.md中选择的技术栈，在此处补充具体的实现规范 -->

### 代码组织规范
<!-- 代码文件组织、命名约定、目录结构等 -->

### 接口设计规范  
<!-- API设计原则、数据格式、错误处理等 -->

### 数据管理规范
<!-- 数据模型设计、存储策略、查询优化等 -->

## 关键决策
<!-- 重要的架构和技术决策记录，包括决策理由和权衡考虑 -->

## 依赖关系
<!-- 模块间的依赖关系图和接口说明 -->

## 部署架构
<!-- 生产环境的部署方式和运行架构 -->
"""
        },
        "issues": {
            "filename": "issues.md",
            "title": "问题记录",
            "description": "问题追踪和解决方案 - 避免重复踩坑",
            "template": """# 问题记录

## 当前问题
<!-- 正在处理的问题 -->

## 已解决问题
<!-- 历史问题及解决方案 -->

## 问题模板

### 问题描述
- **发现时间**: 
- **问题现象**: 
- **影响范围**: 
- **解决方案**: 
- **状态**: 待解决/已解决

## 经验总结
<!-- 从问题中学到的经验 -->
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
