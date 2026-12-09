"""The annotated eCRF, and the draft preview of the paper form before the lock."""

from conftest import BGH, BUILDER, login
from test_lock_sites_data import lock_and_assign, site_client, sponsor_draft


def test_draft_and_annotated_ecrf(client, demo_accounts):
    pid = sponsor_draft()
    login(client, BUILDER)
    # Before the lock: only the draft preview, and only for the sponsor.
    assert client.get(f"/api/protocols/{pid}/pdf/blank").status_code == 409
    r = client.get(f"/api/protocols/{pid}/pdf/blank?draft=true&annotated=true")
    assert r.status_code == 200 and r.content[:4] == b"%PDF" and "annotated_ecrf" in r.headers["content-disposition"]
    lock_and_assign(pid, "BGH")
    site = site_client(BGH)
    assert site.get(f"/api/protocols/{pid}/pdf/blank?draft=true").status_code == 403
    r = site.get(f"/api/protocols/{pid}/pdf/blank?annotated=true")
    assert r.status_code == 200 and r.content[:4] == b"%PDF"
