#!/usr/bin/env python3
"""
weekly_maintenance.py - 官方 self-improving 配套
每周日自动运行：自省 + 记忆整合 + 索引更新 + 纠正扫描
"""
import os
import json
import re
from datetime import datetime, timedelta

SI_DIR = os.path.expanduser("~/self-improving")
LOG_DIR = os.path.expanduser("~/.openclaw/logs")

def ts():
    return datetime.now().strftime('%Y-%m-%d %H:%M')

def log(msg):
    print(f"[{ts()}] {msg}", flush=True)

# ─── 自省：扫描本周完成的工作 ────────────────────────────

def scan_week_reflections():
    """扫描本周 session 日志，生成自省条目"""
    cutoff = datetime.now() - timedelta(days=7)
    sessions = []
    
    if not os.path.exists(LOG_DIR):
        return []
    
    for fname in os.listdir(LOG_DIR):
        if not (fname.startswith('session-') and fname.endswith('.jsonl')):
            continue
        fpath = os.path.join(LOG_DIR, fname)
        if datetime.fromtimestamp(os.mtime(fpath)) >= cutoff:
            sessions.append(fpath)
    
    reflections = []
    task_keywords = ['完成', '成功', '发布', '生成', '修复', '创建', '配置', '部署']
    
    for path in sessions:
        try:
            with open(path, 'r') as f:
                lines = f.readlines()
        except:
            continue
        
        for line in lines:
            try:
                entry = json.loads(line.strip())
            except:
                continue
            
            if entry.get('role') != 'assistant':
                continue
            
            content = entry.get('content', '')
            if isinstance(content, list):
                content = ' '.join(c.get('text', '') for c in content if isinstance(c, dict))
            
            if not content or not isinstance(content, str):
                continue
            
            # 检测完成了重要工作
            for kw in task_keywords:
                if kw in content and len(content) > 50:
                    reflections.append({
                        "timestamp": entry.get('timestamp', ''),
                        "task": content[:100],
                        "keyword": kw
                    })
                    break
    
    return reflections[:10]  # 最多10条

def write_reflection(reflections):
    """生成自省记录"""
    if not reflections:
        log("  无本周工作记录，跳过自省")
        return
    
    today = datetime.now().strftime('%Y-%m-%d')
    reflections_file = f"{SI_DIR}/reflections.md"
    
    # 检查今日是否已有记录
    if os.path.exists(reflections_file):
        with open(reflections_file, 'r') as f:
            if today in f.read():
                log("  今日自省已存在，跳过")
                return
    
    entry = f"""
## {today} — Weekly Review

**What I did:** {len(reflections)} 条工作记录
"""
    for r in reflections[:5]:
        entry += f"- {r.get('keyword')}: {r.get('task')[:80]}...\n"
    
    entry += f"""
**Outcome:** 本周共处理 {len(reflections)} 个任务
**Reflection:** 检查工作质量和一致性
**Lesson:** 持续优化流程，减少重复错误
**Status:** ⏳ candidate
"""
    
    with open(reflections_file, 'a') as f:
        f.write(entry + "\n")
    
    log(f"  自省已写入 reflections.md ({len(reflections)} 条)")

# ─── 记忆整合：HOT/WARM/COLD 分层检查 ─────────────────

def check_memory_health():
    """检查记忆文件健康状态"""
    issues = []
    
    memory_file = f"{SI_DIR}/memory.md"
    if os.path.exists(memory_file):
        with open(memory_file, 'r') as f:
            lines = len(f.readlines())
        if lines > 100:
            issues.append(f"memory.md ({lines} lines) 超过 100 行，建议整合")
    
    for domain in ['seo.md', 'devops.md']:
        dfile = f"{SI_DIR}/domains/{domain}"
        if os.path.exists(dfile):
            with open(dfile, 'r') as f:
                lines = len(f.readlines())
            if lines > 200:
                issues.append(f"domains/{domain} ({lines} lines) 超过 200 行")
    
    return issues

def update_index():
    """更新 index.md"""
    lines = []
    lines.append("# Memory Index\n")
    lines.append(f"Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n")
    lines.append("## HOT (always loaded)\n")
    
    memory_file = f"{SI_DIR}/memory.md"
    if os.path.exists(memory_file):
        with open(memory_file, 'r') as f:
            lc = len(f.readlines())
        lines.append(f"- memory.md: {lc} lines\n")
    
    corrections = f"{SI_DIR}/corrections.md"
    if os.path.exists(corrections):
        with open(corrections, 'r') as f:
            lc = len(f.readlines())
        lines.append(f"- corrections.md: {lc} lines\n")
    
    lines.append("\n## WARM (load on demand)\n")
    domains_dir = f"{SI_DIR}/domains"
    if os.path.exists(domains_dir):
        for fname in sorted(os.listdir(domains_dir)):
            if fname.endswith('.md'):
                with open(os.path.join(domains_dir, fname), 'r') as f:
                    lc = len(f.readlines())
                lines.append(f"- domains/{fname}: {lc} lines\n")
    
    lines.append("\n## COLD (archived)\n")
    archive_dir = f"{SI_DIR}/archive"
    if os.path.exists(archive_dir):
        for fname in sorted(os.listdir(archive_dir)):
            if fname.endswith('.md'):
                with open(os.path.join(archive_dir, fname), 'r') as f:
                    lc = len(f.readlines())
                lines.append(f"- archive/{fname}: {lc} lines\n")
    
    with open(f"{SI_DIR}/index.md", 'w') as f:
        f.writelines(lines)
    
    log(f"  index.md 已更新")

# ─── 纠正扫描 ───────────────────────────────────────────

CORRECTION_PATTERNS = [
    re.compile(r'^([^。\n]{3,30})(不对|错了|应该不是|更准确地说|不是这样的|我的意思是|重新理解)'),
    re.compile(r'^不对[，,]'),
    re.compile(r'^错了[，,]'),
    re.compile(r'应该(不|没)?是'),
]

def scan_corrections():
    """扫描本周纠正并写入 corrections.md"""
    cutoff = datetime.now() - timedelta(days=7)
    sessions = []
    
    if not os.path.exists(LOG_DIR):
        return 0
    
    for fname in os.listdir(LOG_DIR):
        if not (fname.startswith('session-') and fname.endswith('.jsonl')):
            continue
        fpath = os.path.join(LOG_DIR, fname)
        if datetime.fromtimestamp(os.mtime(fpath)) >= cutoff:
            sessions.append(fpath)
    
    # 加载已有纠正用于去重
    corrections_file = f"{SI_DIR}/corrections.md"
    existing = set()
    if os.path.exists(corrections_file):
        with open(corrections_file, 'r') as f:
            for line in f:
                if '- [' in line:
                    idx = line.find(']')
                    if idx > 0:
                        existing.add(line[idx+1:idx+81].strip())
    
    new_corrections = []
    for path in sessions:
        try:
            with open(path, 'r') as f:
                lines = f.readlines()
        except:
            continue
        
        for line in lines:
            try:
                entry = json.loads(line.strip())
            except:
                continue
            
            if entry.get('role') != 'user':
                continue
            
            content = entry.get('content', '')
            if isinstance(content, list):
                content = ' '.join(c.get('text', '') for c in content if isinstance(c, dict))
            
            if not content or not isinstance(content, str):
                continue
            
            content = content.strip()
            if any(p.search(content) for p in CORRECTION_PATTERNS):
                key = content[:80]
                if key not in existing:
                    new_corrections.append({
                        "timestamp": entry.get('timestamp', datetime.now().isoformat()),
                        "content": content,
                        "source": os.path.basename(path)
                    })
                    existing.add(key)
    
    if not new_corrections:
        log("  无新纠正")
        return 0
    
    # 写入 corrections.md
    today = datetime.now().strftime('%Y-%m-%d')
    section_exists = False
    if os.path.exists(corrections_file):
        with open(corrections_file, 'r') as f:
            content = f.read()
        section_exists = f"## {today}" in content
    
    with open(corrections_file, 'a') as f:
        if not section_exists:
            f.write(f"\n## {today}\n")
        for c in new_corrections:
            ts_short = c.get('timestamp', '')[:16]
            f.write(f"- [{ts_short}] {c.get('content', '')[:500].strip()}\n")
    
    log(f"  写入 {len(new_corrections)} 条纠正")
    return len(new_corrections)

# ─── 主程序 ─────────────────────────────────────────────

def main():
    log("=" * 50)
    log("🧠 Self-Improving 每周维护开始")
    log("=" * 50)
    
    # 1. 自省
    log("\n📝 Step 1: 自省扫描...")
    reflections = scan_week_reflections()
    write_reflection(reflections)
    
    # 2. 纠正扫描
    log("\n📝 Step 2: 纠正扫描...")
    scan_corrections()
    
    # 3. 记忆健康检查
    log("\n📝 Step 3: 记忆健康检查...")
    issues = check_memory_health()
    if issues:
        for issue in issues:
            log(f"  ⚠️  {issue}")
    else:
        log("  ✅ 所有记忆文件健康")
    
    # 4. 索引更新
    log("\n📝 Step 4: 更新 index.md...")
    update_index()
    
    # 5. 更新 heartbeat-state
    state_file = f"{SI_DIR}/heartbeat-state.md"
    now = datetime.now().isoformat()
    state_content = f"""# Self-Improving Heartbeat State

last_heartbeat_started_at: {now}
last_reviewed_change_at: {now}
last_heartbeat_result: weekly_ok

## Last actions
- {datetime.now().strftime('%Y-%m-%d %H:%M')}: 每周维护完成
"""
    with open(state_file, 'w') as f:
        f.write(state_content)
    log("  heartbeat-state.md 已更新")
    
    log("\n" + "=" * 50)
    log("✅ 每周维护完成")
    log("=" * 50)

if __name__ == "__main__":
    main()
