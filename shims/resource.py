RLIMIT_NOFILE = 7
RLIM_INFINITY = 2**63 - 1


def setrlimit(_resource: int, _limits: tuple[int, int]) -> None:
    return None


def getrlimit(_resource: int) -> tuple[int, int]:
    return (RLIM_INFINITY, RLIM_INFINITY)
