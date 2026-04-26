from __future__ import annotations

import hashlib
import json
import os
import site
import subprocess
import sys
import venv
from pathlib import Path


DEFAULT_REQUIREMENTS = [
    "PyYAML>=6.0",
    "reportlab>=4.0",
    "matplotlib>=3.8",
    "Pillow>=10.0",
]
DEFAULT_REQUIRED_MODULES = ("yaml", "reportlab", "matplotlib", "PIL")
RUNTIME_MARKER = ".gaokao-runtime.json"
RUNTIME_ENV_VAR = "GAOKAO_EXAM_RUNTIME"
SKIP_LEGACY_PACKAGES_ENV_VAR = "GAOKAO_SKIP_LEGACY_LOCAL_PACKAGES"


def skill_root() -> Path:
    return Path(__file__).resolve().parents[2]


def requirements_file() -> Path:
    return skill_root() / "requirements.txt"


def runtime_dir() -> Path:
    return skill_root() / ".venv"


def runtime_python(venv_dir: str | Path | None = None) -> Path:
    target = Path(venv_dir or runtime_dir())
    if os.name == "nt":
        return target / "Scripts" / "python.exe"
    return target / "bin" / "python"


def runtime_site_packages(venv_dir: str | Path | None = None) -> Path:
    target = Path(venv_dir or runtime_dir())
    if os.name == "nt":
        return target / "Lib" / "site-packages"
    version = f"python{sys.version_info.major}.{sys.version_info.minor}"
    return target / "lib" / version / "site-packages"


def ensure_local_packages() -> None:
    """Expose previously bootstrapped dependency paths to the current interpreter."""
    if os.environ.get(SKIP_LEGACY_PACKAGES_ENV_VAR) == "1":
        return

    root = skill_root()
    candidates = [
        runtime_site_packages(root / ".venv"),
        root / ".python-packages",
        root.parent / ".python-packages",
    ]
    for candidate in candidates:
        if candidate.exists():
            site.addsitedir(str(candidate))


def ensure_script_runtime(
    script_path: str | Path,
    required_modules: tuple[str, ...] = DEFAULT_REQUIRED_MODULES,
) -> None:
    """Create or refresh the project runtime, then relaunch the script inside it."""
    ensure_local_packages()
    runtime_python_path = runtime_python()
    if _is_runtime_python(sys.executable, runtime_python_path) and _modules_available(required_modules):
        return

    try:
        install_runtime(force=False)
    except Exception:
        if _modules_available(required_modules):
            return
        raise

    ensure_local_packages()
    if _is_runtime_python(sys.executable, runtime_python_path):
        if not _modules_available(required_modules):
            missing = ", ".join(_missing_modules(required_modules))
            raise RuntimeError(f"缺少 Python 依赖：{missing}")
        return

    command = [str(runtime_python_path), "-X", "utf8", str(Path(script_path).resolve()), *sys.argv[1:]]
    env = os.environ.copy()
    env[RUNTIME_ENV_VAR] = str(runtime_dir().resolve())
    completed = subprocess.run(command, check=False, env=env)
    raise SystemExit(completed.returncode)


def install_runtime(force: bool = False) -> dict[str, str]:
    """Prepare a self-contained virtual environment for the skill."""
    venv_dir = runtime_dir()
    python_path = runtime_python(venv_dir)
    _ensure_virtualenv(venv_dir)

    fingerprint = _requirements_fingerprint()
    marker_path = venv_dir / RUNTIME_MARKER
    if force or _read_runtime_marker(marker_path) != fingerprint:
        _install_requirements(python_path)
        marker_path.write_text(
            json.dumps({"requirements_fingerprint": fingerprint}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    return {
        "root": str(skill_root().resolve()),
        "venv_dir": str(venv_dir.resolve()),
        "python": str(python_path.resolve()),
        "site_packages": str(runtime_site_packages(venv_dir).resolve()),
    }


def _ensure_virtualenv(venv_dir: Path) -> None:
    python_path = runtime_python(venv_dir)
    if python_path.exists():
        return
    builder = venv.EnvBuilder(with_pip=True, clear=False, upgrade=False)
    builder.create(str(venv_dir))


def _install_requirements(python_path: Path) -> None:
    requirement_path = requirements_file()
    command = [str(python_path), "-X", "utf8", "-m", "pip", "install"]
    if requirement_path.exists():
        command.extend(["-r", str(requirement_path)])
    else:
        command.extend(DEFAULT_REQUIREMENTS)
    subprocess.run(command, check=True)


def _requirements_fingerprint() -> str:
    requirement_path = requirements_file()
    if requirement_path.exists():
        content = requirement_path.read_text(encoding="utf-8")
    else:
        content = "\n".join(DEFAULT_REQUIREMENTS)
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def _read_runtime_marker(marker_path: Path) -> str | None:
    if not marker_path.exists():
        return None
    try:
        payload = json.loads(marker_path.read_text(encoding="utf-8"))
    except Exception:
        return None
    value = payload.get("requirements_fingerprint")
    return str(value) if value else None


def _is_runtime_python(current_python: str | Path, runtime_python_path: Path) -> bool:
    try:
        return Path(current_python).resolve() == runtime_python_path.resolve()
    except Exception:
        return False


def _modules_available(required_modules: tuple[str, ...]) -> bool:
    return not _missing_modules(required_modules)


def _missing_modules(required_modules: tuple[str, ...]) -> list[str]:
    missing: list[str] = []
    for module_name in required_modules:
        try:
            __import__(module_name)
        except Exception:
            missing.append(module_name)
    return missing
