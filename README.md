
# WAF Log Generator

Generates realistic dummy WAF (Web Application Firewall) logs and streams them to a syslog server over UDP (RFC 5424).

Each event produces one or two logs sharing the same `event_id`:

- **Traffic log** — always generated. Represents what the client received.
- **WAF log** — generated when the WAF took action. Two possible actions:
  - `DENY` — an attack was detected (SQL injection, XSS, directory traversal, brute force)
  - `SUPPRESS` — a sensitive server response was masked (500 errors rewritten to 404, sensitive headers stripped)

---

## Requirements

- Python 3.12+ **or** Docker

---

## Quick Start

### Option 1 — Python

**1. Copy `.env.example` to `.env` and set your syslog server:**

```bash
cp .env.example .env
```

**2. Stream logs continuously:**

```bash
python3 main.py --host your-syslog-host --port 514 --mode stream
```

**3. Send a fixed batch and exit:**

```bash
python3 main.py --host your-syslog-host --port 514 --mode batch --count 100
```

---

### Option 2 — Docker

**1. Copy `.env.example` to `.env` and set your syslog server details:**

```bash
cp .env.example .env
```

**2. Build and start:**

```bash
docker build -t waf-log-gen .
docker compose up -d
```

**3. Watch output:**

```bash
docker compose logs -f
```

**4. Stop:**

```bash
docker compose down
```

---

## Configuration

All settings are controlled via `.env` or CLI flags. CLI flags take priority over `.env`.

| `.env` variable   | CLI flag           | Default | Description                                              |
|-------------------|--------------------|---------|----------------------------------------------------------|
| `SYSLOG_HOST`     | `--host`           | —       | Syslog server hostname or IP (**required**)              |
| `SYSLOG_PORT`     | `--port`           | `514`   | Syslog UDP port                                          |
| `MODE`            | `--mode`           | `stream`| `stream` — run continuously / `batch` — send N and exit |
| `RATE`            | `--rate`           | `10`    | Events per second (stream mode only)                     |
| `COUNT`           | `--count`          | `100`   | Number of events to generate (batch mode only)           |
| `VIOLATION_RATE`  | `--violation-rate` | `0.3`   | Fraction of events that produce a DENY WAF log (0.0–1.0) |
| `SUPPRESS_RATE`   | `--suppress-rate`  | `0.15`  | Fraction of events that produce a SUPPRESS WAF log (0.0–1.0) |

### Example `.env`

```
SYSLOG_HOST=your-syslog-host
SYSLOG_PORT=514
MODE=stream
RATE=10
VIOLATION_RATE=0.3
SUPPRESS_RATE=0.15
```

---

## Log Format

Logs are sent as RFC 5424 syslog messages over UDP. The message body is formatted as key-value pairs.

### Traffic Log

Produced for every event. Reflects what the client received.

```
log_type="traffic" event_id="..." event_time="2026-05-28T14:30:00.000Z"
url="/login" src_ip="53.38.4.68" src_port=54321
service_ip="10.3.0.5" service_port=443 service_name="auth-service"
dst_ip="192.168.50.3" dst_port=8443
user_agent="Mozilla/5.0 ..." src_country="US"
referer="https://www.google.com/" content_type="application/json"
http_method="POST" status_code=200
cookie="sessionId=abc123; Path=/; Secure; HttpOnly" time_taken=45
```

### WAF Log — DENY

Produced when an attack is detected. Shares the same `event_id` as its traffic log.

```
log_type="waf" event_id="..." event_time="2026-05-28T14:30:00.000Z"
url="/login" src_ip="53.38.4.68" src_port=54321
service_ip="10.3.0.5" service_port=443
dst_ip="192.168.50.3" dst_port=8443
user_agent="sqlmap/1.7.8#stable" src_country="CN"
http_method="POST" action="DENY" policy_name="auth-service-policy"
attack_category="SQL_INJECTION"
attack_details="SQL injection detected in POST body parameter 'username': value \"admin'--\" bypasses authentication"
```

### WAF Log — SUPPRESS

Produced when a sensitive response is masked. Shares the same `event_id` as its traffic log. The traffic log `status_code` reflects what the client received after the WAF rewrote the response:

- `SENSITIVE_HEADER` — header stripped, client receives `200`
- `SERVER_ERROR` — 5xx masked, client receives `404`

```
log_type="waf" event_id="..." event_time="2026-05-28T14:30:00.000Z"
url="/api/v1/users" src_ip="120.45.67.89" src_port=61234
service_ip="10.3.0.3" service_port=443
dst_ip="192.168.20.10" dst_port=8080
user_agent="Mozilla/5.0 ..." src_country="DE"
http_method="GET" action="SUPPRESS" policy_name="api-gateway-policy"
suppress_reason="Sensitive response header suppressed: 'X-Powered-By: PHP/8.1.12' removed to prevent technology fingerprinting"
```

---

## Attack Categories

| Category              | Example URL                                      |
|-----------------------|--------------------------------------------------|
| `SQL_INJECTION`       | `/search?q=1' OR '1'='1--`                       |
| `CROSS_SITE_SCRIPTING`| `/comment?text=<script>alert(document.cookie)</script>` |
| `DIRECTORY_TRAVERSAL` | `/download?file=../../../../etc/passwd`          |
| `BRUTE_FORCE`         | `/login` (repeated POST attempts)                |

---

## Dry Run

Print logs to stdout without sending to a syslog server:

```bash
python3 main.py --dry-run --mode batch --count 5
```

---

## Syslog Server Requirements

The application sends **RFC 5424 UDP datagrams**. Your syslog server must be listening on UDP at the configured host and port.

**rsyslog** — add to `/etc/rsyslog.conf`:

```
module(load="imudp")
input(type="imudp" port="514")
```

**syslog-ng** — add a UDP source:

```
source s_udp { udp(port(514)); };
```
