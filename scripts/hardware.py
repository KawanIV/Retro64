#!/usr/bin/env python3
"""Collect local hardware and driver context without external services."""
import platform
import shutil
import subprocess
from pathlib import Path


def command(*args):
    if not shutil.which(args[0]):
        return {"available": False}
    try:
        p = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           text=True, timeout=15, check=False)
        return {"available": True, "exit_code": p.returncode, "output": p.stdout}
    except (OSError, subprocess.TimeoutExpired) as e:
        return {"available": True, "error": str(e)}


def collect():
    cpu = Path("/proc/cpuinfo").read_text().split("\n\n")[0]
    fields = dict((k.strip(), v.strip()) for line in cpu.splitlines()
                  if ":" in line for k, v in [line.split(":", 1)])
    memory = Path("/proc/meminfo").read_text().splitlines()[0]
    return {"machine": platform.machine(), "kernel": platform.release(),
            "cpu": fields.get("model name"), "cpu_flags": fields.get("flags", "").split(),
            "logical_cpus": __import__("os").cpu_count(),
            "memory": memory, "lspci": command("lspci", "-nnk"),
            "opengl": command("glxinfo", "-B"),
            "vulkan": command("vulkaninfo", "--summary")}


if __name__ == "__main__":
    import json
    print(json.dumps(collect(), indent=2))
