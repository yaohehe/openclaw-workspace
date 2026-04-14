#!/usr/bin/env python3
"""
scan_corrections.py
扫描最近对话日志，提取用户纠正并写入 corrections.jsonl
"""
import os
import json
import re
from datetime import datetime, timedelta

MEMORY_DIR = os.path.expanduser("~/.openclaw/memory/self-improving")
LOG_DIR = os.path.expanduser("~/.openclaw/logs")

CORRECTION_PATTERNS = [
    re.compile(r'^([^。\n]{3,30})(不对|错了|应该不是|更准确地说|不是这样的|我的意思是|重新理解)'),
    re.compile(r'^不对[，,]'),
    re.compile(r'^错了[，,]'),
    re.compile(r'应该(不|没)?是'),
]

def get_recent_sessions(days=7):
    """获取最近 N 天的 session 日志"""
    cutoff = datetime.now() - timedelta(days=days)
    sessions = []
    if not os.path.exists(LOG_DIR):
        return sessions
    for fname in os.listdir(LOG_DIR):
        if fname.startswith('session-') and fname.endswith('.jsonl'):
            fpath = os.path.join(LOG_DIR, fname)
            mtime = datetime.fromtimestamp(os.mtime(fpath))
            if mtime >= cutoff:
                sessions.append(fpath)
    return sessions

def extract_corrections(session_paths):
    """从 session 日志中提取用户纠正"""
    corrections = []
    for path in session_paths:
        try:
            with open(path, 'r') as f:
                lines = f.readlines()
        except Exception:
            continue

        for line in lines:
            try:
                entry = json.loads(line.strip())
            except Exception:
                continue

            # 只看用户消息
            role = entry.get('role', '')
            if role != 'user':
                continue

            content = entry.get('content', '')
            if isinstance(content, list):
                content = ' '.join(c.get('text', '') for c in content if isinstance(c, dict))

            if not content or not isinstance(content, str):
                continue

            content = content.strip()
            matched = False
            for pattern in CORRECTION_PATTERNS:
                if pattern.search(content):
                    matched = True
                    break

            if matched:
                # 去重：检查是否已存在相近内容
                is_duplicate = any(
                    content[:50] in str(existing.get('content', ''))
                    for existing in corrections
                )
                if not is_duplicate:
                    corrections.append({
                        "timestamp": entry.get('timestamp', datetime.now().isoformat()),
                        "content": content[:500],
                        "source": os.path.basename(path)
                    })

    return corrections

def write_corrections(corrections):
    """写入 corrections.jsonl"""
    os.makedirs(MEMORY_DIR, exist_ok=True)
    corrections_file = f"{MEMORY_DIR}/corrections.jsonl"
    existing = []
    if os.path.exists(corrections_file):
        with open(corrections_file, 'r') as f:
            for line in f:
                try:
                    existing.append(json.loads(line.strip()))
                except Exception:
                    pass

    # 去重
    new_corrections = []
    for nc in corrections:
        duplicate = any(
            nc['content'][:80] == ec.get('content', '')[:80]
            for ec in existing + new_corrections
        )
        if not duplicate:
            new_corrections.append(nc)

    if new_corrections:
        with open(corrections_file, 'a') as f:
            for c in new_corrections:
                entry = {
                    "timestamp": c['timestamp'],
                    "content": c['content'],
                    "source": c['source'],
                    "category": "user_correction",
                    "action": "review_and_apply"
                }
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    return len(new_corrections)

def main():
    print(f"[{datetime.now()}] scan_corrections.py 开始 | 扫描最近 7 天对话日志")
    sessions = get_recent_sessions(days=7)
    print(f"  找到 {len(sessions)} 个相关 session")
    corrections = extract_corrections(sessions)
    print(f"  发现 {len(corrections)} 条潜在纠正")
    if corrections:
        n = write_corrections(corrections)
        print(f"  写入 {n} 条新纠正到 corrections.jsonl")
    else:
        print("  无新纠正，跳过写入")
    print(f"[{datetime.now()}] scan_corrections.py 结束")

if __name__ == '__main__':
    main()
