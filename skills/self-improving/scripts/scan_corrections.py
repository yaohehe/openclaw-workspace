#!/usr/bin/env python3
"""
scan_corrections.py - 官方 self-improving 配套脚本
扫描最近对话日志，提取用户纠正并写入 ~/self-improving/corrections.md
"""
import os
import re
from datetime import datetime, timedelta

LOG_DIR = os.path.expanduser("~/.openclaw/logs")
SI_DIR = os.path.expanduser("~/self-improving")

CORRECTION_PATTERNS = [
    re.compile(r'^([^。\n]{3,30})(不对|错了|应该不是|更准确地说|不是这样的|我的意思是|重新理解)'),
    re.compile(r'^不对[，,]'),
    re.compile(r'^错了[，,]'),
    re.compile(r'应该(不|没)?是'),
]

def get_recent_sessions(days=7):
    cutoff = datetime.now() - timedelta(days=days)
    sessions = []
    if not os.path.exists(LOG_DIR):
        return sessions
    for fname in os.listdir(LOG_DIR):
        if fname.startswith('session-') and fname.endswith('.jsonl'):
            fpath = os.path.join(LOG_DIR, fname)
            if datetime.fromtimestamp(os.mtime(fpath)) >= cutoff:
                sessions.append(fpath)
    return sessions

def load_existing_corrections():
    """加载已有的 corrections.md 内容用于去重"""
    path = f"{SI_DIR}/corrections.md"
    if not os.path.exists(path):
        return set()
    with open(path, 'r') as f:
        content = f.read()
    # 提取已存在的纠正内容（前80字符）用于去重
    lines = content.split('\n')
    existing = set()
    for line in lines:
        if '- [' in line and ']' in line:
            # 提取时间戳后的内容
            idx = line.find(']')
            if idx > 0:
                existing.add(line[idx+1:idx+81].strip())
    return existing

def write_corrections(new_corrections):
    """追加到 corrections.md"""
    corrections_file = f"{SI_DIR}/corrections.md"
    today = datetime.now().strftime('%Y-%m-%d')
    
    # 检查今日是否已有 section
    section_exists = False
    if os.path.exists(corrections_file):
        with open(corrections_file, 'r') as f:
            content = f.read()
        section_exists = f"## {today}" in content
    
    if not section_exists:
        with open(corrections_file, 'a') as f:
            f.write(f"\n## {today}\n")
    
    with open(corrections_file, 'a') as f:
        for c in new_corrections:
            ts = c.get('timestamp', '')[:16]
            content = c.get('content', '')[:500].strip()
            source = c.get('source', 'unknown')
            f.write(f"- [{ts}] {content}\n")
    
    return len(new_corrections)

def main():
    print(f"[{datetime.now()}] scan_corrections.py 开始 | 扫描最近 7 天对话日志")
    sessions = get_recent_sessions(days=7)
    print(f"  找到 {len(sessions)} 个相关 session")
    
    existing = load_existing_corrections()
    new_corrections = []
    
    for path in sessions:
        try:
            with open(path, 'r') as f:
                lines = f.readlines()
        except Exception:
            continue
        
        for line in lines:
            try:
                import json
                entry = json.loads(line.strip())
            except Exception:
                continue
            
            if entry.get('role') != 'user':
                continue
            
            content = entry.get('content', '')
            if isinstance(content, list):
                content = ' '.join(c.get('text', '') for c in content if isinstance(c, dict))
            
            if not content or not isinstance(content, str):
                continue
            
            content = content.strip()
            matched = any(p.search(content) for p in CORRECTION_PATTERNS)
            if not matched:
                continue
            
            # 去重
            if content[:80] not in existing:
                new_corrections.append({
                    "timestamp": entry.get('timestamp', datetime.now().isoformat()),
                    "content": content,
                    "source": os.path.basename(path)
                })
                existing.add(content[:80])
    
    print(f"  发现 {len(new_corrections)} 条潜在纠正")
    if new_corrections:
        n = write_corrections(new_corrections)
        print(f"  写入 {n} 条到 ~/self-improving/corrections.md")
    else:
        print("  无新纠正")
    print(f"[{datetime.now()}] scan_corrections.py 结束")

if __name__ == '__main__':
    main()
