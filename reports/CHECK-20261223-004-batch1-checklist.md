# 第一批实施前核对清单

- 编号：CHECK-20261223-004-batch1
- 状态：实施前核对，未获生产修改批准；未改 hook、未重启 daemon、未动凭证、未发测试消息、未触碰真实队列

## 1. 准备修改的文件与影响范围
| 文件 | 修改内容 | 影响范围 |
|---|---|---|
| hook 脚本 wechat-bridge-inbox.sh | 增加健康检查、单实例锁校验、失败冷却、告警阈值 | 仅 hook 轮询判断逻辑，不改消息处理 |
| workspace/wechat-bridge/state/send-status.jsonl | 新增文件，记录消息状态机 | 新增文件，不影响现有队列 |
| workspace/wechat-bridge/state/daemon.lock | 新增锁文件 | 新增文件，daemon 本体不改 |
| workspace/wechat-bridge/backup/ | 新增备份目录存旧 hook 脚本 | 无影响 |
- 不修改：daemon.py、config.json、credentials.json、inbox/outbox/done 真实队列

## 2. 单实例锁异常场景测试
- PID 不存在：锁中 pid 已死 -> 判定过期锁，接管并记录日志
- PID 被复用：pid 存活但 cmdline 不含 daemon.py -> 判定过期锁，接管
- 锁文件残留：VM 替换后锁文件在、进程不在 -> 同 PID 不存在处理
- 正常进程持锁：pid 存活且 cmdline 匹配 -> 不拉起新实例、不删锁
- 锁文件损坏（非 JSON）：判定过期，备份损坏文件后接管

## 3. 消息状态机测试
- sending 超时：超 2 分钟无回执 -> 查日志 outbox sent 与 .sent 标记
- 回执丢失但已发送：日志有 sent 记录 -> 改判 sent，不重发
- 日志与 .sent 不一致：任一证据表明已发送 -> 按已发送处理，不重发
- 无法确认是否发送成功：优先避免重复提醒，标记 failed 并告警用户人工确认，绝不自动重发提醒类消息
- expired：提醒类 pending 超 24 小时 -> expired 不补发

## 4. dry_run 测试步骤与通过标准
- 步骤：hooks.dry_run 运行新脚本；检查输出判断；核对 inbox/outbox 文件数前后不变；核对无新微信消息
- 预期：脚本 silent 或按预期 wake 判断，不拉起 daemon、不发送、不改队列
- 通过标准：判断与预期一致、队列零变化、无真实消息发出、状态文件仅写测试目录

## 5. 备份与回滚
- 备份位置：workspace/wechat-bridge/backup/hook-YYYYMMDD-HHMM.sh（改前导出全文）
- 回滚步骤：hooks.update 恢复备份脚本全文 -> dry_run 验证 -> enable
- 回滚验证：hook 轮询恢复原节奏、inbox 新消息能正常 wake、定时提醒 .sent 机制不受影响
- 凭证与队列全程不动，回滚不涉及

## 6. 第一批完成后证据清单
- 修改前后 hook 脚本 diff
- dry_run 与异常场景测试日志
- send-status.jsonl 样例（脱敏）
- 异常处理结果逐项对照本清单第 2、3 节
- GitHub 提交记录
