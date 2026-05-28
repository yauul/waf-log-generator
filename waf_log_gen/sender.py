import socket
import platform
from datetime import datetime, timezone


# RFC 5424 facility/severity PRI values
# facility: local0 (16) for traffic, local1 (17) for waf
# severity: informational (6) for traffic, warning (4) for waf
_PRI = {
    "traffic": (16 * 8) + 6,   # 134
    "waf":     (17 * 8) + 4,   # 140
}

_HOSTNAME = platform.node() or "waf-simulator"
_APP_NAME = "waf-log-gen"


def _to_kv(log: dict) -> str:
    parts = []
    for key, value in log.items():
        if isinstance(value, int):
            parts.append(f"{key}={value}")
        else:
            escaped = str(value).replace('"', '\\"')
            parts.append(f'{key}="{escaped}"')
    return " ".join(parts)


class SyslogSender:
    def __init__(self, host: str, port: int):
        self.host = host
        self.port = port
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def send(self, log: dict) -> None:
        log_type = log.get("log_type", "traffic")
        pri = _PRI.get(log_type, _PRI["traffic"])
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
        msg_id = log_type.upper()
        payload = _to_kv(log)

        syslog_msg = f"<{pri}>1 {timestamp} {_HOSTNAME} {_APP_NAME} - {msg_id} - {payload}"
        self._sock.sendto(syslog_msg.encode("utf-8"), (self.host, self.port))

    def close(self) -> None:
        self._sock.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
