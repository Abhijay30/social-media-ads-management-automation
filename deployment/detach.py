"""Start a service in its own operating-system session and record its PID."""

import subprocess
import sys
from pathlib import Path

directory = Path(".local")
name, *command = sys.argv[1:]
with (directory / f"{name}.log").open("ab") as log:
    child = subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=log,stderr=log,start_new_session=True)
(directory / f"{name}.pid").write_text(str(child.pid) + "\n")
