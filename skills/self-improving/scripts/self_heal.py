#!/usr/bin/env python3
"""
Self-Healing Script - 整合到官方 self-improving skill
检测已知失败模式，自动修复或记录到记忆系统
"""
import subprocess
import json
import os
import re
import sys
from datetime import datetime, timedelta

SELF_IMPROVING_DIR = os.path.expanduser("~/self-improving")
WORKSPACE = "/root/.openclaw/workspace"
AFFILIATE_BLOG = f"{WORKSPACE}/affiliate-blog"
YAOHEHE_IO = f"{WORKSPACE}/yaohehe.github.io"

def ts():
    return datetime.now().strftime('%Y-%m-%d %H:%M')

def log(msg, level="INFO"):
    print(f"[{ts()}] {level}: {msg}", flush=True)

def update_heartbeat_state(result, actions):
    """更新 heartbeat-state.md"""
    state_file = f"{SELF_IMPROVING_DIR}/heartbeat-state.md"
    now = datetime.now().isoformat()
    
    content = f"""# Self-Improving Heartbeat State

last_heartbeat_started_at: {now}
last_reviewed_change_at: {now}
last_heartbeat_result: {result}

## Last actions
{actions}
"""
    with open(state_file, "w") as f:
        f.write(content)

def append_to_domain(domain_file, entry_text):
    """向 domain 文件追加条目（自动创建）"""
    if not os.path.exists(domain_file):
        os.makedirs(os.path.dirname(domain_file), exist_ok=True)
        with open(domain_file, "w") as f:
            f.write(f"# Domain: {os.path.basename(domain_file)[:-3]}\n\n")
    
    with open(domain_file, "a") as f:
        f.write(entry_text + "\n")

def check_publish_script_token_logic():
    """检查 publish-articles.py 的 token 提取逻辑"""
    path = f"{AFFILIATE_BLOG}/publish-articles.py"
    if not os.path.exists(path):
        return False, "publish-articles.py 不存在"
    
    with open(path) as f:
        content = f.read()
    
    has_raise = "raise RuntimeError" in content and "GITHUB_TOKEN" in content
    has_fallback = "extract_token_from_git_remote" in content
    has_exit_on_fail = "sys.exit(1)" in content and "pushed == 0" in content
    
    if has_raise and has_fallback and has_exit_on_fail:
        return True, "Token 提取逻辑完善（git remote URL 兜底 + 退出码）"
    else:
        missing = []
        if not has_raise: missing.append("RuntimeError")
        if not has_fallback: missing.append("extract_token_from_git_remote")
        if not has_exit_on_fail: missing.append("sys.exit(1)")
        return False, f"缺少: {', '.join(missing)}"

def check_git_remote_tokens():
    """检查 git remote URL 是否包含 token"""
    repos = [
        ("yaohehe.github.io", YAOHEHE_IO),
        ("affiliate-blog", AFFILIATE_BLOG),
    ]
    results = {}
    for name, path in repos:
        if not os.path.exists(path):
            continue
        try:
            r = subprocess.run(["git", "config", "--get", "remote.origin.url"],
                             cwd=path, capture_output=True, text=True, timeout=10)
            url = r.stdout.strip()
            if "x-access-token:" in url:
                results[name] = ("OK", url[:60] + "...")
            elif "ghp_" in url or "github.com" in url:
                results[name] = ("WARN", "remote 不含 token，可能 push 失败")
            else:
                results[name] = ("ERROR", "无法读取 remote")
        except Exception as e:
            results[name] = ("ERROR", str(e))
    return results

def check_git_status():
    """检查 git 工作区是否有未提交更改"""
    repos = [
        ("affiliate-blog", AFFILIATE_BLOG),
        ("yaohehe.github.io", YAOHEHE_IO),
    ]
    issues = []
    for name, path in repos:
        if not os.path.exists(path):
            continue
        try:
            r = subprocess.run(["git", "status", "--porcelain"],
                             cwd=path, capture_output=True, text=True, timeout=10)
            if r.stdout.strip():
                untracked = len([l for l in r.stdout.strip().split("\n") if l.startswith("??")])
                modified = len([l for l in r.stdout.strip().split("\n") if l.startswith("M ")])
                issues.append({
                    "repo": name,
                    "untracked": untracked,
                    "modified": modified,
                    "detail": r.stdout.strip()[:200]
                })
        except:
            pass
    return issues

def check_gateway_errors():
    """扫描 gateway.log 最近 48 小时的错误"""
    issues = []
    log_path = "/root/.openclaw/logs/gateway.log"
    if not os.path.exists(log_path):
        return issues
    
    try:
        with open(log_path, "r") as f:
            lines = f.readlines()
    except:
        return issues
    
    recent = lines[-500:] if len(lines) > 500 else lines
    cutoff = datetime.now() - timedelta(hours=48)
    
    for line in recent:
        if not any(kw in line.upper() for kw in ["ERROR", "FATAL", "TIMEOUT", "401", "403", "UNAUTHORIZED"]):
            continue
        m = re.match(r"(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})", line)
        if not m:
            continue
        try:
            ts = datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S")
            if ts > cutoff:
                issues.append({
                    "timestamp": m.group(1),
                    "detail": line.strip()[:150]
                })
        except:
            pass
    return issues

def main():
    log("=" * 50)
    log(f"🔧 Self-Healing 检查开始")
    log("=" * 50)
    
    actions = []
    all_ok = True
    
    # 1. Token 提取逻辑检查
    log("检查 1: publish-articles.py Token 逻辑...")
    ok, detail = check_publish_script_token_logic()
    if ok:
        log(f"  ✅ {detail}")
    else:
        log(f"  ⚠️  {detail}", "WARN")
        append_to_domain(
            f"{SELF_IMPROVING_DIR}/domains/devops.md",
            f"- {datetime.now().strftime('%Y-%m-%d')}: ⚠️ {detail}"
        )
        all_ok = False
    
    # 2. Git Remote Token 状态
    log("检查 2: Git Remote Token 状态...")
    remote_results = check_git_remote_tokens()
    for repo, (status, detail) in remote_results.items():
        if status == "OK":
            log(f"  ✅ {repo}: {detail}")
        else:
            log(f"  ⚠️  {repo}: {detail}", "WARN")
            all_ok = False
    
    # 3. Git 工作区状态
    log("检查 3: Git 工作区状态...")
    git_issues = check_git_status()
    if git_issues:
        for issue in git_issues:
            log(f"  ⚠️  {issue['repo']}: {issue['untracked']} 未跟踪, {issue['modified']} 已修改", "WARN")
        append_to_domain(
            f"{SELF_IMPROVING_DIR}/domains/devops.md",
            f"- {datetime.now().strftime('%Y-%m-%d')}: Git 未推送: {[i['repo'] for i in git_issues]}"
        )
        all_ok = False
    else:
        log(f"  ✅ Git 工作区干净")
    
    # 4. Gateway 日志扫描
    log("检查 4: Gateway 日志（最近48h）...")
    log_issues = check_gateway_errors()
    if log_issues:
        error_counts = {}
        for issue in log_issues:
            key = issue["detail"][:60]
            error_counts[key] = error_counts.get(key, 0) + 1
        for detail, count in error_counts.items():
            log(f"  ⚠️  [{count}x] {detail[:80]}", "WARN")
        all_ok = False
    else:
        log(f"  ✅ 无新增错误")
    
    log("=" * 50)
    if all_ok:
        log("✅ 所有检查通过")
        update_heartbeat_state("ok", "所有检查通过，无问题")
    else:
        log("⚠️ 发现问题，请检查上面详情")
        update_heartbeat_state("issues_found", "发现问题，详见 domains/devops.md")
    log("=" * 50)

if __name__ == "__main__":
    main()
