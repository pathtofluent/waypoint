"""Check Waypoint's Anki side without opening Anki: real temporary collections made with Anki's own
library, and a stand-in for the main window. Two profiles, French and Spanish, share one hand-off folder.

Needs the Python that ships inside Anki, with Anki's packages on the path. On a Mac:

  PYTHONPATH=/Applications/Anki.app/Contents/Resources/app_packages \\
  /Applications/Anki.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 tests/check_anki_side.py

It never touches a real profile. The Settings window itself is not exercised.
"""
import importlib, json, os, shutil, sys, tempfile, types
from unittest.mock import MagicMock

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tmp = tempfile.mkdtemp()
base = os.path.join(tmp, "base"); os.makedirs(base)
pkg_parent = os.path.join(tmp, "pkgs"); os.makedirs(pkg_parent)
shutil.copytree(os.path.join(REPO, "addon"), os.path.join(pkg_parent, "pathtofluent_waypoint"))
sys.path.insert(0, pkg_parent)
handoff = os.path.join(tmp, "handoff"); os.makedirs(handoff)

from anki.collection import Collection

shown = []
aqt = types.ModuleType("aqt"); qt = types.ModuleType("aqt.qt"); utils = types.ModuleType("aqt.utils")
class QDialog:                                  # Settings subclasses it
    def __init__(self, *a, **k): pass
for n in ("QMenu QAction QVBoxLayout QHBoxLayout QFormLayout QLabel QComboBox QLineEdit QSpinBox QCheckBox "
          "QDialogButtonBox QScrollArea QWidget QPushButton QFileDialog QInputDialog Qt").split():
    setattr(qt, n, MagicMock(name=n))
qt.QDialog = QDialog
utils.askUser = lambda *a, **k: True
utils.openFolder = lambda *a, **k: None
utils.showInfo = lambda t, **k: shown.append(("info", t))
utils.showWarning = lambda t, **k: shown.append(("warn", t))
utils.tooltip = lambda t, **k: shown.append(("tip", t))
mw = MagicMock(name="mw")
shared = {}
mw.addonManager.getConfig = lambda name: dict(shared)
aqt.mw, aqt.dialogs, aqt.gui_hooks = mw, MagicMock(), MagicMock()
sys.modules.update({"aqt": aqt, "aqt.qt": qt, "aqt.utils": utils})
wp = importlib.import_module("pathtofluent_waypoint")
FIELDS = ["Sentence", "Translation", "Audio", "Image"] + list(wp.layout.FIELDS)
FIELDS = list(dict.fromkeys(FIELDS))


def open_profile(name):
    folder = os.path.join(base, name); os.makedirs(folder, exist_ok=True)
    col = Collection(os.path.join(folder, "collection.anki2"))
    mw.col, mw.pm.name = col, name
    mw.pm.profileFolder = lambda: folder
    for k in [k for k in wp._cache]: del wp._cache[k]
    return col


def note_type(col):
    mm = col.models
    m = mm.by_name("PathToFluent Trailblazer")
    if m: return m
    m = mm.new("PathToFluent Trailblazer")
    for f in FIELDS: mm.add_field(m, mm.new_field(f))
    t = mm.new_template("Card 1"); t["qfmt"], t["afmt"] = "{{Sentence}}", "{{Sentence}}<hr>{{Unknown Words}}"
    mm.add_template(m, t); mm.add(m)
    return mm.by_name("PathToFluent Trailblazer")


def add(col, deck, sentence, studied_days=None):
    m = note_type(col)
    n = col.new_note(m); n["Sentence"] = sentence
    col.add_note(n, col.decks.id(deck))
    cid = n.cards()[0].id
    if studied_days is not None:
        col.db.execute("update cards set type=2, queue=2, ivl=? where id=?", studied_days, cid)
    return n.id


def state(col, nid):
    n = col.get_note(nid); c = n.cards()[0]
    return {"unknown": n["Unknown Words"], "tags": sorted(n.tags), "queue": c.queue, "due": c.due, "labels": n["Labels"],
            "def": n["Definition"], "mono": n["Definition Monolingual"], "link": n["Dictionary Link"]}


def check(what, ok, detail=""):
    print(("ok     " if ok else "FAILED ") + what + ("" if ok else "   " + str(detail)))
    check.failed += 0 if ok else 1
check.failed = 0

# ── French profile ──────────────────────────────────────────────────────────
col = open_profile("French")
for s in ["J'ai une maison.", "Il est là.", "C'est le chat.", "Tu as un chien."]:
    add(col, "Assimil", s, 30)
ready = add(col, "Staging", "Qu'est-ce que c'est ?")            # que: the one unknown
ready2 = add(col, "Staging", "L'avocat est là.")                # l' and avocat: two unknowns
two = add(col, "Staging", "Dis-moi, a-t-il un grand chat noir ?")
noise = add(col, "Staging", "Euh... hein ? Ha ha ha !")
je = add(col, "Staging", "Je mange.")                           # je is known through j'; mange is the unknown
check("nothing saved yet: shared configuration is used", wp.cfg()["bank_language"] == "es")
wp.settings.save(wp.profile_settings_path(), {
    "source_decks": {"Assimil": "Sentence"}, "managed_decks": ["Staging"], "sentence_field": "Sentence",
    "bank_language": "fr", "labels_folder": handoff, "stats_folder": handoff, "card_mode": "bilingual",
    "frequency_list": "", "subtitle_bank_folder": "", "known_interval_days": 21, "source_known_interval_days": 21,
    "run_automatically": True})
conf = wp.cfg()
check("French profile: language, sounds and dictionary", conf["bank_language"] == "fr" and "je" not in conf["filler_words"]
      and conf["dictionary_name"] == "Wiktionnaire", conf["dictionary_name"])
wp.reconcile()
check("reconcile ran without a warning", not [s for s in shown if s[0] == "warn"], shown)
st = {k: state(col, v) for k, v in dict(ready=ready, ready2=ready2, two=two, noise=noise, je=je).items()}
check("'Qu'est-ce que c'est ?' has one unknown, que", st["ready"]["unknown"] == "que" and st["ready"]["queue"] == 0, st["ready"])
check("'Je mange.' has one unknown, mange", st["je"]["unknown"] == "mange" and st["je"]["queue"] == 0, st["je"])
check("'L'avocat est là.' is held with l' and avocat", st["ready2"]["unknown"] == "l', avocat" and "waypoint_held" in st["ready2"]["tags"]
      and st["ready2"]["queue"] == -1, st["ready2"])
check("the long sentence is held", "waypoint_held" in st["two"]["tags"] and "moi" in st["two"]["unknown"] and "dis-moi" not in st["two"]["unknown"], st["two"])
check("a card of sounds only is cleared", "waypoint_cleared" in st["noise"]["tags"], st["noise"])
files = sorted(os.listdir(handoff))
check("hand-off files carry the language", "waypoint_to_label-fr.json" in files and "waypoint_to_label.json" not in files, files)
doc = json.load(open(os.path.join(handoff, "waypoint_to_label-fr.json"), encoding="utf-8"))
check("the file names its answers file and language", doc["answers_file"] == "waypoint_labels-fr.json" and doc["language"] == "fr", doc)
by_id = {c["id"]: c for c in doc["cards"]}
check("the ready card asks for labels and a definition", by_id[str(ready)]["needs"] == ["labels", "definition"] and by_id[str(ready)]["unknown"] == ["que"], by_id.get(str(ready)))
stats = json.load(open(os.path.join(handoff, "waypoint_stats.json"), encoding="utf-8"))
days = stats["days"] if isinstance(stats, dict) else stats
check("daily numbers line is French", [d["language"] for d in days] == ["fr"], days)

# answers come back
json.dump({"labels": {str(ready): {}, str(ready2): {"avocat": "avocat#lawyer", "l'avocat": "NAME"}},
           "usefulness": {str(ready): 5, str(ready2): 3},
           "definitions": {str(ready): {"word": "que", "lemma": "que", "en": "what", "mono": "Mot qui sert à poser une question."}}},
          open(os.path.join(handoff, "waypoint_labels-fr.json"), "w", encoding="utf-8"), ensure_ascii=False)
shown.clear(); wp.reconcile()
st = {k: state(col, v) for k, v in dict(ready=ready, ready2=ready2).items()}
check("the label on avocat is stored; the one on l'avocat as a whole is stored too", st["ready2"]["labels"] == "avocat=avocat#lawyer; l'avocat=NAME", st["ready2"])
check("the definition, the rating and the dictionary link are on the card", "what" in st["ready"]["def"] and "question" in st["ready"]["mono"]
      and "waypoint_useful_5" in st["ready"]["tags"] and "fr.wiktionary.org/wiki/que" in st["ready"]["link"], st["ready"])
files = sorted(os.listdir(handoff))
check("the answers file was set aside under its own name", "waypoint_labels-fr.imported.json" in files and "waypoint_labels-fr.json" not in files, files)
s = wp.load_stats()
check("numbers: 2 read in, none rejected", s.get("labels_imported") == 2 and s.get("labels_rejected") == 0, {k: v for k, v in s.items() if k.startswith("labels")})
col.close()

# ── Spanish profile: no settings of its own ─────────────────────────────────
shared.update({"source_decks": {"Assimil": "Sentence"}, "managed_decks": ["Staging"], "bank_language": "fr",
               "labels_folder": handoff, "stats_folder": handoff})      # the shared configuration is the French one
col = open_profile("Spanish")
es1 = add(col, "Spanish Cards", "Vamos a la playa.")
before = {f: os.path.getmtime(os.path.join(handoff, f)) for f in os.listdir(handoff)}
json.dump({"labels": {str(ready): {}}}, open(os.path.join(handoff, "waypoint_labels-fr.json"), "w"))
shown.clear(); wp.reconcile()
check("a profile with none of the configured decks is told so and nothing is written",
      any("kept for each Anki profile" in t for k, t in shown) and state(col, es1)["unknown"] == ""
      and all(os.path.getmtime(os.path.join(handoff, f)) == m for f, m in before.items())
      and os.path.exists(os.path.join(handoff, "waypoint_labels-fr.json")), shown)
shown.clear(); wp.reconcile(silent=True)
check("and silently when run automatically", shown == [], shown)
wp.settings.save(wp.profile_settings_path(), {"source_decks": {}, "managed_decks": ["Spanish Cards"], "sentence_field": "Sentence",
                                               "bank_language": "es", "labels_folder": handoff, "stats_folder": handoff})
conf = wp.cfg()
check("Spanish profile keeps the Spanish sounds and RAE", "je" in conf["filler_words"] and conf["dictionary_name"] == "RAE", conf["dictionary_name"])
shown.clear(); wp.reconcile()
files = sorted(os.listdir(handoff))
check("Spanish writes its own files and leaves the French answers alone",
      "waypoint_to_label-es.json" in files and "waypoint_labels-fr.json" in files and "waypoint_to_label-fr.json" in files, files)
days = json.load(open(os.path.join(handoff, "waypoint_stats.json"), encoding="utf-8")); days = days["days"] if isinstance(days, dict) else days
check("daily numbers hold one line per language", sorted(d["language"] for d in days) == ["es", "fr"], days)
check("the Spanish card was sorted", state(col, es1)["unknown"] != "", state(col, es1))
# French answers dropped into the Spanish file by mistake
json.dump({"labels": {str(ready): {}}}, open(os.path.join(handoff, "waypoint_labels-es.json"), "w"))
shown.clear(); wp.reconcile()
check("answers that name no card here are left in place and reported",
      os.path.exists(os.path.join(handoff, "waypoint_labels-es.json")) and "names no card" in wp.load_stats().get("labels_error", ""),
      wp.load_stats().get("labels_error"))
col.close()

# ── back to French: its settings and answers are still its own ──────────────
col = open_profile("French")
check("French profile still has its own settings", wp.cfg()["bank_language"] == "fr" and wp.cfg()["managed_decks"] == ["Staging"])
shown.clear(); wp.reconcile()
check("French answers are read in by the French profile", "waypoint_labels-fr.json" not in os.listdir(handoff), sorted(os.listdir(handoff)))
col.close()
print("%s" % ("ALL OK" if not check.failed else "%d FAILED" % check.failed))
shutil.rmtree(tmp, ignore_errors=True)
sys.exit(1 if check.failed else 0)
