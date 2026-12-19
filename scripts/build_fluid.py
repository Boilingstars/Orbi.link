"""Build the optional ``orbilink._fluid`` extension when a compiler and pybind11 exist."""

from __future__ import annotations

import sys
from pathlib import Path


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    native = root / "src" / "orbilink" / "native"
    try:
        import pybind11
        from setuptools import Extension, setup
    except ImportError as exc:
        print(f"cannot build orbilink._fluid: {exc}")
        return 1

    ext = Extension(
        "orbilink._fluid",
        sources=[str(native / "fluid.cpp"), str(native / "fluid_module.cpp")],
        include_dirs=[pybind11.get_include()],
        language="c++",
        extra_compile_args=["/std:c++17"] if sys.platform == "win32" else ["-std=c++17"],
    )
    setup(
        name="orbilink-fluid",
        ext_modules=[ext],
        script_args=["build_ext", "--inplace", f"--build-lib={root / 'src'}"],
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
