# A+ 最终实施方案（待最终授权，未实施）

- 编号：PLAN-20261223-009-Aplus-final
- 执行时间：2026-12-23 22:56 CST
- 边界：未改生产 hook/daemon.py，未动代理凭证与真实队列，未重启，未发真实消息

## 一、boot_id 准确含义
- boot_id 变化仅代表新的系统启动周期，不能单独证明 VM 被替换
- 检查结果：未发现可读的平台实例 ID 或生命周期事件接口；无法区分 VM 替换与同一 VM 重启
- 命名统一为 boot_cycle_changed，禁止误报 vm_replaced
- 失败计数重置审计：重置前将 {old_boot_id,new_boot_id,old_failures,ts,reason:"boot_cycle_changed"} 追加写入 state/boot-audit.jsonl，保留历史

## 二、家目录持久化证据
- 挂载：/home/hatch 为 btrfs（/dev/mapper/rv），overlay 叠加；队列/状态/done/.sent 均在 ~/workspace/wechat-bridge 下
- 已实际验证：普通进程重启后队列与 .sent 保留（今日三条提醒 .sent 仍在）；今晚 VM 开机周期变化后家目录文件仍在（22:13 开机，文件完好）
- 仅平台设计推断：VM 替换后家目录由平台恢复（文档称家目录持久、运行时恢复 saved jobs/hooks）
- 风险声明：VM 替换后持久化无法在本环境主动验证（禁止重启 VM），列为风险，不承诺数据绝不丢失；关键状态另有 GitHub 报告留档

## 三、文件修改清单与 diff 设计
- 仅改 hook 脚本 wechat-bridge-inbox.sh，新增 boot_cycle_changed 检测段：
  - 读取 /proc/sys/kernel/random/boot_id，与 hook state 中 last_boot_id 对比
  - 变化时：写 boot-audit.jsonl、重置 consecutive_failures、更新 last_boot_id、继续正常检测流程
  - 不变时：走第一批现有逻辑
- 新增 state/boot-audit.jsonl（审计日志）
- 不改 daemon.py、凭证、队列、代理

## 四、恢复顺序
1. hook 轮询检测 boot_cycle_changed 与 daemon 存活
2. daemon 不在 -> wake daemon_down -> agent 后台拉起 daemon（带工具环境代理）
3. daemon 恢复后处理 outbox 积压（状态机防重复，无法确认不重发）
4. inbox 新消息 wake 处理，处理完移 done/

## 五、数据持久化与恢复边界
- 持久：家目录内队列/状态/备份/审计
- 不持久：进程、/tmp、系统目录 unit
- 边界：VM 替换持久化为平台设计推断，未主动验证，列风险

## 六、测试用例与验收标准
- 模拟 boot_id 变化（改 state 中 last_boot_id 为假值，dry_run）：应记录审计、重置计数、不 wake 误报
- boot_id 不变 dry_run：行为与第一批一致 silent
- 失败计数审计：重置前后记录完整
- 验收：dry_run 通过、真实队列零变化、无真实消息、审计文件格式正确

## 七、备份与回滚
- 改前备份当前 hook 脚本至 backup/hook-YYYYMMDD-HHMM.sh
- 回滚：恢复备份全文 + dry_run + enable；boot-audit.jsonl 保留不删（审计证据）
