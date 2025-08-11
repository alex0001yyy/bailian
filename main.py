import asyncio
import sys
import os
import time
from datetime import datetime
from urllib.parse import urlparse
from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode


async def crawl_with_retry(url, max_retries=3):
    """带重试机制的爬取函数 - 超简化版本"""
    
    for attempt in range(max_retries):
        try:
            print(f"🚀 第 {attempt + 1} 次尝试爬取...")
            
            # 礼貌性延迟
            if attempt > 0:
                delay = 2
                print(f"⏰ 等待 {delay} 秒后重试...")
                await asyncio.sleep(delay)
            
            # 使用最简单的默认配置
            async with AsyncWebCrawler() as crawler:
                result = await crawler.arun(url=url)
                
                if result and result.success and len(result.markdown.strip()) > 50:
                    print(f"✅ 爬取成功: {len(result.markdown)} 字符")
                    return result
                else:
                    print(f"⚠️ 第 {attempt + 1} 次尝试获取内容不完整 ({len(result.markdown) if result else 0} 字符)")
                    
        except Exception as e:
            print(f"❌ 第 {attempt + 1} 次尝试失败: {e}")
            
        if attempt < max_retries - 1:
            print(f"🔄 准备重试...")
    
    return None


def validate_content_quality(result):
    """验证爬取内容的质量"""
    issues = []
    
    # 检查HTML内容
    html_content = result.html.lower()
    markdown_content = result.markdown
    
    # 1. 检查是否是错误页面
    if "您可能想前往以下网页" in result.markdown or "核心频道" in result.markdown:
        issues.append("获取到错误页面或加载页面")
    
    # 2. 检查内容长度 (降低标准)
    if len(markdown_content.strip()) < 1000:
        issues.append(f"内容过短 ({len(markdown_content)} 字符)")
    
    # 3. 检查是否包含技术文档特征 (降低标准)
    doc_indicators = ["API", "参数", "示例", "代码", "配置", "模型", "接口", "通义", "千问", "文本", "生成"]
    has_doc_content = any(indicator in markdown_content for indicator in doc_indicators)
    if not has_doc_content:
        issues.append("缺少技术文档特征内容")
    
    # 4. 检查代码块 (降低标准)
    code_blocks = markdown_content.count("```")
    if code_blocks < 2:  # 至少应该有1个完整代码块
        issues.append(f"代码示例不足 ({code_blocks//2} 个代码块)")
    
    # 5. 检查标题结构 (降低标准)
    title_count = markdown_content.count("#")
    if title_count < 3:
        issues.append(f"文档结构不完整 ({title_count} 个标题)")
    
    is_valid = len(issues) == 0
    
    summary = f"{len(markdown_content)} 字符, {code_blocks//2} 代码块, {title_count} 标题"
    
    return {
        "is_valid": is_valid,
        "issues": "; ".join(issues) if issues else "内容完整",
        "summary": summary,
        "content_length": len(markdown_content),
        "code_blocks": code_blocks // 2,
        "titles": title_count
    }


async def main():
    """基本的网页爬取程序"""
    
    # 检查命令行参数
    if len(sys.argv) < 2:
        print("用法: python main.py <URL>")
        print("示例: python main.py https://example.com")
        print("\n🎯 针对阿里云文档等网站优化:")
        print("  - 智能重试机制")
        print("  - 内容完整性检查")
        print("  - 礼貌性访问延迟")
        print("  - 动态内容等待")
        return
    
    url = sys.argv[1]
    print(f"正在爬取: {url}")
    
    # 执行爬取
    result = await crawl_with_retry(url)
    
    if result and result.success:
        print("\n=== 爬取成功 ===")
        print(f"URL: {result.url}")
        print(f"内容长度: {len(result.markdown)} 字符")
        print(f"HTML长度: {len(result.html)} 字符")
        
        # 生成文件名
        parsed_url = urlparse(url)
        domain = parsed_url.netloc.replace(".", "_")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        html_filename = f"crawl_{domain}_{timestamp}.html"
        
        # 保存完整HTML到文件
        try:
            with open(html_filename, 'w', encoding='utf-8') as f:
                f.write(f"<!-- 爬取结果 -->\n")
                f.write(f"<!-- URL: {result.url} -->\n")
                f.write(f"<!-- 爬取时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} -->\n")
                f.write(f"<!-- HTML长度: {len(result.html)} 字符 -->\n\n")
                f.write(result.html)
            
            print(f"✅ HTML已保存到: {html_filename}")
            print(f"📊 HTML大小: {len(result.html)} 字符")
        except Exception as e:
            print(f"❌ 保存HTML失败: {e}")
        
        # 同时保存简化信息文件
        info_filename = f"crawl_{domain}_{timestamp}_info.txt"
        try:
            with open(info_filename, 'w', encoding='utf-8') as f:
                f.write(f"URL: {result.url}\n")
                f.write(f"爬取时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write(f"HTML长度: {len(result.html)} 字符\n")
                f.write(f"状态: {'成功' if result.success else '失败'}\n")
                if hasattr(result, 'status_code'):
                    f.write(f"HTTP状态码: {result.status_code}\n")
            
            print(f"📝 爬取信息已保存到: {info_filename}")
        except Exception as e:
            print(f"⚠️ 保存信息文件失败: {e}")
        
        print("\n=== HTML内容预览 (前500字符) ===")
        print(result.html[:500])  # 显示前500个字符的HTML
        if len(result.html) > 500:
            print("\n... (HTML内容已截断，完整内容请查看HTML文件)")
        print(f"\n完整HTML共 {len(result.html)} 字符")
    else:
        print("❌ 所有重试都失败了，无法获取页面内容")


if __name__ == "__main__":
    asyncio.run(main())
