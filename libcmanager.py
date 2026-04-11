import re
import subprocess
import os
import shutil
import json
from pathlib import Path
import tempfile
from typing import Dict, Optional
from dataclasses import dataclass

import urllib.request
from urllib.error import URLError

import log

@dataclass 
class libcInfo:
  distro: str
  version: str
  arch: str
  package: str

class LibcManager:
  
  def __init__(self, glibc_all_in_one_Path: Optional[str] = None, cacheDir: Optional[str] = None):
    """
    初始化 Libc 管理器
    
    Args:
        glibc_all_in_one_path: glibc-all-in-one 的路径（可选）
        cache_dir: 缓存目录（默认 ~/.cache/pwni-cache)
    """
    # TODO:
    self.glibcPath = Path(glibc_all_in_one_Path) if glibc_all_in_one_Path else None

    # 设置缓存目录 
    if cacheDir:
      self.cacheDir = Path(cacheDir)
    else:
      self.cacheDir = Path.home() / ".cache" / "pwni-cache"
    
    self.cacheDir.mkdir(parents = True, exist_ok = True)

    # 元数据文件
    self.metadataFile = self.cacheDir / "metadata.json"
    self.metadata = self.load_metadata()
  
  # 镜像源配置
    self.mirrors = {
      'ubuntu': 'http://archive.ubuntu.com/ubuntu/',
      'ubuntu-tuna': 'https://mirrors.tuna.tsinghua.edu.cn/ubuntu/',
      'ubuntu-ustc': 'https://mirrors.ustc.edu.cn/ubuntu/',
    }
    
  def load_metadata(self) -> Dict:
    """加载元数据缓存"""
    if self.metadataFile.exists():
      with open(self.metadataFile, 'r') as f:
        return json.load(f)
    
    return {}
  
  def save_metadata(self):
    """保存元数据"""
    with open(self.metadataFile, 'w') as f:
      json.dump(self.metadata, f, indent = 2)
    
  @staticmethod
  def parseLibcVersion(libcPtah: str) -> libcInfo:
    """解析 libc 文件 获取发行版信息"""
    
    output = subprocess.check_output(['strings', libcPtah]).decode()

    # 匹配ubuntu格式
    matchVersion = re.search(r'(\d+\.\d+-\d+ubuntu[\d.]+)', output)
    if matchVersion:
      version = matchVersion.group(1)
      arch = 'amd64' if 'x86-64' in output else 'i386'
    
      return libcInfo(
        distro = 'ubuntu', 
        version = version,
        arch = arch,
        package = 'libc6' if arch == 'amd64' else 'libc6-i386'
      )
    raise ValueError(f"无法识别 libc 版本: {libcPtah}")
  
  def getdebUrl(self, info: libcInfo, mirror: str = 'ubuntu-tuna') -> Optional[str]:
    """ 获取 .deb 包的下载地址 """

    # print(f"{info} - {mirror}")

    if  'ubuntu' in info.version:
      # print('[debug]  download getdebUrl') 
      baseUrl = self.mirrors.get(mirror, self.mirrors['ubuntu'])
      baseVersion = re.sub(r'\.\d+$', '', info.version)
      
      debName = f"{info.package}_{baseVersion}_{info.arch}.deb"
      debUrl = f"{baseUrl}pool/main/g/glibc/{debName}"
      # print(debUrl)
      
      return debUrl

    return None
  
  def downloadFile(self, url: str, outputPath: Path, retry: int = 3) -> bool:
    """下载文件"""
    
    for attempt in range(retry):
      try:
        log.info(f"下载: {url}")
        req = urllib.request.Request(url, headers = {'User-Agent': 'Mozilla/5.0'})

        with urllib.request.urlopen(req, timeout = 30) as response:
          with open(outputPath, 'wb') as f:
            shutil.copyfileobj(response, f)

        if outputPath.exists() and outputPath.stat().st_size > 0:
          log.success(f"下载成功: {outputPath}")
          # print(f"[+] 下载成功: {outputPath}")
          return True 
      except URLError as e:
        log.error(f"下载失败(尝试 {attempt + 1} / {retry}): {e}")
        # print(f"[-] 下载失败(尝试 {attempt + 1} / {retry}): {e}")
        if attempt < retry - 1:
          continue
    
    return False

  def extractFromDeb(self, debPath: Path, outputDir: Path) \
                -> tuple[Optional[Path], Optional[Path]]:
    """从 .deb 包种提取 ld 和 libc """
    
    extractDir = tempfile.mkdtemp()
    
    try:
      # 尝试解压 .deb (ar type)
      subprocess.run(
        ['ar', 'x', str(debPath)], 
        cwd = extractDir,
        check = True,
        capture_output = True,
      )
      
      # 解压 data.tar.xz or data.tar.gz 
      for f in ['data.tar.xz', 'data.tar.gz', 'data.tar.zst']:
        if Path(extractDir, f).exists():
          dataFile = Path(extractDir, f)
          break
      
      if not dataFile:
        raise Exception("未找到 data.tar.* 文件")
      
      # 根据文件类型选择解压命令
      if dataFile.suffix == '.zst':
        subprocess.run(
          ['tar', '--zstd', '-xf', str(dataFile)],
          cwd = extractDir,
          check = True,
          capture_output = True
        )
      elif dataFile.suffix == '.xz':
        # xz 压缩
        subprocess.run(
          ['tar', '-xf', str(dataFile)],
          cwd = extractDir,
          check = True,
          capture_output = True
        )
      elif dataFile.suffix == '.gz':
        # xz 压缩
        subprocess.run(
          ['tar', '-xzf', str(dataFile)],
          cwd = extractDir,
          check = True,
          capture_output = True
        )
      else:
        # 其他格式尝试自动检测
        subprocess.run(
          ['tar', '-xf', str(dataFile)],
          cwd = extractDir,
          check = True,
          capture_output = True
        )

      # 查找 libc.so.6 和 ld 链接器 
      libcPath = None
      ldPath = None
      
      for root, dirs, files in os.walk(extractDir):
        for file in files:
          if file == "libc.so.6":
            libcPath = Path(root) / file
          elif file.startswith("ld-linux") or (file.startswith("ld-")) and file.endswith(".so"):
            ldPath = Path(root) / file
      
      if libcPath and ldPath:
        # 复制到输出目录
        
        outputDir.mkdir(parents = True, exist_ok = True)
        
        targetLibc = outputDir / "libc.so.6"
        targetLd = outputDir / ldPath.name

        shutil.copy2(libcPath, targetLibc)
        shutil.copy2(ldPath, targetLd)
        
        return targetLd, targetLibc
      else:
        raise Exception(f"未找到完整文件: libc = {libcPath}, ld = {ldPath}")
    
    except subprocess.CalledProcessError as e:
      log.error(f"解压失败: {e}")
      return None, None

    finally:
      shutil.rmtree(extractDir, ignore_errors = True)
     
  def downloadLibc(self, info: libcInfo, force: bool = False) -> Optional[Path]:
    """下载并缓存 libc 和 ld"""
    
    # 生成缓存 key
    cacheKey = f"{info.distro}_{info.version}_{info.arch}"
    cacheDir = self.cacheDir / cacheKey
    
    # 检查缓存
    if not force and cacheKey in self.metadata:
      cacheInfo = self.metadata[cacheKey]
      if Path(cacheInfo['dir']).exists():
        log.info(f"使用缓存 {cacheInfo['dir']}")

        return Path(cacheInfo['dir'])
      
    log.info(f" 开始下载libc: {info.distro} {info.version} ({info.arch})")
    for mirrorName in [f"{info.distro}-tuna", f"{info.distro}-ustc", info.distro]:
      try:
        debUrl = self.getdebUrl(info, mirror = mirrorName)
        
        if not debUrl:
          continue
        
        debCache = self.cacheDir / f"{cacheKey}.deb"
        if self.downloadFile(debUrl, debCache):
          ldPath, libcPath = self.extractFromDeb(debCache, cacheDir)

          if ldPath and libcPath:
            self.metadata[cacheKey] = {
              'dir': str(cacheDir),
              'version': info.version,
              'arch': info.arch,
              'ld': str(ldPath),
              'libc': str(libcPath)
            }
            self.save_metadata()
            
            log.success(f" 下载完成: {cacheDir}")
            return cacheDir
      except Exception as e:
        log.error(f" 镜像 {mirrorName} 失败: {e}")
        continue
    
    log.error(f" 所有镜像均下载失败")
    return None

  def patchBinary(self, binaryPath: str,
                ldPath: str, 
                libcPath: str, 
                useRpath: bool = True) -> bool:
    """
    使用二进制 修补二进制文件
    Args:
      binaryPath: 二进制文件路径
      ldPath: 链接器路径
      libcPath: libc.so.6 路径
      use_rpath: 是否使用 RPATH(True: 使用 RPATH, False: 使用传统方法）
    """
    # self.parseLibcVersion
    
    if not shutil.which('patchelf'):
      log.error(" patchelf 没有安装")
      return False
    # 使用传统方法
    try:
      if useRpath:
        binaryDir = Path(binaryPath).parent
        try:
          relLibcPath = os.path.relpath(libcPath, start = binaryDir)
          relLdPath = os.path.relpath(ldPath, start = binaryDir)
        except ValueError:
          relLibcPath = libcPath
          relLdPath = ldPath

        libcDir = str(Path(libcPath).parent)
        subprocess.run(['patchelf', '--set-rpath', libcDir, binaryPath], check=True)
        log.success(f"已经设置 RPATH: {libcDir}")

        subprocess.run(['patchelf', '--set-interpreter', relLdPath, binaryPath], check=True)
        log.success(f"已设置解释器: {relLdPath}")

        log.success("已经修改解释器和 lib 依赖")
        return True

      subprocess.run(['patchelf', '--set-interpreter', ldPath, binaryPath], check = True)
      subprocess.run(['patchelf', '--replace-needed', 'libc.so.6', libcPath, binaryPath], check = True)
      log.success(" 已经修补二进制文件")
      
      return True
    except subprocess.CalledProcessError as e:
      log.success(f" 修补失败")
      return False

  def autoFix(self, binaryPath: str,
              libcPath: str, 
              outputDir: Optional[str] = None) -> bool:
    """
     一键自动修复：识别版本 -> 下载 -> 修补
     
     Args:
         binary_path: 目标二进制文件路径
         libc_path: 提供的 libc.so.6 文件路径
         output_dir: 输出目录（可选）
    """
    log.info(f"分析 libc 文件： {libcPath}")
    try:
      info = self.parseLibcVersion(libcPath)
      log.success(f" 识别到版本: {info.distro} {info.version} ({info.arch})")
    except Exception as e:
      log.error(f" {e}")
      return False
    
    # 下载对应的libc
    self.cacheDir = self.downloadLibc(info)
    if not self.cacheDir:
      return False
    
    # 获取下载文件路径
    cacheInfo = self.metadata[f"{info.distro}_{info.version}_{info.arch}"]
    ldPath = cacheInfo['ld']
    libcDownload = cacheInfo['libc']
  
    if outputDir:
      outDir = Path(outputDir)
      outDir.mkdir(parents = True, exist_ok = True)

      targetLd = outDir / Path(ldPath).name
      targetLibc = outDir / "libc.so.6"

      shutil.copy2(ldPath, targetLd)
      shutil.copy2(libcDownload, targetLibc)

      actualLdPath = str(targetLd)
      actualLibcPath = str(targetLibc)

      ldPath = str(targetLd)
      libcDownload = str(targetLibc)

      log.success(f"已经复制: {outputDir}")
    
    # 处理二进制文件
    binaryPathObj = Path(binaryPath)
    if not binaryPathObj.exists():
      log.error(f"二进制文件不存在：{binaryPath}")
      return False
    
    binaryDir = binaryPathObj.parent
 
    # 确定修补后文件名字
    patchedPath = binaryPathObj.parent / f"{binaryPathObj.name}_patched"
    
    # 复制并修复    
    shutil.copy2(binaryPathObj, patchedPath)
    log.info(f"创建 patched 文件: {patchedPath}")
    log.info(f"修补二进制文件：{patchedPath}")
    
    # TODO: 存在严重问题

    # 检查二进制目录下是否存在 libc.so.6, 如果没有则创建符号链接
    libcLink = binaryDir / "libc.so.6"
    if not libcLink.exists():
      try:
        relLibcPath = os.path.realpath(actualLibcPath, start = binaryDir)
        libcLink.symlink_to(actualLibcPath)
        log.success(f"创建符号链接 {libcLink} -> {actualLibcPath}")
      except ValueError:
        libcLink.symlink_to(relLibcPath)
        log.error(f"出现值错误: {libcLink} -> {actualLibcPath}")
    else:
      log.info(f"符号链接已存在：{libcLink} -> {actualLibcPath}")

    # 检查二进制目录下是否存在 ld, 如果没有则创建符号链接
    ldLink = binaryDir / Path(ldPath).name
    if not ldLink.exists():
      try:
        relLdPath = os.path.realpath(actualLdPath, start = binaryDir)
        ldLink.symlink_to(actualLdPath)
        log.success(f"创建符号链接 {ldLink} -> {actualLdPath}")
      except ValueError:
        ldLink.symlink_to(relLdPath)
        log.error(f"创建符号链接: {ldLink} -> {actualLdPath}")
    else:
      log.info(f"符号链接已存在：{ldLink} -> {actualLdPath}")

    # 修补二进制文件
    return self.patchBinary(str(patchedPath), actualLdPath, actualLibcPath, useRpath = True)

