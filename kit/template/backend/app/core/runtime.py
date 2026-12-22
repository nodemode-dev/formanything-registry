import json
import logging
import os
import re
import signal
import subprocess
import sys
import threading
import time
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOG_NAME = "formstarter-engine.log"
LOCK_NAME = "engine.lock"
PORT_NAME = "engine.port"
LOG_BYTES = 1_048_576
LOG_KEEP = 3
STARTED = time.time()
SHELL_ENV = "FORMSTARTER_SHELL_PID"
WINDOWS = sys.platform == "win32"
SLACK = 3.0
OLD_SLACK = 180.0
END_WAIT = 5.0
STEP = 0.1
FILETIME_EPOCH = 116_444_736_000_000_000
SYNCHRONIZE = 0x00100000
QUERY_LIMITED = 0x1000
WAIT_TIMEOUT = 0x102
WAIT_FOREVER = 0xFFFFFFFF
ACCESS_DENIED = 5
NO_WINDOW = 0x08000000
_FORMAT = "%(asctime)s %(levelname)s %(name)s %(message)s"
_LOGGERS = ("formstarter", "uvicorn", "uvicorn.access")
_said: set[Path] = set()


_SECRET = re.compile(r"(token=)[^&\s\"']+")


class Redact(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        text = record.getMessage()
        if "token=" in text:
            record.msg, record.args = _SECRET.sub(r"\1[hidden]", text), ()
        return True


class AlreadyRunning(RuntimeError):
    pass


def apply_switches(argv: list[str]) -> list[str]:
    rest: list[str] = []
    items = list(argv)
    valued = {"--user-data-dir": "FORMSTARTER_DATA_DIR", "--port": "FORMSTARTER_PORT", "--log-level": "FORMSTARTER_LOG_LEVEL"}
    flags = {"--portable": ("FORMSTARTER_PORTABLE", "1")}
    i = 0
    while i < len(items):
        arg = items[i]
        name, eq, value = arg.partition("=")
        if name in valued:
            if not eq:
                i += 1
                value = items[i] if i < len(items) else ""
            if value:
                os.environ[valued[name]] = value
        elif arg in flags:
            os.environ[flags[arg][0]] = flags[arg][1]
        else:
            rest.append(arg)
        i += 1
    return rest


def log_path(data: Path) -> Path:
    folder = data / "Logs"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / LOG_NAME


def start_logging(data: Path) -> Path:
    stop_logging()
    path = log_path(data)
    try:
        size = int(os.environ.get("FORMSTARTER_LOG_BYTES", "") or LOG_BYTES)
    except ValueError:
        size = LOG_BYTES
    level = getattr(logging, os.environ.get("FORMSTARTER_LOG_LEVEL", "INFO").upper(), logging.INFO)
    handler = RotatingFileHandler(path, maxBytes=max(size, 1024), backupCount=LOG_KEEP, encoding="utf-8")
    handler.setFormatter(logging.Formatter(_FORMAT))
    handler.addFilter(Redact())
    handler.set_name("formstarter-file")
    for name in _LOGGERS:
        log = logging.getLogger(name)
        log.addHandler(handler)
        if name == "formstarter" or log.level == logging.NOTSET or log.level > level:
            log.setLevel(level)
    if path not in _said:
        _said.add(path)
        logging.getLogger("formstarter").info("engine started, pid %s, data folder %s", os.getpid(), data)
    return path


def stop_logging() -> None:
    for name in _LOGGERS:
        log = logging.getLogger(name)
        for handler in list(log.handlers):
            if handler.get_name() == "formstarter-file":
                log.removeHandler(handler)
                handler.close()


def _kernel():
    import ctypes

    lib = ctypes.WinDLL("kernel32", use_last_error=True)
    lib.OpenProcess.restype = ctypes.c_void_p
    lib.OpenProcess.argtypes = (ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32)
    lib.WaitForSingleObject.restype = ctypes.c_uint32
    lib.WaitForSingleObject.argtypes = (ctypes.c_void_p, ctypes.c_uint32)
    lib.CloseHandle.restype = ctypes.c_int
    lib.CloseHandle.argtypes = (ctypes.c_void_p,)
    lib.GetProcessTimes.restype = ctypes.c_int
    lib.GetProcessTimes.argtypes = (ctypes.c_void_p,) + (ctypes.POINTER(ctypes.c_uint64),) * 4
    return lib


def _open(pid: int, access: int):
    import ctypes

    handle = _kernel().OpenProcess(access, 0, pid)
    if handle:
        return handle
    if ctypes.get_last_error() == ACCESS_DENIED:
        raise PermissionError(pid)
    return None


def _created(pid: int) -> float:
    if pid <= 0:
        return 0.0
    if WINDOWS:
        import ctypes

        try:
            handle = _open(pid, QUERY_LIMITED)
        except PermissionError:
            return 0.0
        if handle is None:
            return 0.0
        try:
            times = [ctypes.c_uint64(0) for _ in range(4)]
            if not _kernel().GetProcessTimes(handle, *[ctypes.byref(item) for item in times]):
                return 0.0
            return (times[0].value - FILETIME_EPOCH) / 10_000_000
        finally:
            _kernel().CloseHandle(handle)
    try:
        with open(f"/proc/{pid}/stat") as stat:
            ticks = int(stat.read().rpartition(")")[2].split()[19])
        with open("/proc/stat") as stat:
            boot = int(next(line for line in stat if line.startswith("btime")).split()[1])
        return boot + ticks / os.sysconf("SC_CLK_TCK")
    except (OSError, IndexError, ValueError, StopIteration):
        pass
    try:
        found = subprocess.run(["ps", "-o", "etime=", "-p", str(pid)], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=END_WAIT, check=False)
    except (OSError, subprocess.SubprocessError):
        return 0.0
    days, _, clock = found.stdout.decode("ascii", "replace").strip().rpartition("-")
    try:
        parts = [int(part) for part in clock.split(":")]
        whole = int(days or 0)
    except ValueError:
        return 0.0
    if not 2 <= len(parts) <= 3:
        return 0.0
    seconds = 0
    for part in parts:
        seconds = seconds * 60 + part
    return time.time() - seconds - whole * 86400


def _number(value) -> int:
    if isinstance(value, str):
        value = int(value) if value.strip().isascii() and value.strip().isdigit() else 0
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else 0


def _moment(value) -> float:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0 else 0.0


def _same(pid: int, born: float) -> bool:
    if not _alive(pid):
        return False
    if not born:
        return True
    seen = _created(pid)
    return seen > 0 and abs(seen - born) <= SLACK


def _end(pid: int) -> bool:
    try:
        if WINDOWS:
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW, timeout=END_WAIT * 2, check=False)
        else:
            os.kill(pid, signal.SIGTERM)
    except (OSError, subprocess.SubprocessError):
        pass
    for last in (False, True):
        until = time.monotonic() + END_WAIT
        while _alive(pid):
            if time.monotonic() >= until:
                break
            time.sleep(STEP)
        else:
            return True
        if last or WINDOWS:
            return False
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass
    return not _alive(pid)


def watch_shell(pid: int, leave) -> None:
    if not WINDOWS or pid <= 0:
        return
    try:
        handle = _open(pid, SYNCHRONIZE)
    except PermissionError:
        return

    def run() -> None:
        if handle is not None:
            _kernel().WaitForSingleObject(handle, WAIT_FOREVER)
        leave()

    threading.Thread(target=run, name="formstarter-shell-watch", daemon=True).start()


def _alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if WINDOWS:
        try:
            handle = _open(pid, SYNCHRONIZE)
        except PermissionError:
            return True
        if handle is None:
            return False
        try:
            return _kernel().WaitForSingleObject(handle, 0) == WAIT_TIMEOUT
        finally:
            _kernel().CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    try:
        with open(f"/proc/{pid}/stat") as handle:
            return handle.read().rpartition(")")[2].split()[0] != "Z"
    except (OSError, IndexError):
        return True


def _holds(found: dict, shell: int) -> str:
    held = _number(found.get("pid"))
    if not held or held == os.getpid() or not _alive(held):
        return "free"
    born, started = _moment(found.get("born")), _moment(found.get("started"))
    if born:
        if not _same(held, born):
            return "free"
    elif started:
        seen = _created(held)
        if not seen or not -SLACK <= started - seen <= OLD_SLACK:
            return "free"
    else:
        return "busy"
    if "shell" not in found:
        return "leftover" if shell else "busy"
    owner = _number(found.get("shell"))
    if not owner:
        return "busy"
    return "busy" if _same(owner, _moment(found.get("shellBorn"))) else "leftover"


def claim(data: Path) -> Path:
    lock = data / LOCK_NAME
    try:
        found = json.loads(lock.read_text())
    except (OSError, ValueError):
        found = {}
    if not isinstance(found, dict):
        found = {}
    held = _number(found.get("pid"))
    shell = _number(os.environ.get(SHELL_ENV, ""))
    state = _holds(found, shell)
    if state == "busy":
        raise AlreadyRunning(f"FormStarter is already running on {data} (engine process {held}).")
    if state == "leftover":
        if not _end(held):
            raise AlreadyRunning(f"FormStarter could not stop an engine that was left running on {data} (engine process {held}).")
        logging.getLogger("formstarter").warning("ended engine process %s, left running by a FormStarter window that has closed", held)
    record = {"pid": os.getpid(), "started": int(STARTED), "born": _created(os.getpid()), "shell": shell, "shellBorn": _created(shell)}
    fresh = lock.with_name(f"{LOCK_NAME}.{os.getpid()}")
    fresh.write_text(json.dumps(record))
    os.replace(fresh, lock)
    return lock


def release(data: Path) -> None:
    for name in (LOCK_NAME, PORT_NAME):
        held = data / name
        try:
            if int(json.loads(held.read_text()).get("pid", 0)) == os.getpid():
                held.unlink()
        except (OSError, ValueError, AttributeError):
            pass


CODE_LOOK_EVERY = 2.0
_code = {"looked": 0.0, "newer": False}


def code_changed() -> bool:
    if getattr(sys, "frozen", False):
        return False
    now = time.time()
    if now - _code["looked"] < CODE_LOOK_EVERY:
        return _code["newer"]
    _code["looked"] = now
    backend = Path(__file__).resolve().parents[2]
    newest = 0.0
    for path in [*backend.glob("*.py"), *(backend / "app").rglob("*.py")]:
        try:
            newest = max(newest, path.stat().st_mtime)
        except OSError:
            continue
    _code["newer"] = newest > STARTED
    return _code["newer"]
