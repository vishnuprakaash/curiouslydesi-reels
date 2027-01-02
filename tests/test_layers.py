import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "blender3d"))
import pytest
import realism_layers as RL


def test_canonical_order_whatever_the_spec_order():
    plan = RL.parse(["grade", "wet", {"id": "fog", "preset": "monsoon"}, "bloom"])
    assert [i for i, _ in plan] == ["wet", "fog", "bloom", "grade"]


def test_skip_and_unlisted_layers_are_dropped():
    plan = RL.parse(["wet", {"id": "ripples", "skip": True}, "volumetric"])
    assert [i for i, _ in plan] == ["wet", "volumetric"]


def test_params_override_defaults():
    (lid, p), = RL.parse([{"id": "volumetric", "vol_density": 0.01}])
    assert p["vol_density"] == 0.01 and p["near"] == RL.DEFAULTS["volumetric"]["near"]


def test_unknown_layer_is_an_error():
    with pytest.raises(ValueError):
        RL.parse(["glitter"])


def test_order_matches_the_brief():
    assert RL.ORDER == ["wet", "instancing", "pbr", "lights", "fog", "bloom", "ripples", "volumetric", "grade"]
