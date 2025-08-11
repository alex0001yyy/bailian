# 百炼网页爬取项目

基于Crawl4AI的智能网页爬取和Markdown转换工具。

## 功能特性

- **智能网页爬取**: 使用Crawl4AI进行动态内容爬取
- **批量处理**: 支持从sitemap批量爬取多个URL
- **智能解析**: 结合Trafilatura和html2text的优势，智能提取内容
- **Markdown转换**: 自动将HTML转换为高质量的Markdown格式
- **代码块识别**: 智能识别和命名代码示例（支持多语言）
- **表格处理**: 完整保留表格结构和内容
- **内容清理**: 去除导航噪声，保留核心文档内容

## 项目结构

```
bailian/
├── main.py              # 单页面爬取脚本
├── batch_crawler.py     # 批量爬取脚本
├── html_to_md.py        # HTML到Markdown转换工具
├── sitemap.xml          # 示例sitemap文件
├── pyproject.toml       # 项目配置
├── uv.lock              # 依赖锁定文件
└── .gitignore           # Git忽略文件
```

## 安装依赖

使用uv管理Python环境：

```bash
# 安装uv
curl -LsSf https://astral.sh/uv/install.sh | sh

# 创建虚拟环境并安装依赖
uv init --python 3.11
uv sync
```

## 使用方法

### 单页面爬取

```bash
python main.py <URL>
```

### 批量爬取

```bash
python batch_crawler.py sitemap.xml
```

### HTML转Markdown

```bash
python html_to_md.py <HTML文件>
```

## 主要特性

1. **智能内容提取**: 结合多种解析器的优势
2. **代码块处理**: 自动识别编程语言和代码结构
3. **表格保留**: 完整保留表格格式和内容
4. **内容清理**: 去除导航元素，保留核心信息
5. **批量处理**: 支持大规模URL处理
6. **重试机制**: 自动重试失败的转换

## 技术栈

- **Crawl4AI**: 网页爬取引擎
- **Trafilatura**: HTML内容提取
- **html2text**: HTML到Markdown转换
- **BeautifulSoup**: HTML解析
- **uv**: Python包管理

## 许可证

MIT License 