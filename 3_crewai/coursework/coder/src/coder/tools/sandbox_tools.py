from crewai.tools import tool
from pathlib import Path
import subprocess


SANDBOX_DIR = Path(__file__).parents[3] / "sandbox" # 当前文件往上走3层，找到sandbox目录
SANDBOX_DIR.mkdir(parents=True, exist_ok=True) # 如果目录不存在，则创建目录

@tool("List Sandbox Files")
def list_sandbox_files() -> str: # 列出sandbox目录下的所有文件
    """
    List the filenames currently in the sandbox directory.

    Returns:
        A newline-separated list of filenames, or a message if the
        sandbox is empty.
    """
    names = sorted(p.name for p in SANDBOX_DIR.iterdir())
    return "\n".join(names) if names else "The sandbox is empty."


@tool("Read Sandbox File")
def read_sandbox_file(filename: str) -> str: # 读取sandbox目录下的指定文件
    """
    Read and return the text contents of a file in the sandbox directory.

    Args:
        filename: The name of the file to read (e.g. "solution.py").
    Returns:
        The file's contents, or a message if the file does not exist.
    """
    path = SANDBOX_DIR / filename
    if not path.is_file():
        return f"No such file in the sandbox: {filename}"
    return path.read_text()


@tool("Write Sandbox File")
def write_sandbox_file(filename: str, content: str) -> str: # 写入sandbox目录下的指定文件
    """
    Write text to a file in the sandbox directory, replacing any existing
    file with the same name.

    Args:
        filename: The name of the file to write (e.g. "solution.py").
        content: The text content to write.
    Returns:
        A confirmation message.
    """
    path = SANDBOX_DIR / filename
    path.write_text(content)
    return f"Wrote {len(content)} characters to {filename}."


@tool("Run Sandbox Python File")
def run_sandbox_python(filename: str) -> str: # 运行sandbox目录下的指定Python文件
    """
    Execute a Python file from the sandbox directory inside an ephemeral 
    Docker container, with the sandbox mounted as the working directory,
    and return whatever the script printed to stdout.

    Args:
        filename: The name of the Python file to run (e.g. "solution.py").
    Returns:
        The text printed to stdout by the executed script.
    """
    result = subprocess.run(
        [                                            # docker run - 在容器运行
            "docker", "run", "--rm",                 # --rm 表示容器运行结束后自动删除
            "-v", f"{SANDBOX_DIR}:/workspace",       # -v 表示挂载目录，将sandbox目录挂载到容器内的/workspace目录
            "-w", "/workspace",                       # -w 表示工作目录，将工作目录设置为/workspace
            "python:3.13-slim",                       # python:3.13-slim 表示使用python:3.13-slim镜像
            "python", filename,                       # python 表示运行python文件，filename 表示文件名
        ],
        capture_output=True,                         # capture_output=True 表示捕获输出
        text=True,                                   # text=True 表示输出为文本
        timeout=60,                                 # timeout=60 表示超时时间，60秒后停止运行
    )
    return result.stdout                           # 返回运行结果

sandbox_tools = [list_sandbox_files, read_sandbox_file, write_sandbox_file, run_sandbox_python]


def _never_cache(*_args, **_kwargs) -> bool: # 不缓存工具结果
    return False


# Sandbox state changes between calls (files appear/change/run), so caching tool
# results would feed agents stale data. Opt out of CrewAI's default tool caching.
for _t in sandbox_tools:
    _t.cache_function = _never_cache
