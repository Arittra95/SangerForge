"""Check the conda library fix in the PyInstaller recipe without running a build."""
import ast
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

SPEC = Path(__file__).resolve().parents[1] / "packaging" / "sangerforge.spec"


def load_function(base_prefix, run):
    tree = ast.parse(SPEC.read_text(encoding="utf-8"))
    node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "use_environment_libs")
    scope = {"Path": Path, "sys": SimpleNamespace(base_prefix=str(base_prefix)),
             "subprocess": SimpleNamespace(run=run)}
    exec(compile(ast.Module([node], []), str(SPEC), "exec"), scope)
    return scope["use_environment_libs"]


def test_environment_copy_replaces_system_copy(tmp_path):
    if sys.platform == "win32":
        return      # the fix only applies on Linux
    env_lib = tmp_path / "env" / "lib"
    env_lib.mkdir(parents=True)
    (env_lib / "libexpat.so.1").write_bytes(b"x")
    ldd = (f"\tlibexpat.so.1 => {env_lib}/libexpat.so.1 (0x1)\n"
           "\tlibc.so.6 => /lib/x86_64-linux-gnu/libc.so.6 (0x2)\n\tlinux-vdso.so.1 (0x3)\n")
    fix = load_function(tmp_path / "env", lambda *a, **k: subprocess.CompletedProcess(a, 0, ldd))
    binaries = [("libexpat.so.1", "/usr/lib/libexpat.so.1", "BINARY"),
                ("libQt6Core.so.6", "/qt/libQt6Core.so.6", "BINARY"),
                ("python3.11/lib-dynload/pyexpat.so", "/env/lib-dynload/pyexpat.so", "EXTENSION")]
    result = {name: source for name, source, _ in fix(binaries)}
    assert result["libexpat.so.1"] == str((env_lib / "libexpat.so.1").resolve())
    assert result["libQt6Core.so.6"] == "/qt/libQt6Core.so.6"
    assert len(result) == 3
