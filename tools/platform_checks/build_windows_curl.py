"""Build isolated native Windows curl/OpenSSL from the existing upstream pins."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tarfile
import urllib.request
from pathlib import Path

PINS = (
    (
        "openssl-3.5.5.tar.gz",
        "https://github.com/openssl/openssl/releases/download/openssl-3.5.5/openssl-3.5.5.tar.gz",
        "b28c91532a8b65a1f983b4c28b7488174e4a01008e29ce8e69bd789f28bc2a89",
    ),
    (
        "curl-8.20.0.tar.xz",
        "https://curl.se/download/curl-8.20.0.tar.xz",
        "63fe2dc148ba0ceae89922ef838f7e5c946272c2e78b7c59fab4b79d3ce2b896",
    ),
)


def run(argv: list[str], cwd: Path, env: dict[str, str]) -> None:
    print("Build step:", argv[0], " ".join(argv[1:]), flush=True)
    # Fixed installed build tools and verified upstream sources; no client input or shell.
    subprocess.run(argv, cwd=cwd, env=env, check=True, timeout=1200)  # noqa: S603


def archives(prefix: Path) -> None:
    for name, url, expected in PINS:
        archive = prefix / name
        if not archive.exists():
            # Immutable official HTTPS source URLs; checksum checked before extraction/execution.
            with urllib.request.urlopen(url, timeout=60) as response, archive.open("xb") as output:  # noqa: S310
                shutil.copyfileobj(response, output)
        if hashlib.sha256(archive.read_bytes()).hexdigest() != expected:
            raise RuntimeError("Source archive checksum mismatch: " + name)
        with tarfile.open(archive) as source:
            source.extractall(prefix, filter="data")
        print("Verified source:", name, flush=True)


def compiler_environment(prefix: Path) -> dict[str, str]:
    locator = Path(r"C:\Program Files (x86)\Microsoft Visual Studio\Installer\vswhere.exe")
    # The vendor's installed locator returns a local Visual Studio installation path.
    located = subprocess.run(  # noqa: S603
        [
            str(locator),
            "-latest",
            "-products",
            "*",
            "-requires",
            "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
            "-property",
            "installationPath",
        ],
        capture_output=True,
        encoding="utf-8",
        check=True,
        timeout=30,
    )
    root = Path(located.stdout.strip())
    vcvars = root / "VC/Auxiliary/Build/vcvars64.bat"
    if not vcvars.is_file():
        raise FileNotFoundError("A native Visual C++ x64 build environment is required")
    batch = prefix / "compiler-environment.cmd"
    batch.write_text(
        f'@echo off\r\ncall "{vcvars}" >nul\r\nif errorlevel 1 exit /b 1\r\nset\r\n',
        encoding="ascii",
    )
    cmd = Path(os.environ["SYSTEMROOT"]) / "System32/cmd.exe"
    # cmd is needed only for the vendor's vcvars batch. The generated batch has no user/payload input.
    result = subprocess.run(  # noqa: S603
        [str(cmd), "/d", "/u", "/c", str(batch)],
        capture_output=True,
        check=True,
        timeout=60,
    )
    env = dict(os.environ)
    for line in result.stdout.decode("utf-16-le").lstrip("\ufeff").splitlines():
        if "=" in line and not line.startswith("="):
            name, value = line.split("=", 1)
            env[name.upper()] = value
    return env


def build(prefix: Path) -> None:
    if os.name != "nt":
        raise RuntimeError("This builder requires native Windows, MSVC, CMake and Win32 Perl")
    if any(character.isspace() for character in str(prefix)):
        raise ValueError(
            "Use a build prefix without spaces; client checkout paths may contain spaces"
        )
    prefix.mkdir(parents=True, exist_ok=False)
    archives(prefix)
    env = compiler_environment(prefix)
    nmake = shutil.which("nmake", path=env.get("PATH"))
    if not nmake:
        raise FileNotFoundError("Native MSVC nmake is required")
    perl = Path(r"C:\Strawberry\perl\bin\perl.exe")
    if not perl.is_file():
        located = shutil.which("perl", path=env.get("PATH"))
        if not located:
            raise FileNotFoundError("Native Win32 Perl is required")
        perl = Path(located)
    kind = subprocess.run(  # noqa: S603
        [str(perl), "-e", "print $^O"],
        capture_output=True,
        check=True,
        timeout=15,
    )
    if kind.stdout != b"MSWin32":
        raise RuntimeError("Use Win32 Perl for MSVC, not MSYS/Cygwin Perl")
    openssl = prefix / "openssl"
    curl = prefix / "curl"
    source = prefix / "openssl-3.5.5"
    run(
        [
            str(perl),
            "Configure",
            "VC-WIN64A",
            "no-shared",
            "no-tests",
            "no-asm",
            "--prefix=" + openssl.as_posix(),
            "--openssldir=" + (openssl / "ssl").as_posix(),
        ],
        source,
        env,
    )
    run([nmake, "/nologo"], source, env)
    run([nmake, "/nologo", "install_sw"], source, env)
    cmake = shutil.which("cmake", path=env.get("PATH"))
    if not cmake:
        raise FileNotFoundError("CMake is required")
    build_dir = prefix / "curl-build"
    run(
        [
            cmake,
            "-S",
            str(prefix / "curl-8.20.0"),
            "-B",
            str(build_dir),
            "-G",
            "NMake Makefiles",
            "-DCMAKE_BUILD_TYPE=Release",
            "-DCMAKE_INSTALL_PREFIX=" + curl.as_posix(),
            "-DBUILD_SHARED_LIBS=OFF",
            "-DCURL_STATIC_CRT=ON",
            "-DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreaded",
            "-DCURL_USE_OPENSSL=ON",
            "-DCURL_USE_SCHANNEL=OFF",
            "-DOPENSSL_USE_STATIC_LIBS=TRUE",
            "-DOPENSSL_ROOT_DIR=" + openssl.as_posix(),
            "-DCURL_USE_LIBPSL=OFF",
            "-DCURL_USE_LIBIDN2=OFF",
            "-DCURL_USE_LIBSSH2=OFF",
            "-DCURL_ZLIB=OFF",
            "-DCURL_BROTLI=OFF",
            "-DCURL_ZSTD=OFF",
        ],
        prefix,
        env,
    )
    run([cmake, "--build", str(build_dir), "--config", "Release"], prefix, env)
    run([cmake, "--install", str(build_dir), "--config", "Release"], prefix, env)
    executable = curl / "bin/curl.exe"
    if not executable.is_file():
        raise FileNotFoundError("Native curl build did not produce curl.exe")
    receipt = dict(
        curl=str(executable),
        curl_sha256=hashlib.sha256(executable.read_bytes()).hexdigest(),
        source_pins=[dict(file=name, url=url, sha256=digest) for name, url, digest in PINS],
        scope="isolated native Windows OpenSSL curl; no global install or trust change",
    )
    (prefix / "installation.json").write_text(
        json.dumps(receipt, indent=2) + "\n", encoding="utf-8"
    )
    print("Native Windows curl installed:", executable, flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prefix", type=Path, required=True)
    args = parser.parse_args()
    build(args.prefix.resolve())


if __name__ == "__main__":
    main()
