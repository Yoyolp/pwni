import os
import json
import log
from pathlib import Path
from typing import Optional, Dict, List, Any
from string import Template

# 常量使用 UPPER_SNAKE_CASE
PWN_TEMPLATE = \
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
class TemplatesManager:
    """模板管理器类"""
    
    def __init__(self, cache_dir: Optional[str] = None):
        """
        初始化 Template 管理器

        Args:
            cache_dir: 缓存目录 (默认 ~/.cache/pwni-cache)
        """
        
        if cache_dir:
            self.cache_dir = Path(cache_dir)
        else:
            self.cache_dir = Path.home() / ".cache" / "pwni-cache"
        
        self.cache_dir.mkdir(parents=True, exist_ok=True)

        template_file = self.cache_dir / "template"
        if not template_file.exists():
            with open(template_file, "w") as f:
                f.write(PWN_TEMPLATE)
    
    def create_template_str(self, kwargs: Dict[str, Any]) -> str:
        """
        生成模板字符串

        Args:
            kwargs: 模板参数字典

        Returns:
            生成的模板字符串，失败时返回空字符串
        """
        template_path = self.cache_dir / "template"
        if not template_path.exists():
            raise ValueError("不存在 template 文件")
        
        # 创建副本避免修改原字典
        processed_kwargs = kwargs.copy()
        for key, value in processed_kwargs.items():
            if isinstance(value, str):
                processed_kwargs[key] = f"\"{value}\""

        with open(template_path, "r") as f:
            template_text = f.read()
        
        tpl = Template(template_text)
        try:
            return tpl.safe_substitute(processed_kwargs)
        except Exception as e:
            log.error(f"构建模板发现错误: {e}")
            return ""
    
    @staticmethod
    def command_arg_parser(arg_str: str) -> Dict[str, Any]:
        """
        将参数列表中的 arg 解释成字典对象

        Args:
            arg_str: 逗号分隔的参数字符串，如 "key1=value1,key2=value2"

        Returns:
            解析后的字典
        """
        result = {}
        for item in arg_str.split(","):
            key, value = item.split("=")
            # 尝试转换为整数
            try:
                value = int(value)
            except ValueError:
                # 保持字符串原样
                pass
            result[key] = value
        return result

    def create_template(self, output_path: str, kwargs: Dict[str, Any]):
        """
        创建模板文件

        Args:
            output_path: 输出文件路径
            kwargs: 模板参数字典
        """
        template_str = self.create_template_str(kwargs)
        output = Path(output_path)
        with open(output, "w") as f:
            f.write(template_str)

if __name__ == "__main__":
    tpl_manager = TemplatesManager()

    log.info(tpl_manager.create_template_str({
        "file": "./fileA", 
        "host": "127.0.0.1", 
        "port": 1234
    }))
    
    log.info("-t file=path,port=1234,host=127.0.0.1")
    
    log.info(tpl_manager.command_arg_parser(
        "file=path,host=1234,host=127.0.0.1"
    ))
    
    log.info(tpl_manager.create_template("./exp.py", {
        "file": "./fileA", 
        "host": "127.0.0.1", 
        "port": 1234
    })) 