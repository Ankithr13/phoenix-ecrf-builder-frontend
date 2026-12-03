"""Every read route answers in the pinned shape, for every account allowed to read it."""

import pytest
from ecrf_testkit import accounts, cases, libs

jsonschema = libs.need("jsonschema")

pytestmark = [pytest.mark.api, pytest.mark.contract, pytest.mark.golden]

SHAPES = cases.read_json(__file__, "response_shapes.json")
PAIRS = [(path, who) for path in sorted(SHAPES) for who in accounts.ALL_KEYS]


@pytest.fixture(scope="module")
def study(seeded_world):
    obs = seeded_world.row("BGH-001", "Screening", "Weight")
    seeded_world.raise_query(obs["id"], "Please confirm this weight")
    return seeded_world


@pytest.mark.parametrize("path,who", PAIRS, ids=[f"{w}:{p}" for p, w in PAIRS])
def test_shape(study, path, who):
    r = study.as_(who).get(path.replace("{pid}", str(study.pid)))
    if r.status_code in (403, 404):
        pytest.skip(f"{who} may not read {path}")
    assert r.status_code == 200
    jsonschema.validate(r.json(), SHAPES[path]["schema"])


@pytest.mark.parametrize("path", sorted(SHAPES))
def test_the_recorded_account_can_still_read_it(study, path):
    who = SHAPES[path]["asked_as"]
    assert study.as_(who).get(path.replace("{pid}", str(study.pid))).status_code == 200


@pytest.mark.parametrize("path", sorted(SHAPES))
def test_schema_is_a_valid_json_schema(path):
    jsonschema.Draft202012Validator.check_schema(SHAPES[path]["schema"])


@pytest.mark.parametrize("path", sorted(SHAPES))
def test_reads_are_json(study, path):
    r = study.as_(SHAPES[path]["asked_as"]).get(path.replace("{pid}", str(study.pid)))
    assert r.headers["content-type"].startswith("application/json")


def test_shape_helper_marks_missing_keys_optional():
    gen = cases.generator(__file__)
    schema = gen.shape([{"a": 1, "b": "x"}, {"a": 2.5}])
    assert schema["items"]["required"] == ["a"]
    assert schema["items"]["properties"]["a"]["type"] == "number"
    jsonschema.validate([{"a": 3}], schema)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate([{"b": "only"}], schema)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate([{"a": 1, "c": "new key"}], schema)


def test_shape_helper_allows_null_where_null_was_seen():
    gen = cases.generator(__file__)
    schema = gen.shape([{"a": None}, {"a": "text"}])
    assert schema["items"]["properties"]["a"]["type"] == ["null", "string"]
