import log
from libcmanager import LibcManager

def main():
  # 命令行入口
  import argparse

  parser = argparse.ArgumentParser(description = "PWNI - libc 处理")
  parser.add_argument("command", 
    choices = [ 'parse', 'download', 'fix' ],
    help = '命令: parse(解析版本), download(下载libc), fix(自动修复)'
  )
  parser.add_argument('-l', '--libc', required=True, help='libc.so.6 文件路径')
  parser.add_argument('-b', '--binary', help='需要修补的二进制文件路径')
  parser.add_argument('-o', '--output', help='输出目录')
  parser.add_argument('--cache-dir', help='缓存目录')
  
  args = parser.parse_args()

  manager = LibcManager(cacheDir = args.cache_dir)
  
  if args.command == 'parse':
    # 解析版本
    info = manager.parseLibcVersion(args.libc)
    log.info(f"发行版: {info.distro}")
    log.info(f"版本号: {info.version}")
    log.info(f"架构: {info.arch}")
    log.info(f"包名: {info.package}")

  elif args.command == 'download':
    # 下载 libc
    info = manager.parseLibcVersion(args.libc)
    cacheDir = manager.downloadLibc(info)
    if cacheDir:
      log.success(f" 下载完成，文件保存在: {cacheDir}")
      
  elif args.command == 'fix':
    # 自动修复
    if not args.binary:
      log.error(" fix 命令需要指定 -b/--binary 参数")
      return

    success = manager.autoFix(args.binary, args.libc, args.output)
    if success:
      log.success("[+] 自动修复完成!")
    else:
      log.error("[-] 自动修复失败")

if __name__ == "__main__":
  main()
