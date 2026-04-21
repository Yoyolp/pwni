import sys

def colourize(x: str, colour: str):
    return colour + x + "\x1b[0m"

def red(x: str):
    return colourize(x, "\x1b[31m")

def orange(x: str):
    return colourize(x, "\x1b[33m")

def light_red(x: str):
    return colourize(x, "\x1b[91m")

def green(x: str):
    return colourize(x, "\x1b[92m")

def blue(x: str):
    return colourize(x, "\x1b[94m")

def info(msg: str):
    print(f"[{blue('*')}] {msg}")

def warning(msg: str):
    print(f"[{orange('!')}] {orange(msg)}")

def success(msg: str):
    print(f"[{green('+')}] {green(msg)}")

def error(msg: str):
    print(f"[{light_red('-')}] {light_red(msg)}")

def fatal(msg: str):
    print(f"[{red('X')}] {red(msg)}")
    sys.exit(1)
  