"""workenv.py — where a Rollup skill puts its toolchain.

A skill never installs anything inside its own folder. The environment (venv,
models, uv cache, portable ffmpeg/node) lives in the folder the skill is USED
in, under ``.rollup-env/<skill>/``:

    <project>/.rollup-env/cold-intro/venv/        the virtualenv
    <project>/.rollup-env/cold-intro/cache/uv/    uv download cache
    <project>/.rollup-env/cold-intro/python/      uv-managed CPython
    <project>/.rollup-env/cold-intro/models/      Whisper + upscale weights
    <project>/.rollup-env/cold-intro/hf/          HF_HOME
    <project>/.rollup-env/cold-intro/tools/       portable ffmpeg / node

Why: the skill folder stays a clean, small, git-tracked skill; each project owns
its own dependencies and can be deleted or rebuilt on its own; and moving one
project never breaks another.

Before this module the default was ``<skill>/.rollup-intro-env`` (cold-intro) and
``<skill>/.tools`` + ``<skill>/.venv`` (faceless-vertical, karaoke-captions).
A single skills library grew to 25 GB that way: 13.5 GB of duplicated .dll, a
6.5 GB uv cache that mirrored the venv, and the same Whisper weights downloaded
twice inside one env.

Resolution (first hit wins):

  work root   1. --work DIR            (caller argument)
              2. $ROLLUP_WORK_DIR
              3. the current working directory

  env home    1. --env-home DIR        (caller argument)
              2. $ROLLUP_ENV_HOME
              3. $ROLLUP_INTRO_HOME    (legacy alias, still honoured)
              4. <work root>/.rollup-env/<skill>

The working directory is REJECTED when it is the skills library itself or lies
inside the skill folder. That is the one case this module exists to prevent:
accepting it silently is what rebuilt the 25 GB layout. Pass --work DIR (or set
ROLLUP_WORK_DIR) to say where the project actually is.

Nothing here imports anything but the standard library, and nothing creates a
directory: callers decide when to write.
"""
from __future__ import annotations

import os
from pathlib import Path

#: The folder this module lives in is <skill>/scripts; the skill is its parent.
SKILL = Path(__file__).resolve().parent.parent

#: Set to 1 to downgrade the "you are inside the skill" check to a warning.
RELAX_VAR = "ROLLUP_ENV_ALLOW_SKILL_DIR"


class WorkEnvError(RuntimeError):
    """The environment location cannot be resolved unambiguously."""


def _norm(p: Path) -> str:
    return os.path.normcase(str(p.resolve()))


def is_inside(path: Path, root: Path) -> bool:
    """True when *path* is *root* or below it, case-insensitively on Windows."""
    a, b = _norm(path), _norm(root)
    return a == b or a.startswith(b + os.sep)


def _slug() -> str:
    """Stable short name for this skill: 'rollup-cold-intro' -> 'cold-intro'."""
    name = SKILL.name
    return name[len("rollup-"):] if name.startswith("rollup-") else name


def skills_root() -> Path:
    """The library that holds the skills, i.e. the folder the user copied in."""
    return SKILL.parent


def work_root(explicit: str | Path | None = None) -> Path:
    """The project folder the skill is being used in.

    Explicit argument, then $ROLLUP_WORK_DIR, then the current directory. The
    current directory is refused when it sits inside the skill or is the skills
    library, because an environment there is exactly what this module avoids.
    """
    if explicit:
        return Path(explicit).expanduser().resolve()

    env = os.environ.get("ROLLUP_WORK_DIR")
    if env:
        return Path(env).expanduser().resolve()

    cwd = Path.cwd().resolve()

    if is_inside(cwd, SKILL) or _norm(cwd) == _norm(skills_root()):
        if os.environ.get(RELAX_VAR) == "1":
            return cwd
        raise WorkEnvError(_inside_message(cwd))
    return cwd


def env_home(explicit: str | Path | None = None,
             work: str | Path | None = None) -> Path:
    """The one folder that holds everything this skill installs.

    Resolution is documented at the top of the file. The result is never inside
    the skill folder unless the caller explicitly overrides it.
    """
    if explicit:
        return Path(explicit).expanduser().resolve()

    for var in ("ROLLUP_ENV_HOME", "ROLLUP_INTRO_HOME"):
        value = os.environ.get(var)
        if value:
            return Path(value).expanduser().resolve()

    home = work_root(work) / ".rollup-env" / _slug()

    if is_inside(home, SKILL) and os.environ.get(RELAX_VAR) != "1":
        raise WorkEnvError(_inside_message(home))
    return home


def venv_python(home: Path | None = None) -> Path:
    """The interpreter inside this skill's environment."""
    venv = (home or env_home()) / "venv"
    return venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def tools_dir(home: Path | None = None) -> Path:
    """Portable ffmpeg / node / uv that belong to this skill's environment."""
    return (home or env_home()) / "tools"


def cache_dir(home: Path | None = None) -> Path:
    return (home or env_home()) / "cache"


def models_dir(home: Path | None = None) -> Path:
    return (home or env_home()) / "models"


def hf_home(home: Path | None = None) -> Path:
    return (home or env_home()) / "hf"


def apply_uv_env(home: Path | None = None, env: dict | None = None) -> dict:
    """A copy of *env* with uv pointed at this environment, not at a global one.

    UV_PROJECT_ENVIRONMENT is what stops ``uv sync`` from dropping a .venv next
    to the skill's pyproject.toml. UV_LINK_MODE defaults to hardlink: cache and
    venv live on the same volume, so the second copy of a wheel costs no disk.
    """
    home = home or env_home()
    out = dict(env if env is not None else os.environ)
    out.setdefault("UV_CACHE_DIR", str(home / "cache" / "uv"))
    out.setdefault("UV_PYTHON_INSTALL_DIR", str(home / "python"))
    out.setdefault("UV_LINK_MODE", "hardlink")
    out.setdefault("HF_HOME", str(home / "hf"))
    out["UV_PROJECT_ENVIRONMENT"] = str(home / "venv")
    return out


def explain(home: Path | None = None) -> list[str]:
    """Human-readable resolution, for `env` commands and test output."""
    lines: list[str] = [f"skill         {SKILL}",
                        f"skills library{SKILL.parent}"]
    try:
        work = work_root()
        lines.append(f"work root     {work}")
    except WorkEnvError as exc:
        lines.append(f"work root     UNSET ({exc.args[0].strip().splitlines()[0]})")
        lines.append("              set ROLLUP_WORK_DIR or cd into the project folder")
        return lines
    try:
        home = home or env_home()
    except WorkEnvError as exc:
        lines.append(f"env home      UNSET ({exc.args[0].strip().splitlines()[0]})")
        lines.append("              set ROLLUP_ENV_HOME or pass --env-home")
        return lines
    lines.extend([
        f"env home      {home}",
        f"venv python   {venv_python(home)}",
        f"models        {models_dir(home)}",
        f"uv cache      {cache_dir(home) / 'uv'}",
        f"exists        {home.exists()}",
    ])
    return lines


def _inside_message(where: Path) -> str:
    return "\n".join([
        "",
        f"[workenv] refusing to install into the skills folder: {where}",
        "",
        "A skill keeps its environment in the project it is used in, never inside",
        "the skill itself. Pick one:",
        "",
        "  cd <your project folder>            # then run the same command",
        "  set ROLLUP_WORK_DIR=<project>       # or pass --work <project>",
        "  set ROLLUP_ENV_HOME=<somewhere>     # to pin one env for many projects",
        "",
        f"Skill folder: {SKILL}",
        f"Skills library: {SKILL.parent}",
    ])


if __name__ == "__main__":
    for line in explain():
        print(line)
