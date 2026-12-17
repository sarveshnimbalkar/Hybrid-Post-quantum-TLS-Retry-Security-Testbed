"""Build portable Windows clients from cached, pinned official archives.

No downloads, OS installation, trust-store changes or firewall changes occur.
See docs/PHASE3_GO.md and PHASE3_JAVA.md for archive URLs and license context.
"""

import hashlib
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def extract_checked(archive: Path, target: Path, expected: str) -> None:
    if not archive.is_file() or hashlib.sha256(archive.read_bytes()).hexdigest() != expected:
        raise ValueError("missing archive or SHA256 mismatch: " + str(archive))
    base = target.resolve()
    with zipfile.ZipFile(archive) as z:
        files = []
        for member in z.infolist():
            dest = (base / member.filename).resolve()
            if not dest.is_relative_to(base) or (member.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError("unsafe archive member")
            if not member.is_dir():
                files.append((member, dest))
        if not files:
            raise ValueError("archive contains no files")
        # An archive hash does not attest a pre-existing extraction. Check every
        # cached byte before executing it, and reject unexpected injected files.
        if not any(dest.exists() for _, dest in files):
            target.mkdir(parents=True, exist_ok=True)
            z.extractall(target)
        expected_paths = {dest for _, dest in files}
        for member, dest in files:
            if (
                not dest.is_file()
                or dest.is_symlink()
                or hashlib.sha256(dest.read_bytes()).digest()
                != hashlib.sha256(z.read(member)).digest()
            ):
                raise ValueError("cached toolchain differs from verified archive: " + str(dest))
        roots = {base / Path(member.filename).parts[0] for member, _ in files}
        actual = {
            p.resolve()
            for root in roots
            for p in ([root] if root.is_file() else root.rglob("*"))
            if p.is_file()
        }
        if actual != expected_paths:
            raise ValueError("unexpected file in cached toolchain")


def main() -> None:
    if os.name != "nt":
        raise SystemExit(
            "This pinned bootstrap targets Windows x64; native Linux toolchains need a separate pin."
        )
    tools = ROOT / "artifacts/toolchains"
    extract_checked(
        tools / "go1.27.4.windows-amd64.zip",
        tools / "go1.27.4",
        "178ab98950ac69ab25069307dc6ade79f3816e414cce95b4da166a115cde1e7e",
    )
    # The JDK archive contains its own versioned root directory.
    expected = "ac55fd9b11dbd179075dd6f8d2d3a010408145a4443293480bfe187414e73219"
    extract_checked(tools / "jdk25.zip", tools, expected)
    go = tools / "go1.27.4/go/bin/go.exe"
    jdk = tools / "jdk-25.0.5.0.3/bin"
    binary = ROOT / "artifacts/bin/pqc-go-client.exe"
    binary.parent.mkdir(exist_ok=True)
    classes = ROOT / "artifacts/java-classes"
    classes.mkdir(exist_ok=True)
    env = dict(os.environ, GOTOOLCHAIN="local", CGO_ENABLED="0")
    # Run local hash-checked toolchains with argument lists and no shell.
    subprocess.run(  # noqa: S603
        [str(go), "test", "./..."], cwd=ROOT / "clients/go", env=env, check=True, timeout=120
    )
    # Run local hash-checked toolchains with argument lists and no shell.
    subprocess.run(  # noqa: S603
        [str(go), "vet", "./..."], cwd=ROOT / "clients/go", env=env, check=True, timeout=60
    )
    # Run local hash-checked toolchains with argument lists and no shell.
    subprocess.run(  # noqa: S603
        [str(go), "build", "-o", str(binary), "."],
        cwd=ROOT / "clients/go",
        env=env,
        check=True,
        timeout=120,
    )
    # Run local hash-checked toolchains with argument lists and no shell.
    subprocess.run(  # noqa: S603
        [
            str(jdk / "javac.exe"),
            "-Xlint:all",
            "-d",
            str(classes),
            str(ROOT / "clients/java/Phase3Client.java"),
            str(ROOT / "clients/java/Phase3ClientTest.java"),
        ],
        check=True,
        timeout=60,
    )
    # Run local hash-checked toolchains with argument lists and no shell.
    subprocess.run(  # noqa: S603
        [str(jdk / "java.exe"), "-cp", str(classes), "Phase3ClientTest"], check=True, timeout=30
    )
    from pqc_model.toolchain import CURL

    clients = [
        dict(name=p, stack="curl", profile=p, command=[str(CURL)])
        for p in ("curl-default-retries", "curl-retry", "curl-retry-all-errors")
    ]
    for stack, command in [
        ("go", [str(binary)]),
        ("java", [str(jdk / "java.exe"), "-cp", str(classes), "Phase3Client"]),
    ]:
        clients.extend(
            dict(name=stack + "-" + p, stack=stack, profile=p, command=command)
            for p in ("default", "retry", "narrow", "guarded")
        )
    destination = ROOT / "artifacts/phase3-registry.json"
    destination.write_text(json.dumps(clients, indent=2) + "\n")
    print("Built and checked clients; registry:", destination)


if __name__ == "__main__":
    main()
