from enum import StrEnum, auto


class HealthStatusEnum(StrEnum):
    PASS = auto()
    WARN = auto()
    FAIL = auto()