"""Who may change the chain switches and lock a study."""

import pytest
from ecrf_testkit import accounts

pytestmark = [pytest.mark.api, pytest.mark.workflow]


@pytest.mark.parametrize("who", ["builder", "monitor", "read_only", "site_coordinator", "investigator"])
def test_only_admin_and_data_manager_lock_a_study(seeded_world, who):
    assert seeded_world.lock_study(by=who).status_code == 403


class TestChainSettings:
    def test_defaults(self, seeded_world):
        body = seeded_world.draft_response()
        assert body["monitor_review_required"] is False and body["investigator_signature_required"] is True

    @pytest.mark.parametrize("who", [k for k in accounts.ALL_KEYS if k != "admin"])
    def test_only_the_admin_changes_them(self, seeded_world, who):
        assert seeded_world.as_(who).put(f"/api/admin/chain/{seeded_world.pid}",
                                         json={"monitor_review_required": True}).status_code == 403

    def test_an_unknown_study_is_not_found(self, seeded_world):
        assert seeded_world.as_("admin").put("/api/admin/chain/999999", json={"monitor_review_required": True}).status_code == 404
