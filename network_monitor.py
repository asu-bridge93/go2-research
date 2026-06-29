import subprocess
import time
import re
from collections import deque


class NetworkMonitor:
    def __init__(self, target_ip="192.168.123.161"):
        self.target_ip = target_ip
        self.rtts = deque(maxlen=20)
        self.success = 0
        self.fail = 0

    def ping_once(self):
        try:
            result = subprocess.run(
                ["ping", "-c", "1", "-W", "1000", self.target_ip],
                capture_output=True,
                text=True,
                timeout=2
            )

            if result.returncode != 0:
                self.fail += 1
                return None

            match = re.search(r"time=([\d.]+)\s*ms", result.stdout)
            if not match:
                self.fail += 1
                return None

            rtt = float(match.group(1))
            self.rtts.append(rtt)
            self.success += 1
            return rtt

        except Exception:
            self.fail += 1
            return None

    def get_status(self):
        rtt = self.ping_once()

        if len(self.rtts) >= 2:
            jitter = max(self.rtts) - min(self.rtts)
        else:
            jitter = 0

        total = self.success + self.fail
        loss = 0 if total == 0 else round((self.fail / total) * 100, 1)

        if rtt is None:
            status = "Lost"
        elif rtt < 30 and loss < 5:
            status = "Good"
        elif rtt < 100:
            status = "Warning"
        else:
            status = "Poor"

        return {
            "target": self.target_ip,
            "rtt": "-" if rtt is None else f"{rtt:.1f} ms",
            "jitter": f"{jitter:.1f} ms",
            "loss": f"{loss} %",
            "quality": status
        }