"""Hardware inventory — R06.
Snapshot actual GPU/RAM/disk for routing decisions. No installs or changes.
"""
from __future__ import annotations

import platform
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class GpuInfo:
    name: str
    vram_mb: int
    compute_capability: str
    driver_version: str


@dataclass(frozen=True)
class HardwareSnapshot:
    os: str
    cpu: str
    ram_total_mb: int
    disk_free_mb: int
    disk_path: str
    gpu: GpuInfo | None
    python_version: str
    ffmpeg_available: bool
    ffmpeg_version: str


def _detect_gpu() -> GpuInfo | None:
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total,compute_cap,driver_version",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=10,
        )
        if out.returncode != 0:
            return None
        line = out.stdout.strip().split("\n")[0]
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < 4:
            return None
        return GpuInfo(
            name=parts[0],
            vram_mb=int(float(parts[1])),
            compute_capability=parts[2],
            driver_version=parts[3],
        )
    except (FileNotFoundError, subprocess.TimeoutExpired, ValueError):
        return None


def _detect_ffmpeg() -> tuple[bool, str]:
    try:
        out = subprocess.run(
            ["ffmpeg", "-version"], capture_output=True, text=True, timeout=10,
        )
        first_line = out.stdout.strip().split("\n")[0] if out.stdout else ""
        if "ffmpeg version" in first_line.lower():
            return True, first_line
        return False, ""
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False, ""


def take_snapshot(disk_path: str = ".") -> HardwareSnapshot:
    disk = shutil.disk_usage(disk_path)
    gpu = _detect_gpu()
    ff_ok, ff_ver = _detect_ffmpeg()

    try:
        import os
        ram_mb = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") // (1024 * 1024)
    except (AttributeError, ValueError):
        try:
            import ctypes
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong),
                            ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong),
                            ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong),
                            ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong),
                            ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            mem = MEMORYSTATUSEX()
            mem.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem))
            ram_mb = mem.ullTotalPhys // (1024 * 1024)
        except Exception:
            ram_mb = 0

    return HardwareSnapshot(
        os=f"{platform.system()} {platform.release()}",
        cpu=platform.processor() or platform.machine(),
        ram_total_mb=ram_mb,
        disk_free_mb=disk.free // (1024 * 1024),
        disk_path=str(Path(disk_path).resolve()),
        gpu=gpu,
        python_version=platform.python_version(),
        ffmpeg_available=ff_ok,
        ffmpeg_version=ff_ver,
    )


def check_vram_fit(gpu: GpuInfo | None, required_mb: int) -> dict:
    if gpu is None:
        return {"fits": False, "reason": "NO_GPU", "available_mb": 0, "required_mb": required_mb}
    if required_mb > gpu.vram_mb:
        return {"fits": False, "reason": "INSUFFICIENT_VRAM",
                "available_mb": gpu.vram_mb, "required_mb": required_mb}
    return {"fits": True, "reason": "OK",
            "available_mb": gpu.vram_mb, "required_mb": required_mb,
            "headroom_mb": gpu.vram_mb - required_mb}
