"""Three normal operations with separately recorded debugger goroutine stacks."""

import argparse
import hashlib
import json
import os
import secrets
import shutil
import subprocess
import tempfile
from pathlib import Path

from tools.platform_checks import check, go_shutdown
from tools.platform_checks import existing_clients as clients


def trace_valid(trace: dict[str, object], exit_snapshot: bool = False) -> bool:
    stacks = trace.get("stacks")
    if trace.get("exit_observed") is not True or not isinstance(stacks, list):
        return False
    if exit_snapshot:
        return trace.get("snapshot_complete") is True and any(
            isinstance(s, dict) and s.get("trace_function") == "os.Exit" for s in stacks
        )
    return any(
        isinstance(s, dict)
        and isinstance(s.get("goroutine_id"), int)
        and s["goroutine_id"] > 0
        and isinstance(s.get("frames"), list)
        and len(s["frames"]) > 1
        and any(f.get("function") == "crypto/tls.(*Conn).Close" for f in s["frames"])
        for s in stacks
    )


def run(
    output: Path,
    dlv: Path,
    branches: bool = False,
    notify_only: bool = False,
    write_completion: bool = False,
    exit_snapshot: bool = False,
) -> dict[str, object]:
    if sum((branches, notify_only, write_completion, exit_snapshot)) > 1:
        raise ValueError("Trace modes are mutually exclusive")
    count = 12 if exit_snapshot else 3
    output.mkdir(parents=True, exist_ok=False)
    before = clients.hashes()
    env = dict(
        os.environ,
        GOTOOLCHAIN="local",
        GOPROXY="off",
        GOSUMDB="off",
        NORMAL_TLS_STORE_PASSWORD=secrets.token_hex(24),
    )
    rows = []
    traces = []
    sdk = shutil.which("go")
    if sdk is None:
        raise FileNotFoundError("Pinned Go toolchain unavailable")
    with tempfile.TemporaryDirectory(prefix="goroutine-close-") as directory:
        build = Path(directory)
        home = clients.java_home(None)
        java, _ = clients.fixture(build, home, env)
        target, compile_record = clients.prepare("go", build, java, home, Path(sdk), None, env)
        shutil.copyfile(target, output / "existing-go.exe")
        binary_hash = hashlib.sha256(target.read_bytes()).hexdigest()
        launcher = build / "close-launcher.exe"
        launcher_record = clients.checked(
            [
                sdk,
                "build",
                "-o",
                str(launcher),
                str(clients.ROOT / "tools/platform_checks/delve_launcher/main.go"),
            ],
            env,
            timeout=180,
        )
        for index in range(count):
            trace_dir = output / f"trace-{index + 1:02}"
            trace_dir.mkdir()
            case_env = dict(
                env,
                NORMAL_GO_TRACE_DIR=str(trace_dir),
                NORMAL_GO_TARGET=str(target),
                NORMAL_GO_DLV=str(dlv),
                NORMAL_GO_TRACE_BRANCH="1" if branches else "0",
                NORMAL_GO_TRACE_NOTIFY_ONLY="1" if notify_only else "0",
                NORMAL_GO_TRACE_WRITE="1" if write_completion else "0",
                NORMAL_GO_TRACE_EXIT="1" if exit_snapshot else "0",
            )
            try:
                row = go_shutdown.observe(
                    launcher, build, case_env, output / f"request-{index + 1:02}", index
                )
                trace = json.loads((trace_dir / "trace.json").read_text())
            except (
                OSError,
                ValueError,
                RuntimeError,
                TimeoutError,
                subprocess.SubprocessError,
            ) as error:
                rows.append(
                    dict(application_complete=False, strict_pass=False, errors=[str(error)])
                )
                break  # An incomplete diagnostic is a failure; never retry an operation.
            rows.append(row)
            traces.append(trace)
        after_hash = hashlib.sha256(target.read_bytes()).hexdigest()
    unchanged = before == clients.hashes() and binary_hash == after_hash
    result = dict(
        declared_count=count,
        observed_count=len(rows),
        application_completed=sum(r["application_complete"] is True for r in rows),
        strict_passed=sum(r["strict_pass"] is True for r in rows),
        source_unchanged=unchanged,
        binary_sha256=binary_hash,
        compile=compile_record,
        launcher_compile=launcher_record,
        delve_sha256=hashlib.sha256(dlv.read_bytes()).hexdigest(),
        traces=traces,
        branch_mode=branches,
        notification_only=notify_only,
        write_completion=write_completion,
        exit_snapshot=exit_snapshot,
        tracing_complete=len(traces) == count
        and all(trace_valid(t, exit_snapshot) for t in traces),
        assessments=rows,
    )
    check.write_json(output / "summary.json", result)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--delve", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--branches", action="store_true")
    mode.add_argument("--notify-only", action="store_true")
    mode.add_argument("--write-completion", action="store_true")
    mode.add_argument("--exit-snapshot", action="store_true")
    args = parser.parse_args()
    result = run(
        args.output.resolve(),
        args.delve.resolve(),
        args.branches,
        args.notify_only,
        args.write_completion,
        args.exit_snapshot,
    )
    print(
        json.dumps(
            {
                k: result[k]
                for k in [
                    "declared_count",
                    "observed_count",
                    "application_completed",
                    "strict_passed",
                    "source_unchanged",
                ]
            },
            indent=2,
        )
    )
    return (
        0
        if result["observed_count"] == result["declared_count"]
        and result["strict_passed"] == result["declared_count"]
        and result["source_unchanged"]
        and result["tracing_complete"]
        else 1
    )


if __name__ == "__main__":
    raise SystemExit(main())
