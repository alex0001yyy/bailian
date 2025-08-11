#!/usr/bin/env python3
"""
基于SITEMAP的批量网页爬取脚本
使用与单页面爬取相同的策略，支持批量处理并自动转换为Markdown
"""

import asyncio
import argparse
import xml.etree.ElementTree as ET
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse, urljoin
from typing import List, Dict, Optional

from crawl4ai import AsyncWebCrawler
from crawl4ai.cache_context import CacheMode


class SitemapCrawler:
    """基于SITEMAP的批量爬虫"""
    
    def __init__(self, output_dir: str = "output"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.crawled_count = 0
        self.failed_count = 0
        self.results = []
        
    def parse_sitemap(self, sitemap_path: str) -> List[Dict[str, str]]:
        """解析SITEMAP文件，提取URL列表"""
        print(f"📖 正在解析SITEMAP: {sitemap_path}")
        
        urls = []
        try:
            tree = ET.parse(sitemap_path)
            root = tree.getroot()
            
            # 处理XML命名空间
            namespace = {}
            if root.tag.startswith('{'):
                # 提取命名空间
                ns_end = root.tag.find('}')
                namespace_uri = root.tag[1:ns_end]
                namespace = {'ns': namespace_uri}
            
            # 查找所有URL元素
            if namespace:
                url_elements = root.findall('.//ns:url', namespace)
            else:
                url_elements = root.findall('.//url')
            
            for url_elem in url_elements:
                if namespace:
                    loc_elem = url_elem.find('ns:loc', namespace)
                    lastmod_elem = url_elem.find('ns:lastmod', namespace)
                    priority_elem = url_elem.find('ns:priority', namespace)
                else:
                    loc_elem = url_elem.find('loc')
                    lastmod_elem = url_elem.find('lastmod')
                    priority_elem = url_elem.find('priority')
                
                if loc_elem is not None and loc_elem.text:
                    url_info = {
                        'url': loc_elem.text.strip(),
                        'lastmod': lastmod_elem.text.strip() if lastmod_elem is not None and lastmod_elem.text else '',
                        'priority': priority_elem.text.strip() if priority_elem is not None and priority_elem.text else '0.5'
                    }
                    urls.append(url_info)
            
            print(f"✅ 发现 {len(urls)} 个URL")
            return urls
            
        except ET.ParseError as e:
            print(f"❌ SITEMAP解析错误: {e}")
            return []
        except Exception as e:
            print(f"❌ 读取SITEMAP文件失败: {e}")
            return []
    
    def generate_filename(self, url: str) -> str:
        """根据URL生成文件名"""
        parsed = urlparse(url)
        
        # 清理路径，移除特殊字符
        path = parsed.path.strip('/')
        if not path:
            path = 'index'
        
        # 替换不适合文件名的字符
        filename = re.sub(r'[<>:"/\\|?*]', '_', path)
        filename = re.sub(r'[^\w\-_.]', '_', filename)
        
        # 添加域名前缀避免冲突
        domain = parsed.netloc.replace('.', '_')
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        return f"{domain}_{filename}_{timestamp}"
    
    async def crawl_single_page(self, url_info: Dict[str, str]) -> Optional[str]:
        """爬取单个页面，使用与main.py相同的策略"""
        url = url_info['url']
        
        try:
            print(f"🌐 正在爬取: {url}")
            
            async with AsyncWebCrawler(verbose=False) as crawler:
                # 使用与main.py相同的配置：简化的默认配置
                result = await crawler.arun(
                    url=url,
                    cache_mode=CacheMode.BYPASS  # 绕过缓存确保获取最新内容
                )
                
                if result.success and result.html:
                    # 验证内容质量
                    if self.validate_content_quality(result):
                        # 生成文件名并保存
                        filename = self.generate_filename(url)
                        html_file = self.output_dir / f"{filename}.html"
                        
                        # 保存HTML文件
                        with open(html_file, 'w', encoding='utf-8') as f:
                            f.write(result.html)
                        
                        self.crawled_count += 1
                        print(f"✅ 成功保存: {html_file.name} ({len(result.html)} 字符)")
                        
                        return str(html_file)
                    else:
                        print(f"⚠️ 内容质量不符合要求: {url}")
                        self.failed_count += 1
                        return None
                else:
                    print(f"❌ 爬取失败: {url} - {result.error_message if hasattr(result, 'error_message') else '未知错误'}")
                    self.failed_count += 1
                    return None
                    
        except Exception as e:
            print(f"❌ 爬取异常: {url} - {e}")
            self.failed_count += 1
            return None
    
    def validate_content_quality(self, result) -> bool:
        """验证爬取内容的质量"""
        try:
            # 基础验证：确保有HTML内容
            if not result.html or len(result.html.strip()) < 100:
                return False
            
            # 检查是否有有意义的文本内容
            if hasattr(result, 'markdown') and result.markdown:
                if len(result.markdown.strip()) < 50:
                    return False
            
            return True
            
        except Exception:
            return False
    
    async def batch_crawl(self, urls: List[Dict[str, str]], max_concurrent: int = 3) -> List[str]:
        """批量爬取URL列表"""
        print(f"🚀 开始批量爬取 {len(urls)} 个URL，并发数: {max_concurrent}")
        
        # 创建信号量限制并发数
        semaphore = asyncio.Semaphore(max_concurrent)
        
        async def crawl_with_semaphore(url_info):
            async with semaphore:
                return await self.crawl_single_page(url_info)
        
        # 执行批量爬取
        tasks = [crawl_with_semaphore(url_info) for url_info in urls]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # 过滤成功的结果
        html_files = []
        for result in results:
            if isinstance(result, str):  # 成功返回文件路径
                html_files.append(result)
            elif isinstance(result, Exception):
                print(f"⚠️ 任务异常: {result}")
        
        print(f"\n📊 爬取完成统计:")
        print(f"✅ 成功: {self.crawled_count}")
        print(f"❌ 失败: {self.failed_count}")
        print(f"📁 总计HTML文件: {len(html_files)}")
        
        return html_files
    
    def convert_html_to_markdown(self, html_files: List[str]) -> None:
        """调用html_to_md.py转换所有HTML文件为Markdown"""
        print(f"\n🔄 开始转换 {len(html_files)} 个HTML文件为Markdown...")
        
        success_count = 0
        failed_count = 0
        
        for html_file in html_files:
            try:
                print(f"🔧 转换: {Path(html_file).name}")
                
                # 调用html_to_md.py脚本
                result = subprocess.run([
                    sys.executable, 'html_to_md.py', 
                    html_file, 
                    '-o', str(self.output_dir)
                ], capture_output=True, text=True, encoding='utf-8')
                
                if result.returncode == 0:
                    success_count += 1
                    print(f"✅ 转换成功")
                else:
                    failed_count += 1
                    print(f"❌ 转换失败: {result.stderr}")
                    
            except Exception as e:
                failed_count += 1
                print(f"❌ 转换异常: {e}")
        
        print(f"\n📊 转换完成统计:")
        print(f"✅ 成功转换: {success_count}")
        print(f"❌ 转换失败: {failed_count}")


async def main():
    parser = argparse.ArgumentParser(description="基于SITEMAP的批量网页爬取工具")
    parser.add_argument("sitemap", help="SITEMAP文件路径")
    parser.add_argument("-o", "--output", default="output", help="输出目录（默认: output）")
    parser.add_argument("-c", "--concurrent", type=int, default=3, help="并发爬取数量（默认: 3）")
    parser.add_argument("--no-convert", action="store_true", help="只爬取HTML，不转换为Markdown")
    parser.add_argument("--filter", help="URL过滤正则表达式（只爬取匹配的URL）")
    
    args = parser.parse_args()
    
    # 检查SITEMAP文件是否存在
    if not os.path.exists(args.sitemap):
        print(f"❌ SITEMAP文件不存在: {args.sitemap}")
        return
    
    # 检查html_to_md.py是否存在
    if not args.no_convert and not os.path.exists('html_to_md.py'):
        print("❌ 未找到html_to_md.py文件，请确保它在同一目录下")
        return
    
    # 创建爬虫实例
    crawler = SitemapCrawler(args.output)
    
    # 解析SITEMAP
    urls = crawler.parse_sitemap(args.sitemap)
    if not urls:
        print("❌ SITEMAP中没有找到有效的URL")
        return
    
    # URL过滤
    if args.filter:
        try:
            filter_regex = re.compile(args.filter)
            original_count = len(urls)
            urls = [url_info for url_info in urls if filter_regex.search(url_info['url'])]
            print(f"🔍 URL过滤: {original_count} -> {len(urls)}")
        except re.error as e:
            print(f"❌ 正则表达式错误: {e}")
            return
    
    if not urls:
        print("❌ 过滤后没有URL需要爬取")
        return
    
    # 显示前几个URL作为预览
    print(f"\n📋 将要爬取的URL预览（前5个）:")
    for i, url_info in enumerate(urls[:5]):
        print(f"  {i+1}. {url_info['url']}")
    if len(urls) > 5:
        print(f"  ... 还有 {len(urls) - 5} 个URL")
    
    # 确认继续
    try:
        confirm = input(f"\n❓ 确定要爬取这 {len(urls)} 个URL吗？(y/N): ").strip().lower()
        if confirm not in ['y', 'yes']:
            print("🛑 用户取消操作")
            return
    except KeyboardInterrupt:
        print("\n🛑 用户中断操作")
        return
    
    # 执行批量爬取
    html_files = await crawler.batch_crawl(urls, args.concurrent)
    
    # 转换为Markdown
    if not args.no_convert and html_files:
        crawler.convert_html_to_markdown(html_files)
    
    print(f"\n🎉 批量爬取任务完成！")
    print(f"📁 输出目录: {args.output}")


if __name__ == "__main__":
    asyncio.run(main())