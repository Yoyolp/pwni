#!/usr/bin/env python3
"""
PWNI - libc 处理工具

用于解析、下载和修复 libc 依赖的命令行工具
"""

import argparse
import log
from libcmanager import LibcManager
from templates import TemplatesManager


def parse_arguments() -> argparse.Namespace:
    """
    解析命令行参数

    Returns:
        解析后的参数命名空间
    """
    parser = argparse.ArgumentParser(
        description="PWNI - libc 处理工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 解析 libc 版本
  %(prog)s parse -l ./libc.so.6

  # 下载对应版本的 libc
  %(prog)s download -l ./libc.so.6

  # 自动修复二进制文件
  %(prog)s fix -l ./libc.so.6 -b ./vuln
  %(prog)s fix -l ./libc.so.6 -b ./vuln -o ./out

  # 生成解题模板
  %(prog)s tpl -t "file=./fileA,host=127.0.0.1,port=1234"
  %(prog)s tpl -t "file=./fileA,host=127.0.0.1,port=1234" -o ./custom_exp.py
        """
    )

    # 全局参数
    parser.add_argument(
        '--cache-dir',
        help='缓存目录 (可选，默认 ~/.cache/pwni-cache)'
    )

    # 创建子解析器
    subparsers = parser.add_subparsers(
        dest='command',
        required=True,
        help='子命令'
    )

    # ========== parse 命令 ==========
    parser_parse = subparsers.add_parser(
        'parse',
        help='解析 libc 版本',
        description='解析 libc.so.6 文件，获取发行版、版本号、架构等信息'
    )
    parser_parse.add_argument(
        '-l', '--libc',
        required=True,
        help='libc.so.6 文件路径'
    )

    # ========== download 命令 ==========
    parser_download = subparsers.add_parser(
        'download',
        help='下载对应版本的 libc',
        description='根据 libc 版本信息，从镜像源下载对应的 libc 和 ld'
    )
    parser_download.add_argument(
        '-l', '--libc',
        required=True,
        help='libc.so.6 文件路径'
    )
    parser_download.add_argument(
        '-f', '--force',
        action='store_true',
        help='强制重新下载，忽略缓存'
    )

    # ========== fix 命令 ==========
    parser_fix = subparsers.add_parser(
        'fix',
        help='自动修复二进制文件',
        description='自动识别 libc 版本，下载并修补二进制文件'
    )
    parser_fix.add_argument(
        '-l', '--libc',
        required=True,
        help='libc.so.6 文件路径'
    )
    parser_fix.add_argument(
        '-b', '--binary',
        required=True,
        help='需要修补的二进制文件路径'
    )
    parser_fix.add_argument(
        '-o', '--output',
        help='输出目录 (可选，默认与二进制文件同目录)'
    )
    parser_fix.add_argument(
        '--no-rpath',
        action='store_true',
        help='不使用 RPATH 方式修补（使用传统方法）'
    )

    # ========== tpl 命令 ==========
    parser_tpl = subparsers.add_parser(
        'tpl',
        help='生成解题模板',
        description='根据参数生成 pwntools 解题模板脚本'
    )
    parser_tpl.add_argument(
        '-t', '--template',
        required=True,
        help='模板参数字符串，格式: "key1=value1,key2=value2"'
    )
    parser_tpl.add_argument(
        '-o', '--output',
        default='./exp.py',
        help='输出文件路径 (默认: ./exp.py)'
    )

    return parser.parse_args()


def handle_parse_command(libc_path: str, cache_dir: str = None) -> None:
    """
    处理 parse 命令：解析 libc 版本信息

    Args:
        libc_path: libc 文件路径
        cache_dir: 缓存目录
    """
    try:
        manager = LibcManager(cache_dir=cache_dir)
        info = manager.parse_libc_version(libc_path)

        log.info("=" * 50)
        log.info(f"发行版: {info.distro}")
        log.info(f"版本号: {info.version}")
        log.info(f"架构: {info.arch}")
        log.info(f"包名: {info.package}")
        log.info("=" * 50)

    except FileNotFoundError:
        log.error(f"文件不存在: {libc_path}")
    except subprocess.CalledProcessError:
        log.error(f"无法读取文件: {libc_path}")
    except Exception as e:
        log.error(f"解析失败: {e}")


def handle_download_command(libc_path: str, force: bool = False,
                            cache_dir: str = None) -> None:
    """
    处理 download 命令：下载对应版本的 libc

    Args:
        libc_path: libc 文件路径
        force: 是否强制重新下载
        cache_dir: 缓存目录
    """
    try:
        manager = LibcManager(cache_dir=cache_dir)
        info = manager.parse_libc_version(libc_path)

        log.info(f"开始下载 libc: {info.distro} {info.version} ({info.arch})")
        result_dir = manager.download_libc(info, force=force)

        if result_dir:
            log.success(f"下载完成，文件保存在: {result_dir}")
            # 显示文件列表
            log.info(f"文件列表:")
            for file in result_dir.iterdir():
                log.info(f"  - {file.name}")
        else:
            log.error("下载失败")

    except FileNotFoundError:
        log.error(f"文件不存在: {libc_path}")
    except Exception as e:
        log.error(f"下载过程中发生错误: {e}")


def handle_fix_command(libc_path: str, binary_path: str,
                       output_dir: str = None, use_rpath: bool = True,
                       cache_dir: str = None) -> None:
    """
    处理 fix 命令：自动修复二进制文件

    Args:
        libc_path: libc 文件路径
        binary_path: 需要修补的二进制文件路径
        output_dir: 输出目录（可选）
        use_rpath: 是否使用 RPATH(=True)
        cache_dir: 缓存目录
    """
    try:
        manager = LibcManager(cache_dir=cache_dir)

        # 检查二进制文件是否存在
        if not Path(binary_path).exists():
            log.error(f"二进制文件不存在: {binary_path}")
            return

        # 检查 patchelf 是否安装
        if not shutil.which('patchelf'):
            log.error("patchelf 未安装，请先安装: sudo apt install patchelf")
            return

        log.info(f"开始修复二进制文件: {binary_path}")
        log.info(f"使用 RPATH 模式: {use_rpath}")

        success = manager.auto_fix(binary_path, libc_path, output_dir)

        if success:
            patched_path = Path(binary_path).parent / f"{Path(binary_path).name}_patched"
            log.success("=" * 50)
            log.success("自动修复完成!")
            log.success(f"修补后的文件: {patched_path}")
            log.success("=" * 50)

            # 验证修补结果
            try:
                result = subprocess.run(
                    ['ldd', str(patched_path)],
                    capture_output=True,
                    text=True
                )
                log.info("依赖检查:")
                for line in result.stdout.split('\n')[:3]:
                    if line.strip():
                        log.info(f"  {line}")
            except Exception:
                pass
        else:
            log.error("自动修复失败")

    except FileNotFoundError as e:
        log.error(f"文件不存在: {e}")
    except Exception as e:
        log.error(f"修复过程中发生错误: {e}")


def handle_tpl_command(tpl_str: str, output_path: str = './exp.py') -> None:
    """
    处理 tpl 命令：生成解题模板

    Args:
        tpl_str: 模板参数字符串
        output_path: 输出文件路径
    """
    try:
        tpl_manager = TemplatesManager()

        # 解析参数字符串
        log.info(f"解析参数: {tpl_str}")
        kwargs = tpl_manager.command_arg_parser(tpl_str)

        # 显示解析结果
        log.info("解析结果:")
        for key, value in kwargs.items():
            log.info(f"  {key} = {value} ({type(value).__name__})")

        # 生成模板
        tpl_manager.create_template(output_path, kwargs)

        # 验证文件是否生成成功
        output_file = Path(output_path)
        if output_file.exists():
            log.success(f"模板已生成: {output_file.absolute()}")
            log.info(f"文件大小: {output_file.stat().st_size} 字节")
        else:
            log.error("模板生成失败")

    except ValueError as e:
        log.error(f"参数解析错误: {e}")
        log.info("参数格式示例: key1=value1,key2=value2,key3=123")
    except Exception as e:
        log.error(f"模板生成失败: {e}")


def main() -> None:
    """主函数：命令行入口"""
    args = parse_arguments()

    # 根据命令分发处理
    if args.command == 'parse':
        handle_parse_command(args.libc, args.cache_dir)

    elif args.command == 'download':
        handle_download_command(args.libc, args.force, args.cache_dir)

    elif args.command == 'fix':
        handle_fix_command(
            args.libc,
            args.binary,
            args.output,
            use_rpath=not args.no_rpath,
            cache_dir=args.cache_dir
        )

    elif args.command == 'tpl':
        handle_tpl_command(args.template, args.output)

    else:
        log.error(f"未知命令: {args.command}")


if __name__ == "__main__":
    # 导入需要的模块（在函数内部导入避免循环依赖）
    import shutil
    import subprocess
    from pathlib import Path

    main()