from greetings import config


def test_defaults_when_absent():
    assert config.delivery({})["souljournal"] == {"at": "22:30"}
    assert config.chances({})["pool_send"] == 0.5
    assert config.counts({})["souljournal_min"] == 2


def test_partial_override_keeps_other_keys():
    cfg = {"chances": {"pool_send": 0.9}}
    ch = config.chances(cfg)
    assert ch["pool_send"] == 0.9 and ch["morning_image"] == 0.15


def test_owned_ids():
    assert "greeting_pool" in config.OWNED_IDS and "morning" in config.OWNED_IDS
