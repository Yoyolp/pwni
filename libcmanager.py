import re
import subprocess
import os
import shutil
import json
from pathlib import Path
import tempfile
from typing import Dict, Optional, Tuple
from dataclasses import dataclass

import urllib.request
from urllib.error import URLError

import log


@dataclass
class LibcInfo:
    """libc 信息数据类"""
    distro: str
    version: str
    arch: str
    package: str


class LibcManager:
    """libc 管理器类"""

    def __init__(self, glibc_all_in_one_path: Optional[str] = None,
                 cache_dir: Optional[str] = None):
        """
        初始化 Libc 管理器

        Args:
            glibc_all_in_one_path: glibc-all-in-one 的路径（可选）
            cache_dir: 缓存目录（默认 ~/.cache/pwni-cache)
        """
        self.glibc_path = Path(glibc_all_in_one_path) if glibc_all_in_one_path else None

        # 设置缓存目录
        if cache_dir:
            self.cache_dir = Path(cache_dir)
        else:
            self.cache_dir = Path.home() / ".cache" / "pwni-cache"

        self.cache_dir.mkdir(parents=True, exist_ok=True)

        # 元数据文件
        self.metadata_file = self.cache_dir / "metadata.json"
        self.metadata = self.load_metadata()

        # 镜像源配置
        self.mirrors = {
            'ubuntu': 'http://archive.ubuntu.com/ubuntu/',
            'ubuntu-tuna': 'https://mirrors.tuna.tsinghua.edu.cn/ubuntu/',
            'ubuntu-ustc': 'https://mirrors.ustc.edu.cn/ubuntu/',
        }

    def load_metadata(self) -> Dict:
        """加载元数据缓存"""
        if self.metadata_file.exists():
            with open(self.metadata_file, 'r') as f:
                return json.load(f)

        return {}

    def save_metadata(self) -> None:
        """保存元数据"""
        with open(self.metadata_file, 'w') as f:
            json.dump(self.metadata, f, indent=2)

    @staticmethod
    def parse_libc_version(libc_path: str) -> LibcInfo:
        """
        解析 libc 文件获取发行版信息

        Args:
            libc_path: libc 文件路径

        Returns:
            LibcInfo 对象

        Raises:
            ValueError: 无法识别 libc 版本时抛出
        """
        output = subprocess.check_output(['strings', libc_path]).decode()

        # 匹配 ubuntu 格式
        match_version = re.search(r'(\d+\.\d+-\d+ubuntu[\d.]+)', output)
        if match_version:
            version = match_version.group(1)
            arch = 'amd64' if 'x86-64' in output else 'i386'

            return LibcInfo(
                distro='ubuntu',
                version=version,
                arch=arch,
                package='libc6' if arch == 'amd64' else 'libc6-i386'
            )
        raise ValueError(f"无法识别 libc 版本: {libc_path}")

    def get_deb_url(self, info: LibcInfo, mirror: str = 'ubuntu-tuna') -> Optional[str]:
        """
        获取 .deb 包的下载地址

        Args:
            info: libc 信息
            mirror: 镜像源名称

        Returns:
            .deb 包下载 URL，失败返回 None
        """
        if 'ubuntu' in info.version:
            base_url = self.mirrors.get(mirror, self.mirrors['ubuntu'])
            base_version = re.sub(r'\.\d+$', '', info.version)

            deb_name = f"{info.package}_{base_version}_{info.arch}.deb"
            deb_url = f"{base_url}pool/main/g/glibc/{deb_name}"

            return deb_url

        return None

    def download_file(self, url: str, output_path: Path, retry: int = 3) -> bool:
        """
        下载文件

        Args:
            url: 下载 URL
            output_path: 输出路径
            retry: 重试次数

        Returns:
            下载成功返回 True，否则返回 False
        """
        for attempt in range(retry):
            try:
                log.info(f"下载: {url}")
                req = urllib.request.Request(
                    url,
                    headers={'User-Agent': 'Mozilla/5.0'}
                )

                with urllib.request.urlopen(req, timeout=30) as response:
                    with open(output_path, 'wb') as f:
                        shutil.copyfileobj(response, f)

                if output_path.exists() and output_path.stat().st_size > 0:
                    log.success(f"下载成功: {output_path}")
                    return True
            except URLError as e:
                log.error(f"下载失败(尝试 {attempt + 1} / {retry}): {e}")
                if attempt < retry - 1:
                    continue

        return False

    def extract_from_deb(self, deb_path: Path, output_dir: Path) -> Tuple[Optional[Path], Optional[Path]]:
        """
        从 .deb 包中提取 ld 和 libc

        Args:
            deb_path: .deb 文件路径
            output_dir: 输出目录

        Returns:
            (ld_path, libc_path) 元组，失败返回 (None, None)
        """
        extract_dir = tempfile.mkdtemp()

        try:
            # 尝试解压 .deb (ar type)
            subprocess.run(
                ['ar', 'x', str(deb_path)],
                cwd=extract_dir,
                check=True,
                capture_output=True,
            )

            # 解压 data.tar.xz or data.tar.gz or data.tar.zst
            data_file = None
            for f in ['data.tar.xz', 'data.tar.gz', 'data.tar.zst']:
                if Path(extract_dir, f).exists():
                    data_file = Path(extract_dir, f)
                    break

            if not data_file:
                raise Exception("未找到 data.tar.* 文件")

            # 根据文件类型选择解压命令
            if data_file.suffix == '.zst':
                subprocess.run(
                    ['tar', '--zstd', '-xf', str(data_file)],
                    cwd=extract_dir,
                    check=True,
                    capture_output=True
                )
            elif data_file.suffix == '.xz':
                subprocess.run(
                    ['tar', '-xf', str(data_file)],
                    cwd=extract_dir,
                    check=True,
                    capture_output=True
                )
            elif data_file.suffix == '.gz':
                subprocess.run(
                    ['tar', '-xzf', str(data_file)],
                    cwd=extract_dir,
                    check=True,
                    capture_output=True
                )
            else:
                # 其他格式尝试自动检测
                subprocess.run(
                    ['tar', '-xf', str(data_file)],
                    cwd=extract_dir,
                    check=True,
                    capture_output=True
                )

            # 查找 libc.so.6 和 ld 链接器
            libc_path = None
            ld_path = None

            for root, dirs, files in os.walk(extract_dir):
                for file in files:
                    if file == "libc.so.6":
                        libc_path = Path(root) / file
                    elif (file.startswith("ld-linux") or file.startswith("ld-")) and file.endswith(".so"):
                        ld_path = Path(root) / file

            if libc_path and ld_path:
                # 复制到输出目录
                output_dir.mkdir(parents=True, exist_ok=True)

                target_libc = output_dir / "libc.so.6"
                target_ld = output_dir / ld_path.name

                shutil.copy2(libc_path, target_libc)
                shutil.copy2(ld_path, target_ld)

                return target_ld, target_libc
            else:
                raise Exception(f"未找到完整文件: libc = {libc_path}, ld = {ld_path}")

        except subprocess.CalledProcessError as e:
            log.error(f"解压失败: {e}")
            return None, None

        finally:
            shutil.rmtree(extract_dir, ignore_errors=True)

    def download_libc(self, info: LibcInfo, force: bool = False) -> Optional[Path]:
        """
        下载并缓存 libc 和 ld

        Args:
            info: libc 信息
            force: 是否强制重新下载

        Returns:
            缓存目录路径，失败返回 None
        """
        # 生成缓存 key
        cache_key = f"{info.distro}_{info.version}_{info.arch}"
        cache_dir = self.cache_dir / cache_key

        # 检查缓存
        if not force and cache_key in self.metadata:
            cache_info = self.metadata[cache_key]
            if Path(cache_info['dir']).exists():
                log.info(f"使用缓存 {cache_info['dir']}")
                return Path(cache_info['dir'])

        log.info(f"开始下载 libc: {info.distro} {info.version} ({info.arch})")

        for mirror_name in [f"{info.distro}-tuna", f"{info.distro}-ustc", info.distro]:
            try:
                deb_url = self.get_deb_url(info, mirror=mirror_name)

                if not deb_url:
                    continue

                deb_cache = self.cache_dir / f"{cache_key}.deb"
                if self.download_file(deb_url, deb_cache):
                    ld_path, libc_path = self.extract_from_deb(deb_cache, cache_dir)

                    if ld_path and libc_path:
                        self.metadata[cache_key] = {
                            'dir': str(cache_dir),
                            'version': info.version,
                            'arch': info.arch,
                            'ld': str(ld_path),
                            'libc': str(libc_path)
                        }
                        self.save_metadata()

                        log.success(f"下载完成: {cache_dir}")
                        return cache_dir
            except Exception as e:
                log.error(f"镜像 {mirror_name} 失败: {e}")
                continue

        log.error("所有镜像均下载失败")
        return None

    def patch_binary(self, binary_path: str,
                     ld_path: str,
                     libc_path: str,
                     use_rpath: bool = True) -> bool:
        """
        使用 patchelf 修补二进制文件

        Args:
            binary_path: 二进制文件路径
            ld_path: 链接器路径
            libc_path: libc.so.6 路径
            use_rpath: 是否使用 RPATH (True: 使用 RPATH, False: 使用传统方法)

        Returns:
            修补成功返回 True，否则返回 False
        """
        if not shutil.which('patchelf'):
            log.error("patchelf 没有安装")
            return False

        try:
            if use_rpath:
                binary_dir = Path(binary_path).parent
                try:
                    rel_libc_path = os.path.relpath(libc_path, start=binary_dir)
                    rel_ld_path = os.path.relpath(ld_path, start=binary_dir)
                except ValueError:
                    rel_libc_path = libc_path
                    rel_ld_path = ld_path

                libc_dir = str(Path(libc_path).parent)
                subprocess.run(['patchelf', '--set-rpath', libc_dir, binary_path], check=True)
                log.success(f"已设置 RPATH: {libc_dir}")

                subprocess.run(['patchelf', '--set-interpreter', rel_ld_path, binary_path], check=True)
                log.success(f"已设置解释器: {rel_ld_path}")

                log.success("已修改解释器和 lib 依赖")
                return True

            subprocess.run(['patchelf', '--set-interpreter', ld_path, binary_path], check=True)
            subprocess.run(['patchelf', '--replace-needed', 'libc.so.6', libc_path, binary_path], check=True)
            log.success("已修补二进制文件")

            return True
        except subprocess.CalledProcessError as e:
            log.error(f"修补失败: {e}")
            return False

    def auto_fix(self, binary_path: str,
                 libc_path: str,
                 output_dir: Optional[str] = None) -> bool:
        """
        一键自动修复：识别版本 -> 下载 -> 修补

        Args:
            binary_path: 目标二进制文件路径
            libc_path: 提供的 libc.so.6 文件路径
            output_dir: 输出目录（可选）

        Returns:
            修复成功返回 True，否则返回 False
        """
        log.info(f"分析 libc 文件：{libc_path}")
        try:
            info = self.parse_libc_version(libc_path)
            log.success(f"识别到版本: {info.distro} {info.version} ({info.arch})")
        except Exception as e:
            log.error(f"{e}")
            return False

        # 下载对应的 libc
        cache_dir = self.download_libc(info)
        if not cache_dir:
            return False

        # 获取下载文件路径
        cache_key = f"{info.distro}_{info.version}_{info.arch}"
        cache_info = self.metadata[cache_key]
        ld_path = cache_info['ld']
        libc_download = cache_info['libc']

        actual_ld_path = ld_path
        actual_libc_path = libc_download

        if output_dir:
            out_dir = Path(output_dir)
            out_dir.mkdir(parents=True, exist_ok=True)

            target_ld = out_dir / Path(ld_path).name
            target_libc = out_dir / "libc.so.6"

            shutil.copy2(ld_path, target_ld)
            shutil.copy2(libc_download, target_libc)

            actual_ld_path = str(target_ld)
            actual_libc_path = str(target_libc)

            log.success(f"已复制到: {output_dir}")

        # 处理二进制文件
        binary_path_obj = Path(binary_path)
        if not binary_path_obj.exists():
            log.error(f"二进制文件不存在：{binary_path}")
            return False

        binary_dir = binary_path_obj.parent

        # 确定修补后文件名
        patched_path = binary_path_obj.parent / f"{binary_path_obj.name}_patched"

        # 复制并修复
        shutil.copy2(binary_path_obj, patched_path)
        log.info(f"创建 patched 文件: {patched_path}")
        log.info(f"修补二进制文件：{patched_path}")

        # 检查二进制目录下是否存在 libc.so.6，如果没有则创建符号链接
        libc_link = binary_dir / "libc.so.6"
        if not libc_link.exists():
            try:
                rel_libc_path = os.path.relpath(actual_libc_path, start=binary_dir)
                libc_link.symlink_to(rel_libc_path)
                log.success(f"创建符号链接 {libc_link} -> {rel_libc_path}")
            except ValueError:
                libc_link.symlink_to(actual_libc_path)
                log.error(f"创建符号链接: {libc_link} -> {actual_libc_path}")
        else:
            log.info(f"符号链接已存在：{libc_link}")

        # 检查二进制目录下是否存在 ld，如果没有则创建符号链接
        ld_link = binary_dir / Path(ld_path).name
        if not ld_link.exists():
            try:
                rel_ld_path = os.path.relpath(actual_ld_path, start=binary_dir)
                ld_link.symlink_to(rel_ld_path)
                log.success(f"创建符号链接 {ld_link} -> {rel_ld_path}")
            except ValueError:
                ld_link.symlink_to(actual_ld_path)
                log.error(f"创建符号链接: {ld_link} -> {actual_ld_path}")
        else:
            log.info(f"符号链接已存在：{ld_link}")

        # 修补二进制文件
        return self.patch_binary(str(patched_path), actual_ld_path, actual_libc_path, use_rpath=True)