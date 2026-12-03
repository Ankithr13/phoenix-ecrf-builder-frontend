"""A study whose form is not locked has nothing to export."""

import pytest

from ecrf import export
from ecrf.storage import db

pytestmark = [pytest.mark.api, pytest.mark.feature]


def test_an_unlocked_form_is_refused(draft_world):
    with db.session() as s, pytest.raises(LookupError, match="not locked"):
        export.load(s, draft_world.pid)


def test_the_command_line_says_so(draft_world, capsys):
    assert export.main(["odm", "--protocol", str(draft_world.pid)]) == 1
    assert "not locked" in capsys.readouterr().err
