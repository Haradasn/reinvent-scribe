"""Is the PC on mains power? High-quality transcription waits for it."""
import ctypes
import subprocess
import sys
from pathlib import Path


def on_ac_power() -> bool:
    """True on mains power, or when it cannot be told (a desktop has no battery)."""
    try:
        if sys.platform == "darwin":
            out = subprocess.run(["pmset", "-g", "batt"], capture_output=True,
                                 text=True, timeout=5).stdout
            return "Battery Power" not in out
        if sys.platform == "win32":
            class Status(ctypes.Structure):
                _fields_ = [("ACLineStatus", ctypes.c_byte), ("BatteryFlag", ctypes.c_byte),
                            ("BatteryLifePercent", ctypes.c_byte), ("Reserved1", ctypes.c_byte),
                            ("BatteryLifeTime", ctypes.c_ulong), ("BatteryFullLifeTime", ctypes.c_ulong)]
            st = Status()
            if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(st)):
                return st.ACLineStatus != 0  # 0 = battery, 1 = mains, 255 = unknown
            return True
        supplies = list(Path("/sys/class/power_supply").glob("*/online"))
        return not supplies or any(p.read_text().strip() == "1" for p in supplies)
    except Exception:
        return True
