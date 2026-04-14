# HEARTBEAT.md - Proactive Health Checks

_Configured: 2026-03-22_

## 📊 Every 30 Minutes Check

When triggered, perform these checks and report only if issues detected:

1. **Context Size**
   - If promptTokens > 150k (75% of 200k), warn: "Context approaching limit: X/200k"
   - If promptTokens > 180k (90%), alert: "CRITICAL: Context near overflow"

2. **Cost Monitoring**
   - If daily cost > $0.05 (adjustable), report: "Cost alert: $X today"
   - Track token usage trends (input vs output ratio)

3. **Channel Health**
   - Verify all enabled channels are responsive
   - If any channel fails connection test, note: "Channel X unreachable"

4. **Plugin Status**
   - Check for plugin errors in logs (gateway.log)
   - Report if any plugin has crashed or disabled

## 📅 Daily (9:00 AM) Checks

1. **Self-Improving 健康扫描**
   - Run: `python3 ~/.openclaw/workspace/skills/self-improving-agent-cn/self_repair.py`
   - 自动检查：已知失败模式是否仍存在 / git 状态是否干净 / gateway 日志错误
   - 如发现 `⚠️ 发现 N 个问题`：报告摘要，不废话细节
   - 如发现 `✅ 系统健康`：静默（不需要报告）

2. **Skill Updates**
   - Run: `clawhub list --outdated` (if available)
   - If updates found: "X skills have updates available"

3. **Error Log Review**
   - Scan gateway.log for ERROR/FATAL in last 24h
   - Report: "X errors detected [link/reference]"

4. **Disk Space**
   - Check workspace disk usage
   - Alert if < 1GB free: "Low disk space: X GB remaining"

## 📆 Weekly (Sunday 10:00 AM) Checks

1. **Skill Usage Audit**
   - Review skills/ directory for unused skills
   - Suggest: "Consider removing: [list] if not used in 30 days"

2. **Configuration Audit**
   - Verify config has not drifted from baseline (MEMORY.md)
   - Report any unauthorized changes

3. **Security Review**
   - Check gateway.auth.mode and tokens
   - Verify controlUi.allowedOrigins are expected

## 🎯 Silent on Success

If all checks pass, simply return: `HEARTBEAT_OK`

Do NOT list all checked items when everything is fine.

## 🛠️ Implementation Notes

- Use `session_status` for context size and cost
- Use `exec` for log/file checks (tail, grep, df)
- For channel health, attempt a lightweight ping if tool available
- Keep output concise - only report deviations from thresholds

## 📈 Thresholds (Customizable)

- Context warning: 75% (150k tokens)
- Context critical: 90% (180k tokens)
- Cost daily soft limit: $0.05
- Disk space minimum: 1GB free

_Adjust thresholds based on actual usage patterns after 1 week monitoring._
