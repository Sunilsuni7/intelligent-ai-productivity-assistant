import os
import platform
import socket
import time
from datetime import datetime, timezone
from typing import Any, Dict, List

import psutil


def _format_uptime(seconds: int) -> str:
    days, rem = divmod(max(0, int(seconds)), 86400)
    hours, rem = divmod(rem, 3600)
    minutes, _ = divmod(rem, 60)
    parts = []
    if days:
        parts.append(f"{days}d")
    if hours or days:
        parts.append(f"{hours}h")
    parts.append(f"{minutes}m")
    return " ".join(parts)


class SystemMetricsCollector:
    """Collects non-sensitive local OS hardware, network, battery, and process telemetry."""

    @staticmethod
    def get_system_metrics() -> Dict[str, Any]:
        warnings: List[str] = []

        # OS info
        os_name = platform.system() or "Unknown"
        os_release = platform.release() or ""
        os_version = platform.version() or ""
        arch = platform.machine() or ""
        processor = platform.processor() or "Unknown"

        # CPU
        try:
            cpu_percent = round(float(psutil.cpu_percent(interval=0.2)), 1)
            cpu_logical = psutil.cpu_count(logical=True) or 0
            cpu_physical = psutil.cpu_count(logical=False) or cpu_logical
        except Exception as exc:
            cpu_percent = None
            cpu_logical = 0
            cpu_physical = 0
            warnings.append(f"CPU telemetry unavailable: {exc}")

        # RAM
        try:
            mem = psutil.virtual_memory()
            ram_total_gb = round(mem.total / (1024 ** 3), 2)
            ram_available_gb = round(mem.available / (1024 ** 3), 2)
            ram_used_gb = round((mem.total - mem.available) / (1024 ** 3), 2)
            ram_percent = round(float(mem.percent), 1)
        except Exception as exc:
            ram_total_gb = ram_available_gb = ram_used_gb = ram_percent = None
            warnings.append(f"Memory telemetry unavailable: {exc}")

        # Disk
        disk_path = "C:\\" if os.name == "nt" else "/"
        try:
            disk = psutil.disk_usage(disk_path)
            disk_total_gb = round(disk.total / (1024 ** 3), 2)
            disk_used_gb = round(disk.used / (1024 ** 3), 2)
            disk_free_gb = round(disk.free / (1024 ** 3), 2)
            disk_percent = round(float(disk.percent), 1)
        except Exception as exc:
            disk_total_gb = disk_used_gb = disk_free_gb = disk_percent = None
            warnings.append(f"Disk telemetry unavailable: {exc}")

        # Battery (optional on desktops/VMs)
        battery_info: Dict[str, Any] = {
            "available": False,
            "percent": None,
            "power_plugged": None,
            "secs_left": None,
            "status": "No battery detected",
        }
        try:
            batt = psutil.sensors_battery()
            if batt is not None:
                pct = round(float(batt.percent), 1)
                plugged = bool(batt.power_plugged)
                battery_info = {
                    "available": True,
                    "percent": pct,
                    "power_plugged": plugged,
                    "secs_left": batt.secsleft if isinstance(batt.secsleft, int) and batt.secsleft >= 0 else None,
                    "status": "Charging / Plugged In" if plugged else "On Battery",
                }
        except Exception:
            battery_info["status"] = "Battery telemetry unsupported"

        # Uptime
        try:
            boot_ts = psutil.boot_time()
            uptime_seconds = max(0, int(time.time() - boot_ts))
            uptime_formatted = _format_uptime(uptime_seconds)
        except Exception:
            uptime_seconds = 0
            uptime_formatted = "Unavailable"

        # Network
        net_connected = False
        active_interfaces: List[str] = []
        bytes_sent_mb = 0.0
        bytes_recv_mb = 0.0
        try:
            stats = psutil.net_if_stats()
            for iface, st in stats.items():
                if st.isup and not iface.lower().startswith("loopback"):
                    active_interfaces.append(iface)
            net_connected = len(active_interfaces) > 0
            counters = psutil.net_io_counters()
            if counters:
                bytes_sent_mb = round(counters.bytes_sent / (1024 ** 2), 2)
                bytes_recv_mb = round(counters.bytes_recv / (1024 ** 2), 2)
        except Exception as exc:
            warnings.append(f"Network telemetry unavailable: {exc}")

        return {
            "collected_at": datetime.now(timezone.utc).isoformat(),
            "os": {
                "name": os_name,
                "release": os_release,
                "version": os_version,
                "architecture": arch,
                "processor": processor,
                "hostname": socket.gethostname(),
            },
            "cpu": {
                "percent": cpu_percent,
                "logical_cores": cpu_logical,
                "physical_cores": cpu_physical,
            },
            "memory": {
                "percent": ram_percent,
                "used_gb": ram_used_gb,
                "available_gb": ram_available_gb,
                "total_gb": ram_total_gb,
            },
            "disk": {
                "path": disk_path,
                "percent": disk_percent,
                "used_gb": disk_used_gb,
                "free_gb": disk_free_gb,
                "total_gb": disk_total_gb,
            },
            "battery": battery_info,
            "uptime": {
                "seconds": uptime_seconds,
                "formatted": uptime_formatted,
            },
            "network": {
                "connected": net_connected,
                "active_interfaces": active_interfaces[:6],
                "bytes_sent_mb": bytes_sent_mb,
                "bytes_recv_mb": bytes_recv_mb,
            },
            "warnings": warnings,
        }

    @staticmethod
    def list_processes(
        search: str = "",
        sort_by: str = "cpu",
        limit: int = 50,
        high_cpu_threshold: float = 25.0,
        high_mem_threshold: float = 10.0,
    ) -> Dict[str, Any]:
        processes: List[Dict[str, Any]] = []
        permission_restricted_count = 0
        search_lower = (search or "").strip().lower()

        attrs = ["pid", "name", "cpu_percent", "memory_percent", "memory_info", "status", "create_time"]
        for proc in psutil.process_iter(attrs=attrs):
            try:
                info = proc.info
                pid = info.get("pid")
                name = info.get("name") or f"pid-{pid}"
                if search_lower and search_lower not in name.lower() and search_lower not in str(pid):
                    continue

                cpu_pct = round(float(info.get("cpu_percent") or 0.0), 1)
                mem_pct = round(float(info.get("memory_percent") or 0.0), 1)
                mem_info = info.get("memory_info")
                mem_mb = round(mem_info.rss / (1024 ** 2), 1) if mem_info else 0.0
                ctime = info.get("create_time")
                start_time = (
                    datetime.fromtimestamp(ctime, tz=timezone.utc).isoformat()
                    if ctime
                    else None
                )
                is_high = cpu_pct >= high_cpu_threshold or mem_pct >= high_mem_threshold

                processes.append(
                    {
                        "pid": pid,
                        "name": name,
                        "cpu_percent": cpu_pct,
                        "memory_percent": mem_pct,
                        "memory_mb": mem_mb,
                        "status": info.get("status") or "unknown",
                        "start_time": start_time,
                        "high_resource": is_high,
                        "restricted": False,
                    }
                )
            except psutil.AccessDenied:
                permission_restricted_count += 1
            except (psutil.NoSuchProcess, psutil.ZombieProcess):
                continue

        sort_key = (sort_by or "cpu").lower()
        if sort_key == "memory":
            processes.sort(key=lambda p: (p["memory_percent"], p["memory_mb"]), reverse=True)
        elif sort_key == "name":
            processes.sort(key=lambda p: p["name"].lower())
        elif sort_key == "pid":
            processes.sort(key=lambda p: p["pid"])
        else:
            processes.sort(key=lambda p: (p["cpu_percent"], p["memory_percent"]), reverse=True)

        bounded_limit = max(1, min(int(limit or 50), 200))
        return {
            "collected_at": datetime.now(timezone.utc).isoformat(),
            "total_inspected": len(processes),
            "permission_restricted_count": permission_restricted_count,
            "processes": processes[:bounded_limit],
        }
