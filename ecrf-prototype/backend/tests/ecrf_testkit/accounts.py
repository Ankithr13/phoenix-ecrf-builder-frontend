"""The demo accounts, one per role, as created by ecrf.auth.demo.seed.

Tests name a *role*, not an email, so a test reads as what it checks:
"a monitor cannot approve", not "cra@phoenix.demo gets 403"."""

from dataclasses import dataclass

PASSWORD = "demo1234"


@dataclass(frozen=True)
class Account:
    key: str            # how tests refer to it
    email: str
    role: str           # the role stored on the user row
    org_code: str       # PHX, BGH or MRC
    org_type: str       # sponsor or site


ACCOUNTS: tuple[Account, ...] = (
    Account("admin", "admin@phoenix.demo", "admin", "PHX", "sponsor"),
    Account("builder", "builder@phoenix.demo", "builder", "PHX", "sponsor"),
    Account("data_manager", "dm@phoenix.demo", "data_manager", "PHX", "sponsor"),
    Account("monitor", "cra@phoenix.demo", "monitor", "PHX", "sponsor"),
    Account("read_only", "auditor@phoenix.demo", "read_only", "PHX", "sponsor"),
    Account("investigator", "pi@bgh.demo", "investigator", "BGH", "site"),
    Account("site_coordinator", "crc@bgh.demo", "site_coordinator", "BGH", "site"),
    Account("site_data_entry", "entry@bgh.demo", "site_data_entry", "BGH", "site"),
    # A second site, to prove one site never sees another's patients.
    Account("other_site_coordinator", "crc@mrc.demo", "site_coordinator", "MRC", "site"),
    Account("other_investigator", "pi@mrc.demo", "investigator", "MRC", "site"),
)

# One branch seeds an investigator at the second site and the other does not;
# keep only the accounts this branch's seed creates.
def _seeded(all_accounts):
    from ecrf.auth import demo
    emails = {u[0] for u in demo.USERS}
    return tuple(a for a in all_accounts if a.email in emails)


ACCOUNTS = _seeded(ACCOUNTS)
BY_KEY: dict[str, Account] = {a.key: a for a in ACCOUNTS}
BY_EMAIL: dict[str, Account] = {a.email: a for a in ACCOUNTS}

SPONSOR_ROLES = ("admin", "builder", "data_manager", "monitor", "read_only")
SITE_ROLES = ("investigator", "site_coordinator", "site_data_entry")
ALL_ROLES = (*SPONSOR_ROLES, *SITE_ROLES)

# Every key, including the second site's coordinator.
ALL_KEYS = tuple(a.key for a in ACCOUNTS)

# The site the demo monitor is assigned to. Mercy is hidden from them.
MONITOR_SITES = ("BGH",)
SITE_CODES = ("BGH", "MRC")


def email(key: str) -> str:
    return BY_KEY[key].email


def role_of(key: str) -> str:
    return BY_KEY[key].role


def keys_with_role(role: str) -> tuple[str, ...]:
    return tuple(a.key for a in ACCOUNTS if a.role == role)


def sponsor_keys() -> tuple[str, ...]:
    return tuple(a.key for a in ACCOUNTS if a.org_type == "sponsor")


def site_keys() -> tuple[str, ...]:
    return tuple(a.key for a in ACCOUNTS if a.org_type == "site")


def max_login_failures() -> int:
    """How many wrong passwords lock an email. A constant on one branch, a
    setting on the other (0 switches the lockout off)."""
    from ecrf.auth import sessions
    from ecrf.config import config
    fixed = getattr(sessions, "_MAX_FAILURES", None)
    return fixed if fixed is not None else config.login_max_failures
