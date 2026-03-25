# 反腐倡廉智能信息管理系统

> 基于 Django + AI 的违纪违法案例自动抓取与智能分析平台

---

## 📋 项目概述

本项目是一个面向纪检监察机关的**违纪违法案例管理与智能分析系统**，通过自动化技术实现从政府曝光台抓取案例、AI智能分析分类、结构化存储到可视化统计的全流程管理。

### 核心能力

- 🤖 **AI智能解析**：自动提取案情关键信息并智能分类
- 📊 **数据统计分析**：多维度统计与可视化展示
- 🌲 **树形组织架构**：支持层级化的组织分类体系
- 🔌 **RESTful API**：标准化的数据接口服务

---

## 🏗️ 系统架构

```
┌─────────────────────────────────────────────────────────────┐
│                        前端展示层                            │
└───────────────────────┬─────────────────────────────────────┘
                        │
┌───────────────────────▼─────────────────────────────────────┐
│                      API 接口层                              │
│  ┌─────────────┐ ┌─────────────┐ ┌───────────────────────┐  │
│  │  /org/      │ │/information/│ │ /api/exposure/process/│  │
│  │  组织管理    │ │  案例管理    │ │   批量处理接口         │  │
│  └─────────────┘ └─────────────┘ └───────────────────────┘  │
│  ┌─────────────┐ ┌─────────────┐                           │
│  │ /month_pie/ │ │/classification/│                        │
│  │ 月度统计    │ │  分类统计      │                         │
│  └─────────────┘ └─────────────┘                           │
└───────────────────────┬─────────────────────────────────────┘
                        │
┌───────────────────────▼─────────────────────────────────────┐
│                      业务逻辑层                              │
│  ┌─────────────┐ ┌─────────────┐ ┌───────────────────────┐  │
│  │ OrgViewSet  │ │Information  │ │ExposurePlatform       │  │
│  │ 组织CRUD    │ │  ViewSet     │ │  Processor API        │  │
│  └─────────────┘ └─────────────┘ └───────────────────────┘  │
│  ┌─────────────┐ ┌─────────────┐ ┌───────────────────────┐  │
│  │OneChatDsR1  │ │ OneChatFast  │ │  Chart Views          │  │
│  │ AI分析引擎  │ │ 快速问答     │ │  统计视图             │  │
│  └─────────────┘ └─────────────┘ └───────────────────────┘  │
└───────────────────────┬─────────────────────────────────────┘
                        │
┌───────────────────────▼─────────────────────────────────────┐
│                       数据模型层                             │
│  ┌─────────────────┐    ┌─────────────────────────────┐    │
│  │      Org        │◄───│        Information          │    │
│  │    (组织)        │    │        (案例信息)            │    │
│  │  ├─ 组织         │    │  ├─ 涉案人员姓名             │    │
│  │  ├─ 子组织       │    │  ├─ 违纪时间                 │    │
│  │  └─ 细则         │    │  ├─ 案情描述                 │    │
│  │  自关联树形结构   │    │  └─ 外键关联Org              │    │
│  └─────────────────┘    └─────────────────────────────┘    │
└───────────────────────┬─────────────────────────────────────┘
                        │
┌───────────────────────▼─────────────────────────────────────┐
│                       外部服务层                             │
│  ┌─────────────────┐    ┌─────────────────────────────────┐ │
│  │  政府曝光台网站  │    │      通义千问大模型 API          │ │
│  │ xian.qinfeng... │───►│  • qwen-max                     │ │
│  │   网页内容      │    │  • qwen3-next-80b-a3b-instruct  │ │
│  └─────────────────┘    └─────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────┘
```

---

## 📦 功能模块详解

### 一、组织架构管理（Org）

#### 1.1 数据模型
```python
Org
├── org_type: 组织类型枚举
│   ├── organization    → 组织
│   ├── sub_organization → 子组织  
│   └── regulation      → 细则
├── parent: 自关联外键（支持树形层级）
├── name: 组织名称
└── description: 组织描述
```

#### 1.2 核心方法
- `get_descendants()` - 递归获取所有后代节点
- `get_ancestors()` - 递归获取所有祖先节点

#### 1.3 API 接口
| 方法 | 路径 | 说明 |
|------|------|------|
| GET/POST | `/org/` | 列表/创建 |
| GET/PUT/DELETE | `/org/{id}/` | 详情/更新/删除 |

---

### 二、案例信息管理（Information）

#### 2.1 数据模型
```python
Information
├── name: 涉案人员姓名
├── time: 违纪时间（Date类型）
├── text: 案情详细描述（最大30000字符）
└── org_id: 外键关联Org（related_name="informations"）
```

#### 2.2 API 接口
| 方法 | 路径 | 说明 |
|------|------|------|
| GET/POST | `/information/` | 列表/创建 |
| GET/PUT/DELETE | `/information/{id}/` | 详情/更新/删除 |

#### 2.3 分页参数
```
GET /information/?p=1&size=20

参数说明：
- p: 页码（默认1）
- size: 每页数量（默认10，最大500）
```

---

### 三、智能数据抓取处理（核心功能）

#### 3.1 处理流程

```
┌─────────────┐    ┌─────────────┐    ┌─────────────┐    ┌─────────────┐
│  上传CSV    │───►│  正则提取   │───►│  网页抓取   │───►│  AI智能分析  │
│  文件       │    │  URL链接    │    │  正文内容   │    │  LLM提取     │
└─────────────┘    └─────────────┘    └─────────────┘    └──────┬──────┘
                                                                  │
┌─────────────┐    ┌─────────────┐    ┌─────────────┐            │
│  返回处理   │◄───│  批量入库   │◄───│  JSON解析   │◄───────────┘
│  统计结果   │    │  Django ORM │    │  结构化数据  │
└─────────────┘    └─────────────┘    └─────────────┘
```

#### 3.2 API 端点
```http
POST /api/exposure/process/
Content-Type: multipart/form-data

参数：
- csv_file: CSV文件（包含曝光台链接）
```

#### 3.3 响应示例
```json
{
  "total": 50,
  "success": 48,
  "fail": 2
}
```

#### 3.4 AI 提示词工程（Prompt）

系统使用精心设计的Prompt指导LLM进行信息提取：

```
### 角色设定
资深法律法规专家，精通中国法律法规政策

### 提取字段
1. name: 涉案人员姓名
2. time: 时间（标准化为 YYYY-MM 或 YYYY-MM-DD）
3. text: 案情详细描述（原文提取，不增删改）
4. org_name: 智能分类标签

### 分类体系
一级分类：
├── 反贪
├── 违纪  
└── 中央八大项
    ├── 改进调查研究
    ├── 精简会议活动
    ├── 精简文件简报
    ├── 规范出访活动
    ├── 改进警卫工作
    ├── 改进新闻报道
    ├── 严格文稿发表
    └── 厉行勤俭节约

### 技术要求
- 返回纯JSON格式
- 不含Markdown代码块标记
- 无多余空格或转义错误
```

---

### 四、数据统计分析

#### 4.1 月度趋势统计

```http
GET /month_pie/
```

**响应示例：**
```json
[
  {"label": "2024-01", "value": 12},
  {"label": "2024-02", "value": 8},
  {"label": "2024-03", "value": 15}
]
```

**SQL逻辑：**
```sql
SELECT 
  DATE_FORMAT(time, '%Y-%m') as month,
  COUNT(*) as value
FROM information
WHERE time IS NOT NULL
GROUP BY month
ORDER BY month
```

#### 4.2 分类占比统计

```http
GET /classification/
```

**响应示例：**
```json
[
  {"label": "反贪", "value": 45},
  {"label": "违纪", "value": 32},
  {"label": "中央八大项", "value": 23}
]
```

**SQL逻辑：**
```sql
SELECT 
  org.name as label,
  COUNT(info.id) as value
FROM information info
JOIN org ON info.org_id = org.id
WHERE org_id IS NOT NULL
GROUP BY org.name
ORDER BY org.name
```

---

## 🔧 技术栈

### 后端框架
| 组件 | 版本 | 用途 |
|------|------|------|
| Django | 6.0.3 | Web框架 |
| Django REST Framework | 3.16.1 | API开发 |
| django-organizations | 2.5.0 | 组织管理 |
| django-filter | 25.2 | 数据过滤 |

### AI 服务
| 服务 | 模型 | 用途 |
|------|------|------|
| 通义千问 | qwen-max | 标准分析 |
| 通义千问 | qwen3-next-80b | 深度推理 |

### 数据存储
| 组件 | 用途 |
|------|------|
| MySQL | 主数据库 |
| Redis | 缓存/消息队列 |
| Celery | 异步任务处理 |

### 辅助工具
| 库 | 用途 |
|----|------|
| readability-lxml | 网页正文提取 |
| requests | HTTP请求 |
| PyYAML | 配置文件解析 |

---

## 📁 目录结构

```
school_jjjc/
├── Data/                          # 原始数据目录
│   ├── page_0.csv                 # 曝光台链接数据（共22个分页）
│   ├── page_1.csv
│   └── ...
├── org_jjjc/                      # Django应用主目录
│   ├── migrations/                # 数据库迁移文件
│   ├── models.py                  # 数据模型定义
│   ├── views.py                   # 业务逻辑视图
│   ├── urls.py                    # URL路由配置
│   ├── serializers.py             # 数据序列化器
│   ├── admin.py                   # 后台管理配置
│   └── tests.py                   # 单元测试
├── simpleserver/                  # Django项目配置
│   ├── settings.py                # 全局配置
│   ├── urls.py                    # 根路由配置
│   ├── config.yml                 # 外部服务配置
│   └── wsgi.py / asgi.py          # 服务器入口
├── manage.py                      # Django管理脚本
├── requirements.txt               # Python依赖列表
├── test.py                        # 测试脚本
└── venv/                          # Python虚拟环境
```

---

## ⚙️ 配置文件

### config.yml

```yaml
# 数据库配置
DB_NAME: school_jjjc
DB_HOST: localhost
DB_PORT: 3306
DB_USER: root
DB_PASSWORD: ********

# AI服务配置
REQUESTS_URL: https://api.example.com/v1/chat/completions
CHAT_TOKEN: Bearer ********
FSAT_TEST_PAPER_URL: https://api.example.com/exam
FSAT_TEST_PAPER_TOKEN: ********
```

---

## 🚀 部署运行

### 1. 环境准备
```bash
# 创建虚拟环境
python -m venv venv
source venv/bin/activate

# 安装依赖
pip install -r requirements.txt
```

### 2. 数据库迁移
```bash
python manage.py migrate
```

### 3. 启动服务
```bash
python manage.py runserver 0.0.0.0:8000
```

### 4. 启动Celery（可选）
```bash
celery -A simpleserver worker -l info
celery -A simpleserver beat -l info
```

---

## 📊 应用场景

### 典型工作流程

1. **数据采集**
   - 从政府曝光台网站导出链接列表
   - 保存为CSV格式文件

2. **批量处理**
   ```bash
   curl -X POST \
     -F "csv_file=@page_1.csv" \
     http://localhost:8000/api/exposure/process/
   ```

3. **数据查看**
   ```bash
   # 查看案例列表
   curl http://localhost:8000/information/
   
   # 查看组织架构
   curl http://localhost:8000/org/
   ```

4. **统计分析**
   ```bash
   # 月度趋势
   curl http://localhost:8000/month_pie/
   
   # 分类占比
   curl http://localhost:8000/classification/
   ```

---

## 🔒 安全说明

当前配置为开发环境，生产环境建议：

- [ ] 启用 JWT 认证（`authentication_classes`）
- [ ] 配置 `ALLOWED_HOSTS`
- [ ] 关闭 `DEBUG` 模式
- [ ] 使用 HTTPS
- [ ] 配置 CORS 白名单
- [ ] 数据库密码加密存储

---

## 📝 开发计划

- [ ] 前端可视化界面
- [ ] 案例检索功能（全文搜索）
- [ ] 定时自动抓取任务
- [ ] 数据导出功能（Excel/PDF）
- [ ] 多数据源支持

---

**系统版本**: v1.0  
**最后更新**: 2025年3月  
**开发团队**: AI Engineering Team
