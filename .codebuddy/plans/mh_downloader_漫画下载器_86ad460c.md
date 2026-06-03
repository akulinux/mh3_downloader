---
name: mh_downloader_漫画下载器
overview: 创建一个Python漫画下载器，从 cn.dzmanga.com 下载漫画并合并为PDF。首先实现《一人之下》第800话的下载，后续可扩展更多功能。
todos:
  - id: init-project
    content: 创建项目目录结构和requirements.txt文件
    status: completed
  - id: create-config
    content: 创建config.py配置文件，定义请求头和配置参数
    status: completed
    dependencies:
      - init-project
  - id: implement-parser
    content: 实现src/parser.py页面解析器，提取图片URL
    status: completed
    dependencies:
      - create-config
  - id: implement-downloader
    content: 实现src/downloader.py图片下载器，支持重试和自动调试
    status: completed
    dependencies:
      - create-config
  - id: implement-pdf-generator
    content: 实现src/pdf_generator.py PDF生成器，合并图片为PDF
    status: completed
    dependencies:
      - init-project
  - id: implement-utils
    content: 实现src/utils.py工具函数，提供日志和辅助功能
    status: completed
    dependencies:
      - init-project
  - id: implement-main
    content: 实现main.py主程序，整合所有模块完成下载流程
    status: completed
    dependencies:
      - implement-parser
      - implement-downloader
      - implement-pdf-generator
  - id: test-and-debug
    content: 测试下载《一人之下》第800话，调试并修复问题
    status: completed
    dependencies:
      - implement-main
---

## 用户需求

创建一个Python漫画下载器项目，从 `https://cn.dzmanga.com` 下载漫画并输出为PDF格式。

## 产品概述

开发一个命令行工具，用户输入漫画章节URL后，程序自动解析页面、下载所有漫画图片，并合并为一个PDF文件。

## 核心功能

- 解析漫画章节页面，提取所有图片URL
- 下载所有漫画图片到临时目录
- 将下载的图片合并为单个PDF文件
- 自动处理反爬机制（设置正确的请求头）
- 自动调试：遇到下载失败时自动调整参数重试
- 每话单独输出一个PDF文件

## 技术选型

- **编程语言**: Python 3.11（稳定且兼容性好）
- **HTTP请求库**: requests（用于获取页面和下载图片）
- **HTML解析库**: BeautifulSoup4（用于解析页面提取图片URL）
- **PDF生成库**: img2pdf（优先，无损质量） + Pillow（备用方案）
- **User-Agent管理**: fake-useragent（生成真实的浏览器标识）
- **日志输出**: colorama（终端彩色输出）
- **浏览器自动化**: playwright（备用，处理复杂的懒加载场景）

## 实现方案

### 系统架构

采用模块化设计，便于后续功能扩展：

```
┌─────────────────────────────────────────────────────────┐
│                      main.py (主入口)                    │
└────────────┬────────────────────┬───────────────────────┘
             │                    │
             ▼                    ▼
    ┌────────────────┐    ┌────────────────┐
    │  parser.py     │    │  downloader.py │
    │  (页面解析器)   │    │  (图片下载器)   │
    └────────────────┘    └────────────────┘
             │                    │
             └────────┬───────────┘
                      │
                      ▼
             ┌────────────────┐
             │ pdf_generator  │
             │     .py        │
             │  (PDF生成器)   │
             └────────────────┘
```

### 核心流程

1. **接收输入**: 用户输入漫画章节URL
2. **页面解析**: 请求页面，解析出所有图片URL

- 方法1: 解析HTML中的img标签
- 方法2: 查找JavaScript变量中的图片列表
- 方法3: 根据URL规律构造图片地址

3. **图片下载**: 逐张下载图片到临时目录

- 设置正确的请求头（Referer、User-Agent、Cookie）
- 实现重试机制（最多3次，指数退避）
- 自动调试：如果下载失败，尝试调整请求头

4. **PDF生成**: 将下载的图片合并为一个PDF

- 优先使用img2pdf（保持原图质量）
- 如果失败，使用Pillow转换

5. **清理**: 删除临时图片，保留PDF

### 自动调试机制

- **403 Forbidden**: 更新Referer、尝试添加Cookie
- **404 Not Found**: 检查URL格式，尝试不同的图片路径
- **超时**: 增加超时时间，减少并发数
- **IP限制**: 添加随机延迟（1-3秒）
- **图片缺失**: 检测下载数量，与预期对比

### 关键技术点

1. **反爬处理**:

```python
headers = {
'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
'Referer': 'https://cn.dzmanga.com/',
'Accept': 'image/webp,image/apng,image/*,*/*;q=0.8',
}
```

2. **图片URL提取策略**:

- 优先从页面的JavaScript变量中提取（如 `var images = [...]`）
- 备选：解析HTML中的img标签
- 备选：根据已知URL规律构造

3. **PDF生成**:

```python
# 使用img2pdf（推荐）
with open(output_path, "wb") as f:
f.write(img2pdf.convert(image_paths))

# 备用方案：使用Pillow
images = [Image.open(img) for img in image_paths]
images[0].save(output_path, save_all=True, append_images=images[1:])
```

## 目录结构

```
d:/codex/mh_downloader/
├── main.py                    # [NEW] 主程序入口，命令行交互
├── config.py                  # [NEW] 配置文件（请求头、延迟时间等）
├── requirements.txt           # [NEW] Python依赖列表
├── README.md                  # [NEW] 项目说明文档
├── src/                       # [NEW] 源代码目录
│   ├── __init__.py           # [NEW] 包初始化文件
│   ├── parser.py             # [NEW] 页面解析器，提取图片URL
│   ├── downloader.py         # [NEW] 图片下载器，处理下载和重试
│   ├── pdf_generator.py      # [NEW] PDF生成器，合并图片为PDF
│   └── utils.py              # [NEW] 工具函数（日志、请求头等）
├── temp/                      # [NEW] 临时文件目录（下载的图片）
├── output/                    # [NEW] 输出目录（生成的PDF）
└── logs/                      # [NEW] 日志目录
```

### 文件功能说明

- **main.py**: 
- 目的: 程序入口点
- 功能: 解析命令行参数、调用各模块、协调下载流程
- 实现要求: 提供友好的命令行界面，显示下载进度

- **config.py**:
- 目的: 集中管理配置
- 功能: 定义请求头模板、延迟时间、重试次数、输出路径等
- 实现要求: 使用字典或类存储配置，便于修改

- **src/parser.py**:
- 目的: 解析漫画页面
- 功能: 请求页面、解析HTML/JavaScript、提取图片URL列表
- 实现要求: 实现多种解析策略，自动选择最有效的方式

- **src/downloader.py**:
- 目的: 下载图片
- 功能: 下载单张/批量图片、重试机制、进度显示
- 实现要求: 处理各种网络异常，实现自动调试逻辑

- **src/pdf_generator.py**:
- 目的: 生成PDF
- 功能: 将图片列表合并为PDF文件
- 实现要求: 保持图片顺序，处理不同尺寸的图片

- **src/utils.py**:
- 目的: 工具函数
- 功能: 日志输出、请求头生成、文件操作辅助
- 实现要求: 提供统一的日志记录接口

## 实施步骤

### 步骤1: 项目初始化

- 创建项目目录结构
- 创建 `requirements.txt` 并安装依赖
- 创建 `config.py` 配置文件
- 创建 `README.md` 说明文档

### 步骤2: 实现页面解析器

- 实现 `ComicParser` 类
- 方法: `parse_chapter_url(url)` - 解析章节页面，提取图片URL列表
- 处理懒加载: 分析页面JavaScript，提取图片URL规律
- 实现请求头自动生成（带Referer、User-Agent）

### 步骤3: 实现下载器

- 实现 `ImageDownloader` 类
- 方法: `download_images(image_urls, temp_dir)` - 下载所有图片到临时目录
- 实现重试机制（最多3次，指数退避）
- 实现自动调试: 如果下载失败，尝试不同的请求头配置

### 步骤4: 实现PDF生成器

- 实现 `PDFGenerator` 类
- 方法: `create_pdf(image_paths, output_path)` - 将图片合并为PDF
- 优先使用img2pdf，失败时使用Pillow

### 步骤5: 实现主程序

- 实现命令行参数解析
- 调用解析器、下载器、PDF生成器
- 实现完整的下载流程
- 添加日志记录和进度显示

### 步骤6: 测试与调试

- 测试下载《一人之下》第800话
- 根据测试结果调整请求头和下载策略
- 确保PDF输出正确
- 处理边缘情况（网络异常、图片损坏等）

## 后续扩展功能（暂不实现）

- 支持批量下载（整个漫画所有章节）
- 支持断点续传
- 支持其他漫画网站
- 添加GUI界面
- 支持其他输出格式（CBZ、ZIP等）
- 添加数据库记录下载历史
- 支持多线程/异步下载加速

## Agent Extensions

### Skill

- **playwright-cli**
- 用途: 处理复杂的懒加载场景，模拟浏览器行为获取动态加载的图片
- 预期结果: 当requests无法直接获取图片URL时，使用playwright模拟浏览器访问，获取完整的图片列表