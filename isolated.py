"""Linux-only process containment; no third-party imports before the filter."""
import ctypes
import errno
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def deny_network():
    lib = ctypes.CDLL("libseccomp.so.2", use_errno=True)
    lib.seccomp_init.argtypes = [ctypes.c_uint32]
    lib.seccomp_init.restype = ctypes.c_void_p
    lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    lib.seccomp_rule_add.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint]
    lib.seccomp_load.argtypes = [ctypes.c_void_p]
    lib.seccomp_release.argtypes = [ctypes.c_void_p]
    ctx = lib.seccomp_init(0x7FFF0000)  # SCMP_ACT_ALLOW
    if not ctx:
        raise RuntimeError("seccomp initialization failed")
    try:
        # Deny io_uring as well, so asynchronous operations cannot bypass connect/bind.
        for name in (b"connect", b"bind", b"sendto", b"sendmsg", b"sendmmsg", b"io_uring_setup"):
            syscall = lib.seccomp_syscall_resolve_name(name)
            if syscall < 0 or lib.seccomp_rule_add(ctx, 0x00050000 | errno.EPERM, syscall, 0):
                raise RuntimeError("seccomp rule failed")
        if lib.seccomp_load(ctx):
            raise RuntimeError("seccomp load failed")
    finally:
        lib.seccomp_release(ctx)


def main():
    root = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix="session-", dir=root / ".sandbox") as home:
        # An allowlist drops all inherited credentials, provider configuration and exporters.
        os.environ.clear()
        os.environ.update({
            "PATH": f"{root / '.venv/bin'}:/usr/bin:/bin", "HOME": home,
            "USERPROFILE": home, "TMPDIR": home, "XDG_CONFIG_HOME": home,
            "XDG_CACHE_HOME": home, "XDG_DATA_HOME": home,
            "OTEL_SDK_DISABLED": "true", "OTEL_TRACES_EXPORTER": "none",
            "OTEL_METRICS_EXPORTER": "none", "OTEL_LOGS_EXPORTER": "none",
            "AZURE_CORE_COLLECT_TELEMETRY": "false", "DO_NOT_TRACK": "1",
            "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "PYTHONDONTWRITEBYTECODE": "1",
            "PIP_NO_INDEX": "1", "LANG": "C.UTF-8",
        })
        deny_network()
        # Real child processes inherit the OS filter. Neither operation may succeed.
        for operation in ("connect", "bind"):
            probe = (
                "import errno,socket; s=socket.socket(); "
                f"op=s.{operation}; "
                "\ntry: op(('127.0.0.1', 9))"
                "\nexcept OSError as e: assert e.errno == errno.EPERM, e"
                "\nelse: raise AssertionError('network operation allowed')"
            )
            subprocess.run([sys.executable, "-I", "-c", probe], check=True)
            print(f"OS subprocess {operation}: EPERM", file=sys.stderr, flush=True)
        if sys.argv[1:] == ["--probe"]:
            return
        command = sys.argv[1:] or ["-m", "pytest", "-q"]
        raise SystemExit(subprocess.call([sys.executable, *command], cwd=root))


if __name__ == "__main__":
    main()
