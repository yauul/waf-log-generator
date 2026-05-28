import random
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Literal, Optional

from .data import (
    SERVICES, COUNTRIES, HTTP_METHODS_WEIGHTED, CONTENT_TYPES,
    STATUS_CODES_NORMAL,
    USER_AGENTS_LEGITIMATE, USER_AGENTS_MALICIOUS, USER_AGENT_UNKNOWN,
    REFERERS, COOKIES, NORMAL_URLS,
    ATTACK_SCENARIOS, ALL_ATTACK_CATEGORIES,
    SUPPRESS_SCENARIOS,
    AttackScenario, SuppressScenario, Service,
)

# 30 legitimate + 5 malicious + 1 unknown
_ALL_USER_AGENTS = USER_AGENTS_LEGITIMATE + USER_AGENTS_MALICIOUS + [USER_AGENT_UNKNOWN]

WafAction = Literal["DENY", "SUPPRESS"]


def _rand_public_ipv4() -> str:
    while True:
        octets = [random.randint(1, 254) for _ in range(4)]
        if octets[0] in (10, 127):
            continue
        if octets[0] == 172 and 16 <= octets[1] <= 31:
            continue
        if octets[0] == 192 and octets[1] == 168:
            continue
        return ".".join(str(o) for o in octets)


@dataclass
class EventContext:
    event_id: str
    event_time: datetime
    src_ip: str
    src_port: int
    service: Service
    dst_ip: str
    dst_port: int
    user_agent: str
    src_country: str
    http_method: str
    # waf_action is None for clean events, "DENY" for attacks, "SUPPRESS" for response masking
    waf_action: Optional[WafAction]
    attack_scenario: Optional[AttackScenario]
    suppress_scenario: Optional[SuppressScenario]
    url: str
    status_code: int
    referer: str
    content_type: str
    cookie: str
    time_taken: int


class EventGenerator:
    def __init__(self, violation_rate: float = 0.3, suppress_rate: float = 0.15):
        if violation_rate + suppress_rate > 1.0:
            raise ValueError(
                f"violation_rate ({violation_rate}) + suppress_rate ({suppress_rate}) must not exceed 1.0"
            )
        self.violation_rate = violation_rate
        self.suppress_rate = suppress_rate

    def generate_event(self) -> list[dict]:
        ctx = self._build_context()
        logs = [self._build_traffic_log(ctx)]
        if ctx.waf_action is not None:
            logs.append(self._build_waf_log(ctx))
        return logs

    def _build_context(self) -> EventContext:
        roll = random.random()
        service = random.choice(SERVICES)

        if roll < self.violation_rate:
            # DENY: attack detected
            category = random.choice(ALL_ATTACK_CATEGORIES)
            attack = random.choice(ATTACK_SCENARIOS[category])
            suppress = None
            waf_action: Optional[WafAction] = "DENY"
            url = attack.url
            http_method = attack.method
            status_code = attack.status_code
        elif roll < self.violation_rate + self.suppress_rate:
            # SUPPRESS: WAF masks a sensitive response
            attack = None
            suppress = random.choice(SUPPRESS_SCENARIOS)
            waf_action = "SUPPRESS"
            url = random.choice(NORMAL_URLS)
            http_method = random.choice(HTTP_METHODS_WEIGHTED)
            status_code = suppress.client_status_code
        else:
            # Clean: no WAF action
            attack = None
            suppress = None
            waf_action = None
            url = random.choice(NORMAL_URLS)
            http_method = random.choice(HTTP_METHODS_WEIGHTED)
            status_code = random.choice(STATUS_CODES_NORMAL)

        return EventContext(
            event_id=str(uuid.uuid4()),
            event_time=datetime.now(timezone.utc),
            src_ip=_rand_public_ipv4(),
            src_port=random.randint(49152, 65535),
            service=service,
            dst_ip=service.dst_ip,
            dst_port=service.dst_port,
            user_agent=random.choice(_ALL_USER_AGENTS),
            src_country=random.choice(COUNTRIES),
            http_method=http_method,
            waf_action=waf_action,
            attack_scenario=attack,
            suppress_scenario=suppress,
            url=url,
            status_code=status_code,
            referer=random.choice(REFERERS),
            content_type=random.choice(CONTENT_TYPES),
            cookie=random.choice(COOKIES),
            time_taken=random.randint(1, 3000),
        )

    def _build_traffic_log(self, ctx: EventContext) -> dict:
        return {
            "log_type": "traffic",
            "event_id": ctx.event_id,
            "event_time": ctx.event_time.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z",
            "url": ctx.url,
            "src_ip": ctx.src_ip,
            "src_port": ctx.src_port,
            "service_ip": ctx.service.ip,
            "service_port": ctx.service.port,
            "service_name": ctx.service.name,
            "dst_ip": ctx.dst_ip,
            "dst_port": ctx.dst_port,
            "user_agent": ctx.user_agent,
            "src_country": ctx.src_country,
            "referer": ctx.referer,
            "content_type": ctx.content_type,
            "http_method": ctx.http_method,
            "status_code": ctx.status_code,
            "cookie": ctx.cookie,
            "time_taken": ctx.time_taken,
        }

    def _build_waf_log(self, ctx: EventContext) -> dict:
        base = {
            "log_type": "waf",
            "event_id": ctx.event_id,
            "event_time": ctx.event_time.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z",
            "url": ctx.url,
            "src_ip": ctx.src_ip,
            "src_port": ctx.src_port,
            "service_ip": ctx.service.ip,
            "service_port": ctx.service.port,
            "dst_ip": ctx.dst_ip,
            "dst_port": ctx.dst_port,
            "user_agent": ctx.user_agent,
            "src_country": ctx.src_country,
            "http_method": ctx.http_method,
            "action": ctx.waf_action,
            "policy_name": f"{ctx.service.name}-policy",
        }

        if ctx.waf_action == "DENY":
            scenario = ctx.attack_scenario
            base["attack_category"] = scenario.category
            base["attack_details"] = scenario.get_details()
        elif ctx.waf_action == "SUPPRESS":
            base["suppress_reason"] = ctx.suppress_scenario.suppress_reason

        return base
