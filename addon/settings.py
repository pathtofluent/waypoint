"""PathToFluent Waypoint - settings per Anki profile. Pure Python, no Anki imports.

Anki keeps one configuration per add-on, shared by every profile. Someone with a profile per language needs
different decks, a different subtitle bank and a different language in each, so what the Settings window saves
goes into a small file in that profile's own waypoint folder and is laid over the shared configuration.
"""
import json, os

PROFILE_FILE = "settings.json"
# What the Settings window saves, and so what belongs to one profile.
PROFILE_KEYS = ("source_decks", "managed_decks", "sentence_field", "frequency_list", "subtitle_bank_folder",
                "bank_language", "labels_folder", "stats_folder", "card_mode", "known_interval_days",
                "source_known_interval_days", "run_automatically")

FILLERS = {
    "fr": ["ah", "oh", "eh", "euh", "heu", "hein", "hum", "hm", "mm", "bah", "ben", "beh", "pf", "ouf", "hé",
           "hep", "chut", "pst", "aïe", "ouille", "oups", "hop", "ha", "hi", "ho"],
    "de": ["ah", "oh", "äh", "ähm", "öh", "öhm", "hm", "mhm", "mm", "hä", "ha", "he", "hi", "ho", "na",
           "tja", "pst", "pf", "puh", "uff", "ups", "aua", "autsch"],
}
DICTIONARIES = {
    "fr": ("https://fr.wiktionary.org/wiki/{lemma}", "Wiktionnaire"),
    "de": ("https://www.dwds.de/wb/{lemma}", "DWDS"),
}
_cache = {}


def load(path):
    """The profile's own settings, or {} if it has none or the file can't be read."""
    try:
        stamp = (path, os.path.getmtime(path))
    except OSError:
        return {}
    if _cache.get("stamp") != stamp:
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            data = {}
        _cache["stamp"], _cache["data"] = stamp, data if isinstance(data, dict) else {}
    return dict(_cache["data"])


def save(path, values):
    """Write the profile's settings. Only the keys that belong to a profile are kept."""
    kept = {k: values[k] for k in PROFILE_KEYS if k in values}
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(kept, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)
    _cache.clear()
    return kept


def merged(defaults, shared, own):
    """Built-in defaults, then the add-on's shared configuration, then this profile's own settings.
    A sound list or dictionary still at its built-in (Spanish) default follows the profile's language."""
    conf = dict(defaults)
    conf.update(shared or {})
    conf.update(own or {})
    lang = conf.get("bank_language")
    if lang in FILLERS and conf.get("filler_words") == defaults.get("filler_words"):
        conf["filler_words"] = list(FILLERS[lang])
    if lang in DICTIONARIES and conf.get("dictionary_url") == defaults.get("dictionary_url") \
            and conf.get("dictionary_name") == defaults.get("dictionary_name"):
        conf["dictionary_url"], conf["dictionary_name"] = DICTIONARIES[lang]
    return conf


def decks_here(conf, deck_names):
    """The decks named in the settings that exist in this collection. Sub-decks count for their parent."""
    have = set(deck_names)
    wanted = list(conf.get("managed_decks") or []) + list(conf.get("source_decks") or {})
    return [d for d in wanted if d in have]
