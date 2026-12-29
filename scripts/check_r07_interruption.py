"""Send SIGTERM while the real rootless source container is in use."""

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path


def check(work, image):
    podman = shutil.which("podman")
    if podman is None:
        raise ValueError("podman is required")
    harness = work / "interruption"
    harness.mkdir(mode=0o700)
    barrier = harness / "backup-reached"
    wrapper = harness / "podman"
    wrapper.write_text(
        '#!/bin/sh\n'
        'set -eu\n'
        'if [ "${2:-}" = exec ] && [ "${4:-}" = pg_dump ]; then\n'
        '    : > "$BACKUP_BARRIER"\n'
        '    exec sleep 60\n'
        'fi\n'
        'exec "$REAL_PODMAN" "$@"\n',
        encoding="utf-8",
    )
    wrapper.chmod(0o700)
    env = dict(os.environ, REAL_PODMAN=podman, BACKUP_BARRIER=str(barrier),
               PATH=f"{harness}{os.pathsep}{os.environ['PATH']}")
    with subprocess.Popen([work / "recover-drill", "--image", image],
                          env=env, stdout=subprocess.PIPE, text=True) as drill:
        try:
            deadline = time.monotonic() + 45
            while not barrier.exists():
                if drill.poll() is not None or time.monotonic() >= deadline:
                    raise ValueError("drill did not reach the backup barrier")
                time.sleep(0.05)
            ids = subprocess.check_output(
                [podman, "--remote=false", "ps", "-q", "--filter", "label=io.recover-invariant.drill"],
                text=True, timeout=10,
            ).splitlines()
            if len(ids) != 1:
                raise ValueError("expected a single running synthetic source container")
            drill.terminate()
            output, _ = drill.communicate(timeout=75)
        finally:
            if drill.poll() is None:
                drill.terminate()
                try:
                    drill.communicate(timeout=70)
                except subprocess.TimeoutExpired:
                    drill.kill()
                    drill.communicate(timeout=10)
        print(output, end="")
        data = json.loads(output)
        if (drill.returncode != 1 or data["schema"] != "recover-invariant.restore.v1" or
                data["image"] != image or data["status"] != "findings" or
                data["findings"] != ["backup_failed", "interrupted"] or
                data["cleanup_verified"] is not True or data["rto_ms"] is not None):
            raise ValueError("unexpected outcome after SIGTERM")
    print("SIGTERM during backup: exit 1, cleanup verified.")


if __name__ == "__main__":
    check(Path(sys.argv[1]).resolve(), sys.argv[2])
