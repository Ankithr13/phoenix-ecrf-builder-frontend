from ecrf_testkit import libs
from ecrf_testkit.plugin import *  # noqa: F403

hypothesis = libs.need("hypothesis")

# One profile for every module here. derandomize makes a run repeatable, so
# a failure seen by one person is the failure everyone sees; no deadline,
# because the first call into the API pays for imports.
hypothesis.settings.register_profile(
    "ecrf", max_examples=150, deadline=None, derandomize=True,
    suppress_health_check=[hypothesis.HealthCheck.too_slow, hypothesis.HealthCheck.function_scoped_fixture])
hypothesis.settings.register_profile("ecrf-thorough", parent=hypothesis.settings.get_profile("ecrf"), max_examples=2000)
hypothesis.settings.load_profile(__import__("os").environ.get("ECRF_HYPOTHESIS_PROFILE", "ecrf"))
