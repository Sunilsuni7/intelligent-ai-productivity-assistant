import os
import platform
import psutil
from app.agent.safety import RiskLevel
from app.agent.tool_registry import register_tool
from local_agent.metrics import SystemMetricsCollector


@register_tool(
    name="get_cpu_usage",
    description="Returns the current CPU utilization percentage.",
    input_schema={"type": "object", "properties": {}},
    risk_level=RiskLevel.READ,
    requires_confirmation=False,
)
def handle_get_cpu_usage():
    try:
        usage = psutil.cpu_percent(interval=0.5)
        return f"CPU usage is {usage}%."
    except Exception:
        return "I couldn't retrieve the CPU usage right now."


@register_tool(
    name="get_memory_usage",
    description="Returns information about the system's RAM usage.",
    input_schema={"type": "object", "properties": {}},
    risk_level=RiskLevel.READ,
    requires_confirmation=False,
)
def handle_get_memory_usage():
    try:
        mem = psutil.virtual_memory()
        total_gb = mem.total / (1024 ** 3)
        used_gb = (mem.total - mem.available) / (1024 ** 3)
        avail_gb = mem.available / (1024 ** 3)
        return f"RAM usage: {used_gb:.1f} GB used, {avail_gb:.1f} GB available of {total_gb:.1f} GB ({mem.percent}%)."
    except Exception:
        return "I couldn't retrieve the memory usage right now."


@register_tool(
    name="get_disk_usage",
    description="Returns information about the available disk space on the main system drive.",
    input_schema={"type": "object", "properties": {}},
    risk_level=RiskLevel.READ,
    requires_confirmation=False,
)
def handle_get_disk_usage():
    try:
        path = "C:\\" if os.name == "nt" else "/"
        disk = psutil.disk_usage(path)
        total_gb = disk.total / (1024 ** 3)
        used_gb = disk.used / (1024 ** 3)
        free_gb = disk.free / (1024 ** 3)
        return f"Disk usage: {used_gb:.1f} GB used, {free_gb:.1f} GB free of {total_gb:.1f} GB total ({disk.percent}%)."
    except Exception:
        return "I couldn't retrieve the disk usage right now."


@register_tool(
    name="get_os_information",
    description="Returns information about the operating system.",
    input_schema={"type": "object", "properties": {}},
    risk_level=RiskLevel.READ,
    requires_confirmation=False,
)
def handle_get_os_information():
    try:
        sys_os = platform.system()
        release = platform.release()
        arch = platform.machine()
        return f"You are running {sys_os} {release} on a {arch} system."
    except Exception:
        return "I couldn't retrieve the operating system information right now."


@register_tool(
    name="get_system_information",
    description="Returns a concise summary of the system (OS, CPU, RAM, Disk).",
    input_schema={"type": "object", "properties": {}},
    risk_level=RiskLevel.READ,
    requires_confirmation=False,
)
def handle_get_system_information():
    try:
        cpu_usage = psutil.cpu_percent(interval=0.5)
        mem = psutil.virtual_memory()
        total_ram = mem.total / (1024 ** 3)
        used_ram = (mem.total - mem.available) / (1024 ** 3)
        path = "C:\\" if os.name == "nt" else "/"
        disk = psutil.disk_usage(path)
        free_disk = disk.free / (1024 ** 3)
        sys_os = platform.system()
        release = platform.release()
        arch = platform.machine()
        return (
            f"System Information:\n"
            f"- OS: {sys_os} {release} ({arch})\n"
            f"- CPU Usage: {cpu_usage}%\n"
            f"- RAM: {used_ram:.1f} GB used out of {total_ram:.1f} GB\n"
            f"- Free Disk Space: {free_disk:.1f} GB on {path}"
        )
    except Exception:
        return "I couldn't retrieve the system information right now."


@register_tool(
    name="get_system_status",
    description="Returns full live system status including CPU, RAM, Disk, Battery, Network, and Uptime.",
    input_schema={"type": "object", "properties": {}},
    risk_level=RiskLevel.READ,
    requires_confirmation=False,
)
def handle_get_system_status():
    try:
        data = SystemMetricsCollector.get_system_metrics()
        os_info = data["os"]
        cpu = data["cpu"]
        mem = data["memory"]
        disk = data["disk"]
        net = data["network"]
        return (
            f"System Status:\n"
            f"- OS: {os_info['name']} {os_info['release']} ({os_info['architecture']})\n"
            f"- CPU Usage: {cpu['percent']}%\n"
            f"- RAM: {mem['used_gb']} GB used / {mem['available_gb']} GB available of {mem['total_gb']} GB ({mem['percent']}%)\n"
            f"- Disk: {disk['free_gb']} GB free of {disk['total_gb']} GB on {disk['path']}\n"
            f"- Network: {'Connected' if net['connected'] else 'Disconnected'}\n"
            f"- Uptime: {data['uptime']['formatted']}"
        )
    except Exception:
        return "I couldn't retrieve the system status right now."


@register_tool(
    name="get_battery_status",
    description="Returns battery percentage and charging status if hardware supports it.",
    input_schema={"type": "object", "properties": {}},
    risk_level=RiskLevel.READ,
    requires_confirmation=False,
)
def handle_get_battery_status():
    data = SystemMetricsCollector.get_system_metrics()
    batt = data["battery"]
    if not batt["available"]:
        return f"Battery status unavailable: {batt['status']}."
    return f"Battery is at {batt['percent']}% ({batt['status']})."


@register_tool(
    name="list_running_processes",
    description="List currently running processes sorted by CPU or memory usage.",
    input_schema={
        "type": "object",
        "properties": {
            "sort_by": {"type": "string", "enum": ["cpu", "memory", "name", "pid"]},
            "limit": {"type": "integer", "minimum": 1, "maximum": 50},
        },
    },
    risk_level=RiskLevel.READ,
    requires_confirmation=False,
)
def handle_list_running_processes(sort_by: str = "cpu", limit: int = 10):
    res = SystemMetricsCollector.list_processes(sort_by=sort_by, limit=limit)
    lines = [
        f"- {p['name']} (PID {p['pid']}): CPU {p['cpu_percent']}%, RAM {p['memory_percent']}% ({p['memory_mb']} MB)"
        for p in res["processes"]
    ]
    header = f"Top {len(lines)} running processes (sorted by {sort_by}):"
    if res["permission_restricted_count"]:
        header += f" [{res['permission_restricted_count']} restricted]"
    return header + "\n" + ("\n".join(lines) if lines else "No processes returned.")


@register_tool(
    name="get_top_resource_consumers",
    description="Returns the top processes consuming the most memory or CPU.",
    input_schema={
        "type": "object",
        "properties": {
            "resource": {"type": "string", "enum": ["memory", "cpu"]},
            "limit": {"type": "integer", "minimum": 1, "maximum": 20},
        },
    },
    risk_level=RiskLevel.READ,
    requires_confirmation=False,
)
def handle_get_top_resource_consumers(resource: str = "memory", limit: int = 5):
    sort_by = "memory" if resource == "memory" else "cpu"
    return handle_list_running_processes(sort_by=sort_by, limit=limit)
