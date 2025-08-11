#!/usr/bin/env python3
"""
HTML转Markdown工具（精简版）
- 仅保留 smart 智能混合：文本/代码优先 Trafilatura，表格由 html2text 补全
- 去掉图片链接、修复相对链接为绝对链接
- 保留文档头部关键信息
"""

import argparse
from pathlib import Path
from datetime import datetime

def extract_with_trafilatura(html_content, url=""):
    """使用 Trafilatura 提取主要内容"""
    try:
        import trafilatura
        
        # 配置提取选项
        config = trafilatura.settings.use_config()
        config.set("DEFAULT", "EXTRACTION_TIMEOUT", "30")
        config.set("DEFAULT", "MIN_EXTRACTED_SIZE", "200")
        config.set("DEFAULT", "MIN_OUTPUT_SIZE", "100")
        
        # 提取主要内容并转为Markdown
        result = trafilatura.extract(
            html_content,
            output_format='markdown',
            config=config,
            include_comments=False,
            include_tables=True,
            include_links=True,
            url=url,
            favor_recall=True,  # 倾向于提取更多内容
            include_formatting=True,
            # 减少过滤，保留重要的产品介绍内容
            prune_xpath=["//nav", "//footer", "//aside", "//script", "//style"]
        )
        
        return result
    except Exception as e:
        print(f"❌ Trafilatura 提取失败: {e}")
        return None

def extract_with_html2text(html_content):
    """使用 html2text 作为备选方案"""
    try:
        import html2text
        
        h = html2text.HTML2Text()
        # 配置选项 - 专门优化代码块
        h.ignore_links = False
        h.ignore_images = False
        h.ignore_emphasis = False
        h.body_width = 0  # 不限制行宽
        h.protect_links = True
        h.mark_code = True
        h.wrap_links = False
        h.unicode_snob = True
        h.escape_snob = True
        
        result = h.handle(html_content)
        return result
    except Exception as e:
        print(f"❌ html2text 提取失败: {e}")
        return None

def clean_markdown(md_content):
    """清理和优化Markdown内容"""
    if not md_content:
        return ""
    
    lines = md_content.split('\n')
    cleaned_lines = []
    
    for line in lines:
        # 移除过多的空行
        if line.strip() == "" and len(cleaned_lines) > 0 and cleaned_lines[-1].strip() == "":
            continue
        
        # 保留代码块格式
        if line.strip().startswith('```') or line.strip().startswith('    '):
            cleaned_lines.append(line)
        else:
            # 清理其他行
            cleaned_line = line.strip()
            if cleaned_line:
                cleaned_lines.append(cleaned_line)
            elif cleaned_lines and cleaned_lines[-1].strip():
                cleaned_lines.append("")
    
    return '\n'.join(cleaned_lines)

def convert_html_to_markdown(html_file_path, output_dir=None):
    """仅使用 smart 智能混合转换HTML为Markdown"""
    
    html_path = Path(html_file_path)
    if not html_path.exists():
        print(f"❌ HTML文件不存在: {html_file_path}")
        return False
    
    # 读取HTML内容
    try:
        with open(html_path, 'r', encoding='utf-8') as f:
            html_content = f.read()
    except Exception as e:
        print(f"❌ 读取HTML文件失败: {e}")
        return False
    
    print(f"📖 读取HTML文件: {html_path.name} ({len(html_content)} 字符)")
    
    # 确定输出目录
    if output_dir is None:
        output_dir = html_path.parent
    else:
        output_dir = Path(output_dir)
        output_dir.mkdir(exist_ok=True)
    
    # 生成输出文件名
    base_name = html_path.stem
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # smart 路径：并行提取两种内容，再混合
    print("🧠 使用智能混合模式...")
    print("🚀 Trafilatura 提取...")
    traf_content = extract_with_trafilatura(html_content)
    print("🔄 Html2text 提取...")
    h2t_content = extract_with_html2text(html_content)

    if not (traf_content and h2t_content):
        print("❌ 提取失败：需要同时获取 Trafilatura 与 html2text 内容")
        return False

    smart_content = create_smart_mixed_content(
        traf_content, h2t_content, html_content, str(html_path)
    )

    output_file = output_dir / f"{base_name}_smart.md"
    try:
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(smart_content)
        print(f"✅ 智能混合结果: {output_file.name} ({len(smart_content)} 字符)")
        return True
    except Exception as e:
        print(f"❌ 保存智能混合结果失败: {e}")
        return False

def detect_table_structure(html_content, md_content):
    """通用表格结构检测"""
    # HTML表格标签检测
    html_table_count = html_content.count('<table')
    html_tr_count = html_content.count('<tr')
    html_td_count = html_content.count('<td')
    
    # Markdown表格格式检测
    md_table_separators = md_content.count('---|')
    md_table_pipes = md_content.count('|')
    
    # 计算表格复杂度得分
    html_score = html_table_count * 10 + html_tr_count * 2 + html_td_count
    md_score = md_table_separators * 20 + (md_table_pipes // 3)  # 每行至少3个|才算表格
    
    return {
        'html_tables': html_table_count,
        'html_rows': html_tr_count, 
        'html_cells': html_td_count,
        'md_separators': md_table_separators,
        'md_pipes': md_table_pipes,
        'html_score': html_score,
        'md_score': md_score,
        'has_tables': html_table_count > 0 or md_table_separators > 0
    }

def analyze_content_quality(trafilatura_content, html2text_content, html_content):
    """分析内容质量并推荐最佳版本"""
    
    # 检测表格结构
    traf_tables = detect_table_structure(html_content, trafilatura_content)
    h2t_tables = detect_table_structure(html_content, html2text_content)
    
    # 内容长度分析
    traf_length = len(trafilatura_content.strip())
    h2t_length = len(html2text_content.strip())
    
    # 代码块检测
    traf_code_blocks = trafilatura_content.count('```')
    h2t_code_blocks = html2text_content.count('```')
    
    # 链接保留检测
    traf_links = trafilatura_content.count('[')
    h2t_links = html2text_content.count('[')
    
    analysis = {
        'trafilatura': {
            'length': traf_length,
            'code_blocks': traf_code_blocks,
            'links': traf_links,
            'table_score': traf_tables['md_score'],
            'tables_detected': traf_tables['md_separators']
        },
        'html2text': {
            'length': h2t_length,
            'code_blocks': h2t_code_blocks,
            'links': h2t_links,
            'table_score': h2t_tables['md_score'],
            'tables_detected': h2t_tables['md_separators']
        },
        'html_source': {
            'has_tables': traf_tables['has_tables'],
            'table_count': traf_tables['html_tables'],
            'row_count': traf_tables['html_rows'],
            'cell_count': traf_tables['html_cells']
        }
    }
    
    # 智能推荐逻辑
    recommendation = "trafilatura"  # 默认推荐
    reason = "默认选择，文本质量较好"
    
    # 如果源HTML有表格，且html2text解析出了表格
    if analysis['html_source']['has_tables'] and analysis['html2text']['tables_detected'] > 0:
        if analysis['trafilatura']['tables_detected'] == 0:
            recommendation = "html2text"
            reason = f"检测到{analysis['html_source']['table_count']}个HTML表格，html2text成功保留了表格格式"
        elif analysis['html2text']['table_score'] > analysis['trafilatura']['table_score'] * 1.5:
            recommendation = "html2text"
            reason = f"html2text的表格解析质量更高 ({analysis['html2text']['table_score']} vs {analysis['trafilatura']['table_score']})"
    
    # 如果内容长度差异很大，选择更完整的版本
    elif abs(h2t_length - traf_length) > min(h2t_length, traf_length) * 0.3:
        if h2t_length > traf_length:
            recommendation = "html2text"
            reason = f"html2text提取了更多内容 ({h2t_length} vs {traf_length} 字符)"
        else:
            recommendation = "trafilatura"
            reason = f"trafilatura提取了质量更好的内容 ({traf_length} vs {h2t_length} 字符)"
    
    return analysis, recommendation, reason

def extract_tables_from_html2text(content):
    """从html2text内容中提取表格部分"""
    lines = content.split('\n')
    tables = []
    current_table = []
    in_table = False
    
    for line in lines:
        # 检测表格开始 (包含|的行)
        if '|' in line and not line.strip().startswith('#'):
            if not in_table:
                in_table = True
                current_table = []
            current_table.append(line)
        else:
            # 表格结束
            if in_table and current_table:
                # 检查是否是有效的表格(至少2行且有分隔符)
                if len(current_table) >= 2 and any('---' in l for l in current_table):
                    tables.append('\n'.join(current_table))
                current_table = []
                in_table = False
    
    # 处理最后一个表格
    if in_table and current_table and len(current_table) >= 2:
        if any('---' in l for l in current_table):
            tables.append('\n'.join(current_table))
    
    return tables

def detect_code_language(code_content):
    """智能检测代码语言类型"""
    code_lower = code_content.lower()
    
    # 检测特征关键词
    if any(keyword in code_lower for keyword in ['import java', 'public class', 'public static void', 'system.out']):
        return 'java'
    elif any(keyword in code_lower for keyword in ['from openai import', 'import os', 'def ', 'python', 'print(']):
        return 'python'
    elif any(keyword in code_lower for keyword in ['import openai from', 'const ', 'let ', 'console.log', 'async ', 'await ']):
        return 'javascript'
    elif any(keyword in code_lower for keyword in ['curl -x', 'curl --', '-h "', 'post ', 'get ']):
        return 'curl'
    elif any(keyword in code_lower for keyword in ['<?php', '$_', 'echo ', 'function ']):
        return 'php'
    elif any(keyword in code_lower for keyword in ['package main', 'import (', 'func ', 'fmt.']):
        return 'go'
    elif any(keyword in code_lower for keyword in ['using system', 'public static', 'console.write']):
        return 'csharp'
    elif code_lower.strip().startswith('{') and '"' in code_content:
        return 'json'
    elif any(keyword in code_lower for keyword in ['http/', 'content-type:', 'authorization:']):
        return 'http'
    else:
        return 'text'

def analyze_code_block_hierarchy(lines, block_index):
    """分析代码块的层级结构"""
    
    # 向前查找上下文，最多查找10行
    context_lines = []
    for j in range(max(0, block_index-10), block_index):
        if lines[j].strip():
            context_lines.append(lines[j].strip())
    
    context_text = ' '.join(context_lines).lower()
    
    # 查找最近的 "示例代码" 标题
    example_title_found = False
    section_title = ""
    language_hint = ""
    
    for line in reversed(context_lines):
        line_clean = line.lower()
        
        # 检测语言层级提示（双层结构的标识）
        if any(lang in line_clean for lang in ['python', 'java', 'javascript', 'node.js', 'php', 'curl', 'http', 'go', 'c#']):
            if not language_hint:  # 取最近的语言提示
                language_hint = line.strip()
        
        # 检测示例代码标题
        if '示例代码' in line_clean or 'example' in line_clean:
            example_title_found = True
            section_title = line.strip()
            break
    
    return {
        'has_example_title': example_title_found,
        'section_title': section_title,
        'language_hint': language_hint,
        'is_nested': bool(language_hint and example_title_found),
        'context': context_lines[-3:] if context_lines else []
    }

def extract_enhanced_code_blocks(content):
    """增强的代码块提取，支持层级结构检测"""
    import re
    
    lines = content.split('\n')
    enhanced_blocks = []
    current_block = []
    in_code_block = False
    
    for i, line in enumerate(lines):
        # 检测代码块开始
        if line.strip().startswith('```'):
            if not in_code_block:
                # 代码块开始
                in_code_block = True
                current_block = [line]
            else:
                # 代码块结束
                current_block.append(line)
                code_content = '\n'.join(current_block)
                
                # 提取代码内容（去掉```）
                code_lines = current_block[1:-1]
                code_body = '\n'.join(code_lines)
                
                # 检测语言
                language = detect_code_language(code_body)
                
                # 分析层级结构
                hierarchy = analyze_code_block_hierarchy(lines, i)
                
                # 根据层级结构确定代码块标题
                if hierarchy['is_nested']:
                    # 双层结构：示例代码 - 语言
                    lang_from_hint = extract_language_from_hint(hierarchy['language_hint'])
                    block_type = lang_from_hint if lang_from_hint else detect_language_display_name(language)
                else:
                    # 单层结构：直接根据代码内容识别
                    block_type = detect_language_display_name(language)
                
                enhanced_blocks.append({
                    'type': block_type,
                    'language': language,
                    'content': code_body,
                    'full_block': code_content,
                    'hierarchy': hierarchy,
                    'is_nested': hierarchy['is_nested']
                })
                
                current_block = []
                in_code_block = False
        elif in_code_block:
            current_block.append(line)
    
    return enhanced_blocks

def extract_language_from_hint(hint_text):
    """从语言提示中提取标准语言名称"""
    hint_lower = hint_text.lower()
    
    if 'python' in hint_lower:
        return 'Python'
    elif 'java' in hint_lower and 'javascript' not in hint_lower:
        return 'Java'
    elif 'javascript' in hint_lower or 'node.js' in hint_lower:
        return 'JavaScript'
    elif 'php' in hint_lower:
        return 'PHP'
    elif 'curl' in hint_lower:
        return 'cURL'
    elif 'http' in hint_lower:
        return 'HTTP'
    elif 'go' in hint_lower:
        return 'Go'
    elif 'c#' in hint_lower:
        return 'C#'
    else:
        return None

def detect_language_display_name(language_code):
    """将语言代码转换为显示名称"""
    type_map = {
        'python': 'Python',
        'java': 'Java', 
        'javascript': 'JavaScript',
        'curl': 'cURL',
        'php': 'PHP',
        'go': 'Go',
        'http': 'HTTP',
        'json': 'JSON响应',
        'csharp': 'C#',
        'text': '代码示例'
    }
    return type_map.get(language_code, '代码示例')

def enhance_code_blocks_in_content(content):
    """在内容中增强代码块标识，智能处理现有标题"""
    
    # 第一步：为已有的"示例代码"标题添加语言标识
    lines = content.split('\n')
    enhanced_lines = []
    
    i = 0
    while i < len(lines):
        line = lines[i]
        
        # 检测示例代码标题
        if line.strip() == '**示例代码**':
            # 查找下一个代码块
            next_code_line = None
            for j in range(i+1, min(i+5, len(lines))):
                if lines[j].strip().startswith('```'):
                    next_code_line = lines[j].strip()
                    break
            
            # 根据代码块语言添加语言标识
            if next_code_line:
                lang = next_code_line.replace('```', '').strip()
                if lang:
                    display_name = detect_language_display_name(lang)
                    line = f"**示例代码 ({display_name})**"
        
        enhanced_lines.append(line)
        i += 1
    
    result = '\n'.join(enhanced_lines)
    
    # 第二步：为没有标题的代码块添加标题
    enhanced_blocks = extract_enhanced_code_blocks(result)
    
    for block in enhanced_blocks:
        old_block = block['full_block']
        hierarchy = block['hierarchy']
        
        # 如果没有示例代码标题，添加标题
        if not hierarchy['has_example_title']:
            new_block = f"**示例代码 ({block['type']})**\n\n```{block['language']}\n{block['content']}\n```"
            result = result.replace(old_block, new_block, 1)
        else:
            # 有标题但没有语言标识的代码块，只添加语言标识到代码块
            new_block = f"```{block['language']}\n{block['content']}\n```"
            result = result.replace(old_block, new_block, 1)
    
    return result

def remove_image_links_and_fix_urls(content):
    """移除图片链接，保留网页链接并转换为绝对链接"""
    import re
    
    # 移除图片链接: ![alt](url) 包括嵌套在链接中的图片
    content = re.sub(r'!\[.*?\]\([^)]+\)', '', content)
    
    # 移除空的粗体图片标记: ****
    content = re.sub(r'\*\*\*\*', '', content)
    
    # 清理链接中残留的空括号: [](<url>)
    content = re.sub(r'\[\]\(<([^>]+)>\)', r'', content)
    
    # 转换相对链接为绝对链接
    base_url = "https://help.aliyun.com"
    
    # 处理以 </ 开头的相对链接格式: (</>)
    def fix_angle_bracket_link(match):
        url = match.group(1)
        if url.startswith('/') and not url.startswith('//'):
            return f'<{base_url}{url}>'
        else:
            return match.group(0)
    
    content = re.sub(r'<(/[^>]*)>', fix_angle_bracket_link, content)
    
    # 处理标准markdown链接中的相对路径
    def fix_relative_link(match):
        link_text = match.group(1)
        url = match.group(2)
        
        # 如果是相对链接（以/开头但不是//），转换为绝对链接
        if url.startswith('/') and not url.startswith('//'):
            return f'[{link_text}]({base_url}{url})'
        else:
            return match.group(0)  # 保持原样
    
    content = re.sub(r'\[([^\]]*)\]\(([^)]+)\)', fix_relative_link, content)
    
    # 处理包含尖括号的markdown链接: [text](<url>)
    def fix_angle_bracket_relative_link(match):
        link_text = match.group(1)
        url = match.group(2)
        
        # 如果是相对链接（以/开头但不是//），转换为绝对链接
        if url.startswith('/') and not url.startswith('//'):
            return f'[{link_text}](<{base_url}{url}>)'
        else:
            return match.group(0)  # 保持原样
    
    content = re.sub(r'\[([^\]]*)\]\(<([^>]+)>\)', fix_angle_bracket_relative_link, content)
    
    # 清理多余的空行
    lines = content.split('\n')
    cleaned_lines = []
    prev_empty = False
    
    for line in lines:
        line = line.strip()
        if line == '':
            if not prev_empty:
                cleaned_lines.append('')
                prev_empty = True
        else:
            cleaned_lines.append(line)
            prev_empty = False
    
    return '\n'.join(cleaned_lines)

def extract_product_intro_from_html2text(html2text_content):
    """从html2text中提取产品介绍内容"""
    lines = html2text_content.split('\n')
    intro_content = []
    
    # 查找H1标题后到第一个表格或二级标题之间的内容
    h1_found = False
    for line in lines:
        stripped = line.strip()
        
        if stripped.startswith('# '):
            h1_found = True
            continue
            
        if h1_found:
            # 遇到表格、二级标题或特定分隔符就停止
            if (stripped.startswith('## ') or 
                stripped.startswith('|') or 
                stripped.startswith('---') or
                stripped.startswith('**通义千问') or
                '完整参数列表参考' in stripped):
                break
                
            # 跳过明显的导航噪声但保留重要内容
            if (stripped and 
                not stripped.startswith('更新时间') and
                not stripped.startswith('我的收藏') and
                not stripped.startswith('__') and
                not stripped.startswith('[](') and
                len(stripped) > 3):  # 进一步降低长度限制
                intro_content.append(stripped)
    
    return '\n\n'.join(intro_content) if intro_content else ""

def create_smart_mixed_content(trafilatura_content, html2text_content, html_content, source_file):
    """创建真正智能的混合内容：表格用html2text，代码用trafilatura，去除图片"""
    
    analysis, _, _ = analyze_content_quality(
        trafilatura_content, html2text_content, html_content
    )
    
    # 1. 从html2text提取表格
    tables = extract_tables_from_html2text(html2text_content)
    
    # 2. 提取代码块信息（初步分析用）
    initial_blocks = extract_enhanced_code_blocks(trafilatura_content)
    
    # 3. 选择基础内容 (优先trafilatura的文本质量)
    base_content = clean_markdown(trafilatura_content)
    
    # 4. 检查并补充产品介绍内容
    product_intro = extract_product_intro_from_html2text(html2text_content)
    if product_intro and "文本生成模型" in product_intro:
        # 检查trafilatura是否遗漏了产品介绍
        if "文本生成模型能够基于给定的提示信息" not in base_content:
            print("🔄 检测到产品介绍缺失，正在从html2text补充")
            # 在文档开头插入产品介绍
            base_content = product_intro + "\n\n" + base_content
    
    # 5. 增强代码块标识
    print("🔧 正在增强代码块标识...")
    base_content = enhance_code_blocks_in_content(base_content)
    enhanced_blocks = extract_enhanced_code_blocks(base_content)
    
    # 6. 如果trafilatura丢失了表格，用html2text的表格替换
    if analysis['html_source']['has_tables'] and analysis['trafilatura']['tables_detected'] == 0 and tables:
        print(f"🔄 检测到表格缺失，正在从html2text补充 {len(tables)} 个表格")
        
        # 在适当位置插入表格
        base_lines = base_content.split('\n')
        enhanced_lines = []
        table_inserted = False
        
        for i, line in enumerate(base_lines):
            enhanced_lines.append(line)
            
            # 在模型介绍相关部分插入表格
            if (not table_inserted and 
                ('模型' in line or '通义千问' in line or '商业版' in line) and 
                ('：' in line or '版' in line)):
                enhanced_lines.append('')
                for table in tables:
                    enhanced_lines.append(table)
                    enhanced_lines.append('')
                table_inserted = True
        
        base_content = '\n'.join(enhanced_lines)
    
    # 7. 移除图片链接并修复URL为绝对链接
    base_content = remove_image_links_and_fix_urls(base_content)
    
    # 8. 从html2text提取文档头部信息
    html2text_lines = html2text_content.split('\n')
    doc_header = []
    
    # 提取文档开头的重要信息（到第一个##标题为止）
    for line in html2text_lines:
        if line.strip().startswith('## ') and doc_header:  # 遇到第一个二级标题就停止
            break
        if line.strip():  # 非空行
            doc_header.append(line)
        if len(doc_header) > 20:  # 限制头部长度
            break
    
    # 保留重要的文档信息
    header_content = '\n'.join(doc_header[:15]) if doc_header else ""  # 取前15行重要信息
    
    # 组合最终内容：重要文档信息 + 优化后的内容
    if header_content:
        final_content = header_content + "\n\n---\n\n" + base_content
    else:
        final_content = base_content
    
    return final_content

def main():
    parser = argparse.ArgumentParser(description="HTML转Markdown工具 - 智能混合解析（精简版）")
    parser.add_argument("html_file", help="要转换的HTML文件路径")
    parser.add_argument("-o", "--output", help="输出目录（默认为HTML文件所在目录）")
    
    args = parser.parse_args()
    
    # 检查依赖
    try:
        import trafilatura
        import html2text
    except ImportError:
        print("❌ 缺少依赖，请先安装: uv add trafilatura html2text")
        return
    
    success = convert_html_to_markdown(args.html_file, args.output)
    
    if success:
        print("\n🎉 转换完成！")
    else:
        print("\n❌ 转换失败")

if __name__ == "__main__":
    main()