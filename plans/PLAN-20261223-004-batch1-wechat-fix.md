# 第一批修复具体变更方案（待用户批准，未实施）

- 方案编号：PLAN-20261223-004-batch1
- 前置：REPORT-20261223-004 诊断通过，ChatGPT 原则认可，分批实施
- 边界：不修改生产环境、不动凭证/队列/配置，等用户明确批准

## 进程生命周期补充证据
- daemon.py 主循环 while True，无正常退出路径；仅两处 sys.exit：登录过期 clean exit(0)、配置错误 exit(2)
- 日志中从未出现登录过期或配置错误记录，也无崩溃堆栈
- 重启间隔 19-66 秒不等（近期样本），与 hook 15 秒轮询 + worker 会话回收节奏吻合，无固定周期崩溃特征
- 结论：daemon 被运行环境回收（后台进程随 worker 会话结束被杀），非主动退出、非程序崩溃

## 1. 健康检查脚本修改内容
- hook 脚本 wechat-bridge-inbox.sh 增加三项检查：进程存活（pgrep）、日志最新时间距今、inbox/outbox 积压数
- 状态写入 hook state 目录：last_ok_time、consecutive_failures、last_alert_time
- 仅当 inbox 有新消息、session_expired 标记出现、或连续失败达阈值时 wake，其余 silent

## 2. 消息 ID 与发送状态记录格式
- 消息 ID：沿用现有格式 <unix时间戳>-<12位hash>（inbox/done 文件名已是此格式）
- 发送状态记录：state/send-status.jsonl，每行一条 JSON：
  {"msg_id":"...","direction":"out","status":"sent|failed|retrying","attempts":1,"ts":"ISO8601","error":""}
- 定时提醒继续用 .sent 标记防重复

## 3. 防无限重启循环
- 拉起前查 consecutive_failures：连续失败 >=5 次进入冷却，冷却期 10 分钟内不再拉起，只告警一次
- 每次成功存活超 2 分钟清零失败计数
- 单实例锁：拉起前 pgrep 确认无现有进程，避免双实例

## 4. 备份与回滚
- 修改前：hooks.view 导出当前脚本全文，存 workspace/wechat-bridge/backup/hook-YYYYMMDD-HHMM.sh
- 回滚：hooks.update 恢复备份脚本全文，dry_run 验证后 enable
- 凭证、config.json、inbox/outbox/done 全程不动

## 5. 不影响真实提醒的测试
- 先 dry_run 新脚本（不 wake、不拉起），确认判断逻辑
- 测试消息用独立 outbox 文件名 test-*，发送对象仅用户本人，内容标注测试
- 避开真实提醒时间窗（整点前后 5 分钟不测试）
- 测试后核对 send-status.jsonl 与日志，确认无重复发送
