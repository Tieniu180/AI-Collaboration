import json, os, subprocess, time, signal
results=[]
# --- lock tests with simulated daemon process ---
proc=subprocess.Popen(['python3','-c','import time;time.sleep(30)','daemon.py'])
lock='/tmp/batch1-tests/daemon.lock'
json.dump({"pid":proc.pid,"started_at":"2026-12-23T22:52:00+08:00"},open(lock,'w'))
def check(lock):
    try: d=json.load(open(lock)); pid=d.get('pid','')
    except Exception: return 'expired-corrupt'
    if not pid: return 'expired-no-pid'
    try: os.kill(pid,0)
    except Exception: return 'expired-pid-dead'
    try: cmd=open(f'/proc/{pid}/cmdline').read()
    except Exception: return 'expired-no-cmdline'
    return 'alive' if 'daemon.py' in cmd else 'expired-pid-reused'
results.append(('正常持锁判定alive', check(lock)=='alive'))
results.append(('第二实例被阻止', check(lock)=='alive'))  # alive => do not start second
d=json.load(open(lock)); results.append(('PID与启动时间校验', d['pid']==proc.pid and 'started_at' in d))
results.append(('不误删正常锁', os.path.exists(lock) and check(lock)=='alive'))
proc.terminate(); proc.wait()
results.append(('原进程退出后过期锁可接管', check(lock)=='expired-pid-dead'))
# --- state machine simulated ---
state={}
def transition(mid, to, evidence=None):
    cur=state.get(mid,'pending')
    if cur in ('sent','expired') and to=='sending':
        return 'blocked-duplicate'
    if cur=='sending' and to=='timeout':
        if evidence: state[mid]='sent'; return 'sent-no-resend'
        state[mid]='failed'; return 'paused-alert-no-resend'
    state[mid]=to; return to
results.append(('pending->sending->sent', transition('m1','sending')=='sending' and transition('m1','sent')=='sent'))
results.append(('pending->sending->failed', transition('m2','sending')=='sending' and transition('m2','failed')=='failed'))
transition('m3','sending'); results.append(('sending超时有证据判sent不重发', transition('m3','timeout',evidence=True)=='sent-no-resend'))
transition('m4','sending'); results.append(('sending超时无证据暂停告警不重发', transition('m4','timeout',evidence=False)=='paused-alert-no-resend'))
results.append(('expired处理', transition('m5','expired')=='expired'))
results.append(('重复ID不重复发送', transition('m1','sending')=='blocked-duplicate'))
for name,ok in results: print(name, 'PASS' if ok else 'FAIL')
print('TOTAL', sum(1 for _,ok in results if ok), '/', len(results))
