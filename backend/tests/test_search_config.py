def test_visual_term_lanes_override_is_a_checked_tuple():
    import pytest

    from scenepeek.search.config import SearchConfig

    c = SearchConfig().with_overrides({"visual_term_lanes": ["visual", "dense"]})
    assert c.visual_term_lanes == ("visual", "dense")
    assert c.to_dict()["visual_term_lanes"] == ("visual", "dense")
    with pytest.raises(KeyError):
        SearchConfig().with_overrides({"visual_term_lanes": ["nope"]})
