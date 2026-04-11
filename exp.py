
from pwn import *

file = "./fileA"
libcf = $libcf
host = "127.0.0.1"
port = 1234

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
