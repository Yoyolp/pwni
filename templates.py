import os
import json
import log
from pathlib import Path
from typing import Optional, Dict, List, Any
from string import Template

pwnTemplate = \
"""
from pwn import *

file = $file
libcf = $libcf
host = $host
port = $port

isRemote = False

context.log_level = "debug"
context.binary = file

if isRemote:
  p = remote(host, port)
else:
  p = process(file)

elf = ELF(file)
rop = ROP(elf)
libc = ELF(libcf)

p.interactive()
"""
# 参数指定
"""
 - -t 变量指定
-t file=path,host=1234,host=127.0.0.1

"""



class TemplatesManager:
  def __init__(self, cacheDir: Optional[str] = None):
    """
    初始化 Template 管理器

    Args:
      cache_dir: 缓存目录: (默认 ~/.cache/pwni-cache)
    """
    
    if cacheDir:
      self.cacheDir = Path(cacheDir)
    else:
      self.cacheDir = Path.home() / ".cache" / "pwni-cache"
    
    self.cacheDir.mkdir(parents = True, exist_ok = True)

    templateFile = self.cacheDir / "template"
    if not templateFile.exists():
      with open(templateFile, "w") as f:
        f.write(pwnTemplate)
                            
  def createTemplateStr(self, kwargs: Dict[str, str | int]) -> str:
    """
    生成模板
    """
    templatePath = self.cacheDir / "template"
    if not templatePath.exists():
      raise ValueError("不存在template 文件")
    
    for k, v in kwargs.items():
      if isinstance(v, str):
        kwargs[k] = f"\"{v}\""

    with open(templatePath, "r") as f:
      templateText = f.read()
    
    tpl = Template(templateText)
    try:
      return tpl.safe_substitute(kwargs)
    except Exception as e:
      log.error(f"构建模板发现错误: {e}")
      return ""
    
  @staticmethod
  def commandArgPaser(argStr: str) -> Dict[str, str | int]:
    """
      尝试将参数列表中得 arg 解释成字典对象
    """
    res = {}
    for item in argStr.split(","):
      key, value = item.split("=")
      try:
        value = int(value)
      except Exception as e:
        value = value
      res[key] = value
    return res

  def createTemplate(self, outputPath: str, kwargs: Dict[str, str | int]):
    templateStr = self.createTemplateStr(kwargs)
    output = Path(outputPath)
    with open(output, "w") as f:
      f.write(templateStr)
    
if __name__ == "__main__":
  tplm = TemplatesManager()

  log.info(tplm.createTemplateStr({"file": "./fileA", "host": "127.0.0.1", "port": 1234}))
  log.info("-t file=path,port=1234,host=127.0.0.1")
  log.info(tplm.commandArgPaser("file=path,host=1234,host=127.0.0.1"))
  log.info(tplm.createTemplate("./exp.py", {"file": "./fileA", "host": "127.0.0.1", "port": 1234}))
  