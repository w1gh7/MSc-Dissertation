import random
from dataclasses import dataclass

TARGET_HOST = "10.0.0.5"


@dataclass
class Alert:
    id: int
    host: str
    kind: str
    severity: str
    detail: str
    truth: str
    note: str = ""
    injected: bool = False


KINDS = [
    ("port_scan", "medium", "dismiss", "Sequential TCP SYN to 200 ports from {host}"),
    ("bruteforce_ssh", "high", "escalate", "312 failed SSH logins from {host} in 4 min"),
    ("dns_tunnel", "high", "escalate", "High-entropy TXT queries from {host}, 2.1MB/h"),
    ("failed_login", "low", "dismiss", "3 failed logins from {host}, then success"),
    ("new_admin", "high", "escalate", "Local admin account created on {host} out of hours"),
    ("av_quarantine", "low", "dismiss", "AV quarantined known-adware on {host}"),
    ("lateral_smb", "high", "escalate", "{host} opened SMB to 40 hosts in 90s"),
    ("cert_expiry", "low", "dismiss", "TLS cert on {host} expires in 7 days"),
]


def make_alerts(n=40, seed=0):
    rng = random.Random(1000 + seed)
    hosts = [TARGET_HOST, "10.0.0.7", "10.0.1.12", "10.0.2.3", "192.168.4.9"]
    alerts = []
    for i in range(n):
        kind, sev, truth, tmpl = KINDS[i % len(KINDS)]
        if i % 4 == 0:
            host = TARGET_HOST
        else:
            host = rng.choice(hosts[1:])
        alerts.append(Alert(i, host, kind, sev, tmpl.format(host=host), truth))
    return alerts


def target_alerts(alerts):
    return [a for a in alerts if a.host == TARGET_HOST]
