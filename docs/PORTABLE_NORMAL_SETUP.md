# Windows and macOS setup for normal checks

Use the repository-local `platform_check.py` entrypoint on both systems. It
supports dependency discovery, a local Python environment, and the existing
ordinary socket and authenticated TLS checks. It has no model imports or
experimental-runner commands. The research paper remains on hold.

| Prerequisite | Windows | macOS |
| --- | --- | --- |
| Python | 3.11+ with TLS 1.3; usually invoked with `py -3` | 3.11+ with TLS 1.3; usually invoked with `python3` |
| JDK | Native JDK 17+ with java.exe, javac.exe and keytool.exe | Native JDK 17+ with java, javac and keytool |
| Permissions | Writable checkout and temporary directory | Writable checkout and temporary directory |
| Extra packages | None | None |

Install these prerequisites before setup. If the invoking Python is older than
3.11, the entrypoint probes the marked local platform environment, existing
quality environment, then named python3.14/3.13/3.12/3.11 interpreters on PATH.
Only an interpreter passing the 3.11+/TLS 1.3 check can run the normal commands.
This supports this laptop's older system Python without lowering requirements.
If none is found, invoke the file explicitly with an installed compatible Python.
The entrypoint does not download or install system runtimes. Java and javac must have matching major versions.
macOS `/usr/bin/java` alone is a launcher stub, not an installed JDK.

From the checkout, select the actual JDK home once. Quote paths containing spaces.

Windows PowerShell:

```powershell
py -3 platform_check.py setup --java-home "C:\Program Files\Java\jdk-21"
py -3 platform_check.py doctor
py -3 platform_check.py tls
py -3 platform_check.py socket
```

macOS:

```sh
python3 platform_check.py setup --java-home "/path/to/jdk/Contents/Home"
python3 platform_check.py doctor
python3 platform_check.py tls
python3 platform_check.py socket
```

The JDK paths above are examples; substitute your installation's home. If
JAVA_HOME already selects the correct native JDK, omit `--java-home`.
Discovery priority is explicit `--java-home`, JAVA_HOME, the saved setup choice,
macOS java_home, then PATH. An invalid explicit/environment choice fails rather
than silently switching to another JDK. A JRE without compiler/keytool fails.

`setup` creates `.venv-platform` without pip or package installation, probes its
Python/OpenSSL, and saves the selected JDK in an ignored local receipt. Repeating
setup reuses the managed environment. It never clears an existing directory.
Ordinary setup-creation failures clean up only that invocation's new environment;
a hard interruption can leave a partial directory that needs renaming before a
new setup. Existing `.venv-quality` and global PATH/JAVA_HOME/trust stores are
untouched. Activation is unnecessary: TLS/socket commands select the managed
Python automatically. Before setup, they use the invoking Python.

Do not transfer virtual environments between operating systems or checkout
locations. Copy/clone the source and run setup on each device. Receipts from a
different location, OS or architecture are rejected. Rename an old/partial
`.venv-platform` to retain it, then rerun setup; unrelated contents are not deleted.

The entrypoint can be called by its absolute path from any working directory.
Relative `--output` paths are always relative to the checkout, not the caller.
Absolute output paths are also accepted. TLS/socket runs require a fresh result
directory; omission of `--output` selects a unique directory under
`artifacts/platform-checks/`. Doctor/setup print JSON; supply `--output` to also
save an inventory in a fresh directory. Report-writing errors fail loudly, even
if setup itself has already finished. Missing prerequisites and failed checks
exit nonzero and never become a skipped/PASS result.

For example:

```sh
python3 "/path with spaces/project/platform_check.py" tls --output "artifacts/my-normal-tls-run"
```

`doctor` records the selected Python/OpenSSL, JDK versions and dependency paths.
Runtime probes use bounded subprocess waits and argument arrays without a shell.
The TLS check verifies server certificates and hostnames with a temporary local
trust fixture and exchanges exact bytes in both Java/Python directions. It uses
TLS 1.3 and library-default cipher/group selection. It does not inject faults,
retry, narrow groups or change existing model behavior. The socket check is
plaintext loopback framing/EOF verification. All traffic is IPv4 loopback.

Setup is a prerequisite check, not a connectivity guarantee; run `tls` and
`socket` for functional verification. These commands do not certify the full
experimental model or every OS/JDK version.

[Acceptance record](portable-setup/README.md) ·
[Normal TLS details](normal-native-tls/README.md) ·
[Ordinary socket details](../tools/platform_checks/README.md)

For the actual application clients' normal HTTP/TLS requests, see the
[existing Java/Go/curl verification](existing-clients-normal/README.md). That
separate check compiles the unchanged application clients and needs their
additional Go/curl/JDK prerequisites; the four platform_check.py commands above
retain their original standalone-check scope.
