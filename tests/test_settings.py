"""Tests for Waypoint's per-profile settings. No Anki needed.   Run:  python3 tests/test_settings.py"""
import json, os, sys, tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "addon"))
import settings

DEFAULTS = {"bank_language": "es", "managed_decks": [], "source_decks": {}, "filler_words": ["eh", "ja", "je"],
            "dictionary_url": "https://dle.rae.es/{lemma}", "dictionary_name": "RAE", "word_weight": 1.0}


def test_a_profile_without_its_own_file_uses_the_shared_configuration():
    with tempfile.TemporaryDirectory() as d:
        assert settings.load(os.path.join(d, "settings.json")) == {}
    conf = settings.merged(DEFAULTS, {"managed_decks": ["Series"], "word_weight": 2.0}, {})
    assert conf["managed_decks"] == ["Series"] and conf["word_weight"] == 2.0 and conf["bank_language"] == "es"


def test_what_a_profile_saved_wins_over_the_shared_configuration():
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "settings.json")
        settings.save(path, {"managed_decks": ["Séries"], "bank_language": "fr", "word_weight": 9, "junk": 1})
        own = settings.load(path)
        assert own == {"managed_decks": ["Séries"], "bank_language": "fr"}     # only a profile's own keys are kept
        conf = settings.merged(DEFAULTS, {"managed_decks": ["Series"], "word_weight": 2.0}, own)
        assert conf["managed_decks"] == ["Séries"] and conf["bank_language"] == "fr" and conf["word_weight"] == 2.0


def test_saving_again_is_read_back_at_once():
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "settings.json")
        settings.save(path, {"bank_language": "fr"})
        assert settings.load(path)["bank_language"] == "fr"
        settings.save(path, {"bank_language": "es", "managed_decks": ["A much longer deck name"]})
        assert settings.load(path)["bank_language"] == "es"


def test_a_damaged_file_is_treated_as_no_settings():
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "settings.json")
        open(path, "w").write("{not json")
        assert settings.load(path) == {}


def test_sounds_and_dictionary_follow_the_language_while_left_at_their_defaults():
    conf = settings.merged(DEFAULTS, {}, {"bank_language": "fr"})
    assert "je" not in conf["filler_words"] and "euh" in conf["filler_words"]
    assert conf["dictionary_name"] == "Wiktionnaire" and "{lemma}" in conf["dictionary_url"]
    spanish = settings.merged(DEFAULTS, {}, {"bank_language": "es"})
    assert spanish["filler_words"] == DEFAULTS["filler_words"] and spanish["dictionary_name"] == "RAE"


def test_a_german_profile_gets_german_sounds_and_a_german_dictionary():
    conf = settings.merged(DEFAULTS, {}, {"bank_language": "de"})
    assert "ja" not in conf["filler_words"] and "je" not in conf["filler_words"] and "eh" not in conf["filler_words"]
    assert "ähm" in conf["filler_words"] and "tja" in conf["filler_words"]
    assert conf["dictionary_name"] == "DWDS" and conf["dictionary_url"] == "https://www.dwds.de/wb/{lemma}"


def test_a_list_or_dictionary_changed_by_hand_is_kept_whatever_the_language():
    shared = {"filler_words": ["mm"], "dictionary_url": "https://example.org/{lemma}", "dictionary_name": "Mine"}
    conf = settings.merged(DEFAULTS, shared, {"bank_language": "fr"})
    assert conf["filler_words"] == ["mm"] and conf["dictionary_name"] == "Mine"


def test_decks_from_another_profile_are_not_here():
    conf = {"managed_decks": ["002. SRS Staging"], "source_decks": {"001. Français::Assimil": "Expression"}}
    assert settings.decks_here(conf, ["Default", "Spanish Cards"]) == []
    assert settings.decks_here(conf, ["Default", "002. SRS Staging"]) == ["002. SRS Staging"]


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_")]
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print("ok    ", name)
        except AssertionError as e:
            failed += 1
            print("FAILED", name, e)
    print("%d passed, %d failed" % (len(tests) - failed, failed))
    sys.exit(1 if failed else 0)
