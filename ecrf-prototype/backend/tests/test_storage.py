"""Versions are append only: saving never edits an existing row."""

from sqlalchemy import select

from ecrf.storage import db
from ecrf.storage.models import ECRFVersion, Organisation, Protocol


def test_save_version_appends():
    # The schema comes from the migrations, applied once by conftest.py.
    with db.session() as s:
        org = Organisation(name="Storage test sponsor", type="sponsor", code="STO")
        s.add(org)
        s.flush()
        p = Protocol(name="storage test", filename="storage-test.pdf", text_hash="h" * 64,
                     normalised="text", sections=[], pages=1, tokens_estimate=1,
                     uploaded_by="test", org_id=org.id)
        s.add(p)
        s.flush()
        v1 = db.save_version(s, p, {"n": 1}, "test", note="first")
        v2 = db.save_version(s, p, {"n": 2}, "test", note="second")
        assert (v1.version, v2.version) == (1, 2)
        rows = s.scalars(select(ECRFVersion).where(ECRFVersion.protocol_id == p.id)
                         .order_by(ECRFVersion.version)).all()
        assert [r.content["n"] for r in rows] == [1, 2]
        assert db.latest_version(s, p.id).version == 2
