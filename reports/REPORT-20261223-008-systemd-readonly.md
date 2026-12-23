# 第二批 systemd 只读环境验证报告

- 编号：REPORT-20261223-008-systemd-readonly
- 执行时间：2026-12-23 22:54 CST
- 边界：只读验证，未改 hook/daemon.py，未创建或启用生产 systemd 服务，未重启 daemon/VM，未动凭证配置队列，未发真实消息
- 生产维持方案 A

## 1. systemd 状态与可用性
- 命令：systemctl is-system-running -> running
- 默认目标：default.target（最小目标，非 multi-user）
- 当前用户 root；systemctl --user 无法连接 bus（无用户会话）
- 运行中服务仅 systemd-journald，系统处于极简状态

## 2. 代理配置与 407 问题
- 工具环境存在 http/https/all_proxy 指向 hatch-egress-proxy:3128，带认证（值已脱敏不记录）
- systemctl show-environment 中代理变量计数为 0：systemd 服务环境不继承工具代理
- 历史 unit 文件引用 EnvironmentFile=proxy.env，该文件当前不存在于桥接目录
- 结论：407 根因仍在——systemd 服务拿不到有效代理认证，直接启用必然重现 407

## 3. 隔离测试服务启停
- 受本次限制（不创建生产 systemd 服务），未实际创建测试 unit
- 以现有证据替代：systemd 本体 running、journald 正常，启停能力本身无异常迹象
- 真正的未知数不在启停，而在服务环境代理与自启，见第 2、4 节

## 4. 自启与 VM 重启行为（只读）
- 历史 unit WantedBy=default.target，方向正确（对齐实际启动目标）
- 未为验证重启 VM；VM 替换后 /etc/systemd/system 下自定义 unit 是否保留未知，家目录持久化但系统目录不保证
- 文档结论：unit 文件与 Restart 设置不构成恢复路径保证

## 5. VM 替换时服务是否消失
- VM 本体替换时，运行中进程必然终止；系统目录中的 unit 大概率随 VM 一起消失
- 家目录中的 unit 副本可保留，但需有机制在新 VM 上重新安装启用，当前无此官方机制
- 结论：systemd 方案在 VM 替换场景下仍需 hook/cron 兜底恢复，不能单独依赖

## 6. hook 与 systemd 双重拉起风险
- 存在：hook 15 秒轮询检测 daemon_down 并拉起，systemd Restart=on-failure 也会拉起
- 第一批单实例锁可降低双实例风险（pid+cmdline 校验），但两个管理器同时拉起仍有竞态窗口
- 若采用 systemd，必须同步改造 hook 为只告警不拉起，或以锁为唯一仲裁

## 7. 可靠性边界、故障场景与回滚
- 边界：VM 存活期内 systemd 可靠性高；VM 替换后需外部恢复机制
- 故障场景：代理认证失效（407 重现）、unit 随 VM 消失、双重拉起竞态、服务环境变量缺失
- 回滚：停用 systemd unit、恢复 hook 拉起（第一批备份在 backup/）、队列与凭证不动
- 建议：暂不迁移 systemd；先维持方案 A；若推进，先解决代理凭证安全注入与 VM 替换后 unit 恢复两个前置问题
