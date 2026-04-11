import os
import sys
import struct
import subprocess
import tempfile
import json
import ctypes
from typing import Dict, List, Tuple, Optional
from enum import IntEnum

import log

# 沙箱规则
SYSCALL_TABLE_X86_64 = {
  0: "read", 1: "write", 2: "open", 3: "close", 4: "stat", 5: "fstat",
  6: "lstat", 7: "poll", 8: "lseek", 9: "mmap", 10: "mprotect", 11: "munmap",
  12: "brk", 13: "rt_sigaction", 14: "rt_sigprocmask", 15: "rt_sigreturn",
  16: "ioctl", 17: "pread64", 18: "pwrite64", 19: "readv", 20: "writev",
  21: "access", 22: "pipe", 23: "select", 24: "sched_yield", 25: "mremap",
  26: "msync", 27: "mincore", 28: "madvise", 29: "shmget", 30: "shmat",
  31: "shmctl", 32: "dup", 33: "dup2", 34: "pause", 35: "nanosleep",
  36: "getitimer", 37: "alarm", 38: "setitimer", 39: "getpid", 40: "sendfile",
  41: "socket", 42: "connect", 43: "accept", 44: "sendto", 45: "recvfrom",
  46: "sendmsg", 47: "recvmsg", 48: "shutdown", 49: "bind", 50: "listen",
  51: "getsockname", 52: "getpeername", 53: "socketpair", 54: "setsockopt",
  55: "getsockopt", 56: "clone", 57: "fork", 58: "vfork", 59: "execve",
  60: "exit", 61: "wait4", 62: "kill", 63: "uname", 64: "semget", 65: "semop",
  66: "semctl", 67: "shmdt", 68: "msgget", 69: "msgsnd", 70: "msgrcv",
  71: "msgctl", 72: "fcntl", 73: "flock", 74: "fsync", 75: "fdatasync",
  76: "truncate", 77: "ftruncate", 78: "getdents", 79: "getcwd", 80: "chdir",
  81: "fchdir", 82: "rename", 83: "mkdir", 84: "rmdir", 85: "creat",
  86: "link", 87: "unlink", 88: "symlink", 89: "readlink", 90: "chmod",
  91: "fchmod", 92: "chown", 93: "fchown", 94: "lchown", 95: "umask",
  96: "gettimeofday", 97: "getrlimit", 98: "getrusage", 99: "sysinfo",
  100: "times", 101: "ptrace", 102: "getuid", 103: "syslog", 104: "getgid",
  105: "setuid", 106: "setgid", 107: "geteuid", 108: "getegid", 109: "setpgid",
  110: "getppid", 111: "getpgrp", 112: "setsid", 113: "setreuid", 114: "setregid",
  115: "getgroups", 116: "setgroups", 117: "setresuid", 118: "getresuid",
  119: "setresgid", 120: "getresgid", 121: "getpgid", 122: "setfsuid",
  123: "setfsgid", 124: "getsid", 125: "capget", 126: "capset", 127: "rt_sigpending",
  128: "rt_sigtimedwait", 129: "rt_sigqueueinfo", 130: "rt_sigsuspend", 131: "sigaltstack",
  132: "utime", 133: "mknod", 134: "uselib", 135: "personality", 136: "ustat",
  137: "statfs", 138: "fstatfs", 139: "sysfs", 140: "getpriority", 141: "setpriority",
  142: "sched_setparam", 143: "sched_getparam", 144: "sched_setscheduler",
  145: "sched_getscheduler", 146: "sched_get_priority_max", 147: "sched_get_priority_min",
  148: "sched_rr_get_interval", 149: "mlock", 150: "munlock", 151: "mlockall",
  152: "munlockall", 153: "vhangup", 154: "modify_ldt", 155: "pivot_root",
  156: "_sysctl", 157: "prctl", 158: "arch_prctl", 159: "adjtimex",
  160: "setrlimit", 161: "chroot", 162: "sync", 163: "acct", 164: "settimeofday",
  165: "mount", 166: "umount2", 167: "swapon", 168: "swapoff", 169: "reboot",
  170: "sethostname", 171: "setdomainname", 172: "iopl", 173: "ioperm",
  174: "create_module", 175: "init_module", 176: "delete_module", 177: "get_kernel_syms",
  178: "query_module", 179: "quotactl", 180: "nfsservctl", 181: "getpmsg",
  182: "putpmsg", 183: "afs_syscall", 184: "tuxcall", 185: "security",
  186: "gettid", 187: "readahead", 188: "setxattr", 189: "lsetxattr",
  190: "fsetxattr", 191: "getxattr", 192: "lgetxattr", 193: "fgetxattr",
  194: "listxattr", 195: "llistxattr", 196: "flistxattr", 197: "removexattr",
  198: "lremovexattr", 199: "fremovexattr", 200: "tkill", 201: "time",
  202: "futex", 203: "sched_setaffinity", 204: "sched_getaffinity",
  205: "set_thread_area", 206: "io_setup", 207: "io_destroy", 208: "io_getevents",
  209: "io_submit", 210: "io_cancel", 211: "get_thread_area", 212: "lookup_dcookie",
  213: "epoll_create", 214: "epoll_ctl_old", 215: "epoll_wait_old", 216: "remap_file_pages",
  217: "getdents64", 218: "set_tid_address", 219: "restart_syscall", 220: "semtimedop",
  221: "fadvise64", 222: "timer_create", 223: "timer_settime", 224: "timer_gettime",
  225: "timer_getoverrun", 226: "timer_delete", 227: "clock_settime", 228: "clock_gettime",
  229: "clock_getres", 230: "clock_nanosleep", 231: "exit_group", 232: "epoll_wait",
  233: "epoll_ctl", 234: "tgkill", 235: "utimes", 236: "vserver", 237: "mbind",
  238: "set_mempolicy", 239: "get_mempolicy", 240: "mq_open", 241: "mq_unlink",
  242: "mq_timedsend", 243: "mq_timedreceive", 244: "mq_notify", 245: "mq_getsetattr",
  246: "kexec_load", 247: "waitid", 248: "add_key", 249: "request_key", 250: "keyctl",
  251: "ioprio_set", 252: "ioprio_get", 253: "inotify_init", 254: "inotify_add_watch",
  255: "inotify_rm_watch", 256: "migrate_pages", 257: "openat", 258: "mkdirat",
  259: "mknodat", 260: "fchownat", 261: "futimesat", 262: "newfstatat", 263: "unlinkat",
  264: "renameat", 265: "linkat", 266: "symlinkat", 267: "readlinkat", 268: "fchmodat",
  269: "faccessat", 270: "pselect6", 271: "ppoll", 272: "unshare", 273: "set_robust_list",
  274: "get_robust_list", 275: "splice", 276: "tee", 277: "sync_file_range",
  278: "vmsplice", 279: "move_pages", 280: "utimensat", 281: "epoll_pwait",
  282: "signalfd", 283: "timerfd_create", 284: "eventfd", 285: "fallocate",
  286: "timerfd_settime", 287: "timerfd_gettime", 288: "accept4", 289: "signalfd4",
  290: "eventfd2", 291: "epoll_create1", 292: "dup3", 293: "pipe2", 294: "inotify_init1",
  295: "preadv", 296: "pwritev", 297: "rt_tgsigqueueinfo", 298: "perf_event_open",
  299: "recvmmsg", 300: "fanotify_init", 301: "fanotify_mark", 302: "prlimit64",
  303: "name_to_handle_at", 304: "open_by_handle_at", 305: "clock_adjtime",
  306: "syncfs", 307: "sendmmsg", 308: "setns", 309: "getcpu", 310: "process_vm_readv",
  311: "process_vm_writev", 312: "kcmp", 313: "finit_module", 314: "sched_setattr",
  315: "sched_getattr", 316: "renameat2", 317: "seccomp", 318: "getrandom",
  319: "memfd_create", 320: "kexec_file_load", 321: "bpf", 322: "execveat",
  323: "userfaultfd", 324: "membarrier", 325: "mlock2", 326: "copy_file_range",
  327: "preadv2", 328: "pwritev2", 329: "pkey_mprotect", 330: "pkey_alloc",
  331: "pkey_free", 332: "statx", 333: "io_pgetevents", 334: "rseq",

}

class BPFAction:
  """BPF 动作码"""
  SECCOMP_RET_KILL = 0x00000000
  SECCOMP_RET_KILL_PROCESS = 0x80000000
  SECCOMP_RET_KILL_THREAD = 0x00000000
  SECCOMP_RET_TRAP = 0x00030000
  SECCOMP_RET_ERRNO = 0x00050000
  SECCOMP_RET_TRACE = 0x7ff00000
  SECCOMP_RET_LOG = 0x7ffc0000
  SECCOMP_RET_ALLOW = 0x7fff0000

class SeccompFilter:
  """解析 seccomp 过滤器"""
  
  def __init__(self, bpfBytes: bytes):
    self.bpfBytes = bpfBytes
    self.instruction = []
    self.rules = []
    self._parse()
  
  def _parse(self):
    """解析 BPF 字节码"""
    
    for i in range(0, len(self.bpfBytes), 8):
      if i + 8 > len(self.bpfBytes):
        break
      
      code = struct.unpack("<H", self.bpfBytes[i: i + 2])[0]
      jt = struct.unpack("<B", self.bpfBytes[i + 2: i + 3])[0]
      jf = struct.unpack("<B", self.bpfBytes[i + 3: i + 4])[0]
      k  = struct.unpack("<I", self.bpfBytes[i + 4: i + 8])[0]

      self.instruction.append({
        "code": hex(code),
        "jt": jt,
        "jf": jf,
        "k": k,
        "raw": self.bpfBytes[i: i + 8]
      })

    self._analyzeRules()
  
  def _analyzeRules(self):
    """
      分析过滤规则
    """
    
    # 简化分析: 查找系统调用过滤模式
    for i, insn in enumerate(self.instruction):
      # 常见的系统调用过滤模式

      if insn["code"] == '0x15': # jeq
        syscallNum = insn['k']
        action = None

        for j in range(i + 1, min(i + 10, len(self.instruction))):
          if self.instruction[j]["code"] == "0x6":
            action = self._decodeAction(self.instruction[j]["k"])
            break
        
        if action:
          syscallName = SYSCALL_TABLE_X86_64.get(syscallNum, f"syscall_{syscallNum}")
          self.rules.append({
            "syscall": syscallName,
            "number": syscallNum,
            "action": action,
            "description": self._describeAction(action)
          })
    
    # TODO:
    # 额外分析：查找白名单/黑名单模式
    self._analyzeWhitelistBlacklist()
  
  def _analyzeWhitelistBlacklist(self):
    """分析是白名单模式还是黑名单模式"""
    
    allowCnt = sum(1 for r in self.rules if r["action"] == "ALLOW")
    deniedCnt = sum(1 for r in self.rules if r["action"] in ["KILL", "KILL_PROCESS", "TRAP"])

    if allowCnt > 0 and deniedCnt == 0:
      self.filterType = "黑名单模式(默认允许，只阻止特定调用"
    elif deniedCnt > 0 and allowCnt == 0:
      self.filterType = "白名单模式（默认拒绝，只允许特定调用）"
    else:
      self.filterType = "混合模式"

  @staticmethod
  def _decodeAction(actionCode: int) -> str:
    """解码 BPF 动作"""
    actions = {
      0x00000000: "KILL",
      0x80000000: "KILL_PROCESS",
      0x00030000: "TRAP",
      0x00050000: "ERRNO",
      0x7ff00000: "TRACE",
      0x7ffc0000: "LOG",
      0x7fff0000: "ALLOW"
    }
    return actions.get(actionCode, f"UNKNOWN(0x{actionCode:08x})")

  @staticmethod
  def _describeAction(action: str) -> str:
    """描述动作的含义"""
    descriptions = {
      "KILL": "立即终止进程",
      "KILL_PROCESS": "终止整个进程",
      "TRAP": "触发 SIGSYS 信号",
      "ERRNO": "返回错误码",
      "TRACE": "通知 ptrace 跟踪器",
      "LOG": "记录日志后继续",
      "ALLOW": "允许系统调用"
    }
    
    return descriptions.get(action, "未知动作")

  def getSummary(self) -> Dict:
    """获取规则摘要"""
    
    allowed = [ r for r in self.rules if r["action"] == "ALLOW" ]
    denied = [ r for r in self.rules if r["action"] in [ "KILL", "KILL_PROCESS", "TRAP" ]]

    return {
      "total_rules": len(self.rules),
      "allowed_calls": len(allowed),
      "denied_calls": len(denied),
      "allowed_list": [ r["syscall"] for r in allowed ],
      "denied_list": [ r["syscall"] for r in denied ]
    }
  
  @staticmethod
  def extractBPFFfromProcess(pid: int) -> Optional[bytes]:
    """从运行中的进程提取 BPF 字节码"""
    
    try:
      # ptrace 获取过滤器 需要 root 权限
      
      libc = ctypes.CDLL("libc.so.6")

      PTRACE_SECCOMP_GET_FILTER = 0x420C

      # 获取过滤器大小
      size = libc.ptrace(PTRACE_SECCOMP_GET_FILTER, pid, 0, 0)
      if size <= 0:
        return None
    
      buf = ctypes.create_string_buffer(size)

      ret = libc.ptrace(PTRACE_SECCOMP_GET_FILTER, pid, 0, ctypes.addressof(buf))
      if ret < 0:
        return None
    
      return buf.raw[:size]
    except Exception as e:
      log.error(f"提取BPF 失败: {e}")

  @staticmethod
  def extractBPFFromBinary(binaryPath: str) -> Optional[bytes]:
    """ 从二进制文件中提取 BPF 字节码（通过动态执行） """ 
    try:
      # gdb
      gdbScript = """
      file {binaryPath}
      catch syscall seccomp
      run
      print $rax
      quit
      """
    
      res = subprocess.run(
        ['gdb', '-batch', '-x', '/dev/stdin'],
        input = gdbScript,
        capture_output = True,
        text = True,
        timeout = 5
      )
      # 解析输出 .., TODO:
      return None

    except:
      return None

  @classmethod
  def analyzeBinary(cls, binaryPath: str) -> Dict:
    """分析二进制文件的 seccomp 使用情况"""
    
    result = {
      "binary": binaryPath,
      "exist": os.path.exists(binaryPath),
      "seccomp_detected": False,
      "methods": {},
    }

    if not result["exist"]:
      return result
    
    # 静态分析
    staticResult = { "seccomp_symbols": [], "libseccomp": False }
    try:
      nmOutput = subprocess.run(
        [ "nm", "-D", binaryPath ],
        capture_output = True,
        text = True
      ).stdout
      
      for sym in [ "seccomp_init", "seccomp_load", "seccomp_rule_add" ]:
        if sym in nmOutput:
          staticResult["seccomp_symbols"].append(sym)
        
      lddOutput = subprocess.run(
        [ "ldd", binaryPath ],
        capture_output = True,
        text = True
      ).stdout
      
      if "libseccomp" in lddOutput:
        staticResult["libseccomp"] = True
      
    except:
      pass
    
    # 动态分析
    try:
      straceResult = cls.analyzeByStrace(binaryPath) # TODO
      result["methods"]["strace"] = straceResult
    except:
      pass
  
  @staticmethod
  def analyzeByStrace(binaryPath: str, timeout: int = 3) -> Dict:
    """使用 strace 分析"""
    result = {
      'has_seccomp': False,
      'seccomp_syscall': False,
      'blocked_calls': [],
      'prctl_seccomp': False
    }
  
    try:
      # 检查 seccomp 系统调用
      cmd = ['strace', '-e', 'trace=seccomp,prctl', binaryPath]
      proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
      
      if 'seccomp(' in proc.stderr:
        result['has_seccomp'] = True
        result['seccomp_syscall'] = True
      if 'prctl(PR_SET_SECCOMP' in proc.stderr:
        result['has_seccomp'] = True
        result['prctl_seccomp'] = True
      
      # 检查被阻止的调用
      cmd_full = ['strace', binaryPath]
      proc_full = subprocess.run(cmd_full, capture_output=True, text=True, timeout=timeout)
      
      import re
      for line in proc_full.stderr.split('\n'):
        if 'Operation not permitted' in line or 'Bad system call' in line:
          match = re.search(r'(\w+)\(', line)
          if match:
            result['blocked_calls'].append(match.group(1))
            result['has_seccomp'] = True
            
    except subprocess.TimeoutExpired:
      result['timeout'] = True
    except Exception as e:
      result['error'] = str(e)
    
    return result

def main():
  """主函数""" 
  if len(sys.argv) < 2:
    print("用法: python3 seccomp_filter.py <二进制文件路径>")
    print("      python3 seccomp_filter.py --pid <PID>")
    sys.exit(1)

  if sys.argv[1] == '--pid':
    if len(sys.argv) < 3:
      print("请提供 PID")
      sys.exit(1)

    pid = int(sys.argv[2])
    bpf_bytes = SeccompFilter.extractBPFFromProcess(pid)
    
    if bpf_bytes:
      filter_obj = SeccompFilter(bpf_bytes)
      summary = filter_obj.getSummary()
      print(json.dumps(summary, indent=2, ensure_ascii=False))
      
      if filter_obj.rules:
        print("\n详细规则:")
        for rule in filter_obj.rules:
          print(f"  {rule['syscall']:20s} -> {rule['action']:15s} ({rule['description']})")
    else:
      # 回退到 /proc 检查
      try:
        with open(f'/proc/{pid}/status', 'r') as f:
          for line in f:
            if line.startswith('Seccomp:'):
              mode = int(line.split()[1])
              if mode == 1:
                print("严格模式 seccomp (SECCOMP_MODE_STRICT)")
              elif mode == 2:
                print("过滤模式 seccomp (SECCOMP_MODE_FILTER)")
              else:
                print("未启用 seccomp")
              break
      except Exception as e:
        print(f"无法读取进程状态: {e}")
  
  else:
    binary = sys.argv[1]
    result = SeccompFilter.analyzeBinary(binary)
    
    print(json.dumps(result, indent=2, ensure_ascii=False))
    
    if result['seccomp_detected']:
      print("\n⚠️  检测到 seccomp 使用")
    else:
      print("\n✅ 未检测到 seccomp 使用")     

if __name__ == "__main__":
  main()
    

