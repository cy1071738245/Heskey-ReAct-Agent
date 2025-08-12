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

## 后端技术
- **语言**: 
- **框架**: 
- **数据库**: 
- **部署**: 

## 前端技术
- **框架**: 
- **UI组件**: 
- **构建工具**: 

## 开发环境
- **开发工具**: 
- **包管理**: 
- **测试工具**: 

## 选择理由
<!-- 为什么选择这些技术 -->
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
├── backend/           # 后端应用目录
│   ├── main.py       # FastAPI应用入口
│   ├── routers/      # API路由模块
│   ├── models/       # 数据模型
│   ├── schemas/      # Pydantic验证模型
│   ├── core/         # 核心配置和工具
│   ├── services/     # 业务逻辑服务
│   └── requirements.txt
├── frontend/          # 前端应用目录
│   ├── src/          # 源代码
│   │   ├── components/ # React组件
│   │   ├── pages/     # 页面组件
│   │   ├── hooks/     # 自定义Hook
│   │   ├── services/  # API服务
│   │   └── utils/     # 工具函数
│   ├── public/       # 静态资源
│   ├── package.json  # 依赖管理
│   └── vite.config.ts # 构建配置
└── docs/             # 项目文档
```

**重要提醒：**
- 前端项目应直接在`frontend/`目录中初始化，使用：`cd frontend && npm create vite@latest . -- --template react-ts`
- 避免创建嵌套的项目名称目录
- 后端应用直接在`backend/`目录中开发

## 整体架构
<!-- 系统整体设计思路和架构模式 -->

## 核心模块
### 后端模块
- **API层**: FastAPI路由和中间件
- **业务层**: 服务逻辑和数据处理  
- **数据层**: 数据库模型和操作

### 前端模块  
- **组件层**: UI组件和页面
- **状态层**: 应用状态管理
- **服务层**: API调用和数据处理

## 数据流设计
<!-- 前后端数据交互和内部数据流转 -->

## API设计
<!-- RESTful接口设计规范和文档 -->

### CORS跨域配置 (重要)
前后端分离项目必须正确配置CORS中间件：
- **开发环境**: 允许Vite开发服务器端口（5173）访问
- **生产环境**: 明确指定允许的前端域名
- **配置位置**: 在`backend/main.py`中添加CORSMiddleware
- **关键参数**: allow_origins, allow_methods, allow_headers

### API端点规范
- 使用RESTful设计原则
- 统一的URL路径格式（/api/资源名复数）
- 正确的HTTP方法映射
- 标准的状态码返回

## 关键决策
<!-- 重要的架构决策及理由 -->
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
