"""Fall Final Science Study Quiz — Streamlit app.

Features: 6 question types, study rooms (group studying), leaderboards,
and a "weak topics" tracker that saves what you keep getting wrong.
"""
import hashlib
import random
import re
import sqlite3
import string
import time
from contextlib import closing
from pathlib import Path

import streamlit as st

st.set_page_config(page_title="Science Final Quiz", page_icon="🧬", layout="centered")

# ──────────────────────────────────────────────────────────────────────────────
# DATABASE (SQLite). Shared by everyone using this deployed app.
# NOTE: on Streamlit Community Cloud this file resets if the app is rebuilt.
# ──────────────────────────────────────────────────────────────────────────────
DB_PATH = Path(__file__).with_name("study_data.db")


def run(sql, params=(), fetch=False):
    with closing(sqlite3.connect(DB_PATH, timeout=10)) as conn:
        cur = conn.execute(sql, params)
        rows = cur.fetchall() if fetch else None
        conn.commit()
        return rows


def init_db():
    run("""CREATE TABLE IF NOT EXISTS scores(
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, room TEXT,
        correct INTEGER, total INTEGER, ts REAL)""")
    run("""CREATE TABLE IF NOT EXISTS answers(
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, qid TEXT,
        topic TEXT, correct INTEGER, ts REAL)""")
    run("""CREATE TABLE IF NOT EXISTS rooms(
        code TEXT PRIMARY KEY, created_by TEXT, ts REAL)""")


init_db()

# ──────────────────────────────────────────────────────────────────────────────
# QUESTION BANK
# ──────────────────────────────────────────────────────────────────────────────
BASICS = "Science Basics & Root Words"
ECO = "Ecological Organization"
FOOD = "Food Chains & Trophic Levels"
BIOMES = "Biomes"
POP = "Populations"
CYCLES = "Cycling of Matter"
PHOTO = "Photosynthesis"
RESP = "Cellular Respiration"
TOPICS = [BASICS, ECO, FOOD, BIOMES, POP, CYCLES, PHOTO, RESP]


def _id(topic, q):
    return hashlib.md5((topic + q).encode()).hexdigest()[:10]


def MC(topic, q, answer, wrong, why=""):
    return dict(id=_id(topic, q), topic=topic, type="mc", q=q, answer=answer,
                options=[answer] + wrong, why=why)


def TF(topic, q, answer, why=""):
    return dict(id=_id(topic, q), topic=topic, type="tf", q=q, answer=answer, why=why)


def FILL(topic, q, answers, why=""):
    return dict(id=_id(topic, q), topic=topic, type="fill", q=q, answer=answers, why=why)


def MULTI(topic, q, correct, wrong, why=""):
    return dict(id=_id(topic, q), topic=topic, type="multi", q=q, answer=correct,
                options=correct + wrong, why=why)


def MATCH(topic, q, pairs, why=""):
    return dict(id=_id(topic, q), topic=topic, type="match", q=q, pairs=pairs, why=why)


def ORDER(topic, q, steps, why=""):
    return dict(id=_id(topic, q), topic=topic, type="order", q=q, answer=steps,
                options=list(steps), why=why)


BANK = [
    # ── Science basics & root words ──────────────────────────────────────────
    MATCH(BASICS, "Match each root word to its meaning.", [
        ("Bio-", "Life"), ("Cyto-", "Cell"), ("-ose", "Sugar"),
        ("-ase", "Enzyme"), ("-plasm", "Fluid / jelly-like substance")]),
    FILL(BASICS, "The root word 'bio' means ______.", ["life"]),
    MC(BASICS, "The root word 'cyto' means:", "cell", ["sugar", "enzyme", "life"]),
    MC(BASICS, "A word ending in '-ose' (like glucose) usually refers to a:", "sugar",
       ["enzyme", "cell", "fluid"]),
    MC(BASICS, "A word ending in '-ase' (like amylase) usually refers to an:", "enzyme",
       ["sugar", "cell part", "gas"]),
    MULTI(BASICS, "Select ALL characteristics of life.",
          ["Made of cells", "Reproduces", "Responds to stimuli", "Uses energy",
           "Grows and develops"],
          ["Made only of minerals", "Never changes over time"],
          "Living things are cell-based, use energy, grow, reproduce, and respond to their environment."),
    TF(BASICS, "A rock can be considered alive because it slowly changes over time.", False,
       "Rocks aren't made of cells, don't use energy, don't reproduce, and don't respond to stimuli."),
    MC(BASICS, "The independent variable is the variable that:",
       "the scientist deliberately changes or controls",
       ["is measured at the end", "is kept the same", "changes by itself"]),
    MC(BASICS, "The dependent variable is the variable that:",
       "is measured and changes in response to the independent variable",
       ["the scientist changes", "stays constant in every trial", "is never graphed"]),
    TF(BASICS, "When graphing, the independent variable normally goes on the y-axis.", False,
       "Independent → x-axis. Dependent → y-axis."),
    FILL(BASICS, "In Claim–Evidence–Reasoning, the ______ is the data that supports your claim.",
         ["evidence"]),
    MC(BASICS, "In Claim–Evidence–Reasoning, 'reasoning' is:",
       "the explanation of how the evidence supports the claim",
       ["the question you tested", "a list of materials", "your hypothesis only"]),

    # ── Levels of ecological organization ────────────────────────────────────
    MATCH(ECO, "Match each level of organization to its description.", [
        ("Organism", "One individual living thing"),
        ("Population", "Many organisms of the same species in an area"),
        ("Community", "A group of living things of many species"),
        ("Ecosystem", "All the living and nonliving features of an area"),
        ("Biome", "A type of ecosystem found throughout the world"),
        ("Biosphere", "All parts of the world that support life")]),
    ORDER(ECO, "Click the levels in order from SMALLEST to LARGEST.",
          ["Organism", "Population", "Community", "Ecosystem", "Biome", "Biosphere"]),
    MC(ECO, "Which level includes both the living AND nonliving features of an area?",
       "Ecosystem", ["Community", "Population", "Organism"]),
    TF(ECO, "A community is made up of many different species living in the same area.", True),
    TF(ECO, "A biosphere is a type of ecosystem found throughout the world.", False,
       "That describes a biome. The biosphere is ALL parts of Earth that support life."),
    MC(ECO, "Which of these is ABIOTIC?", "Sunlight", ["Mushroom", "Bacteria", "Fern"]),
    MULTI(ECO, "Select ALL biotic factors.", ["Fox", "Oak tree", "Fungus"],
          ["Soil temperature", "Rainfall", "Sunlight"],
          "Biotic = living (or once living). Abiotic = nonliving."),
    MC(ECO, "If all foxes suddenly disappeared from a tundra, what would most likely happen first?",
       "Populations of fox prey (like lemmings/hares) would grow and could overgraze plants",
       ["Nothing — ecosystems don't depend on single species",
        "Plants would immediately die out", "Decomposers would disappear"],
       "Removing a predator lets prey numbers rise, which can strain producers — and animals that "
       "eat foxes lose a food source."),

    # ── Food chains / trophic levels ─────────────────────────────────────────
    MATCH(FOOD, "Match each term to its description.", [
        ("Producer", "Makes its own food (e.g., by photosynthesis)"),
        ("Consumer", "Gets energy by eating other organisms"),
        ("Decomposer", "Chemically breaks down dead matter (e.g., fungi, bacteria)"),
        ("Detritivore", "Eats dead matter and waste (e.g., earthworm)"),
        ("Herbivore", "Eats only plants"),
        ("Carnivore", "Eats only animals"),
        ("Omnivore", "Eats both plants and animals")]),
    MC(FOOD, "Where does nearly all the energy in a food web originate?", "The sun",
       ["Decomposers", "Producers' roots", "Carnivores"]),
    MC(FOOD, "About what percentage of energy at one trophic level is available at the next level?",
       "10%", ["1%", "50%", "90%"], "The other ~90% is used for life processes or lost as heat."),
    FILL(FOOD, "Only about ____% of energy moves up to the next trophic level (number only).",
         ["10", "10%", "ten"]),
    MC(FOOD, "If producers contain 10,000 kJ, about how much reaches SECONDARY consumers?",
       "100 kJ", ["1,000 kJ", "10 kJ", "5,000 kJ"], "10,000 → 1,000 (primary) → 100 (secondary)."),
    MC(FOOD, "Primary consumers eat:", "Producers (plants/algae)",
       ["Other consumers", "Dead matter only", "Sunlight"]),
    MC(FOOD, "Which of these is a producer?", "Grass", ["Rabbit", "Mushroom", "Hawk"]),
    MC(FOOD, "Which of these is a decomposer?", "Bacteria", ["Earthworm", "Hawk", "Grass"],
       "An earthworm eats detritus (detritivore); bacteria & fungi decompose chemically."),
    MC(FOOD, "In the chain grass → grasshopper → frog → snake, the frog is a:",
       "Secondary consumer", ["Primary consumer", "Producer", "Tertiary consumer"]),
    TF(FOOD, "Without decomposers, dead material would pile up and nutrients wouldn't be recycled.", True),
    MC(FOOD, "How is a food web different from a food chain?",
       "A food web shows many interconnected food chains",
       ["A food web has only producers", "A food chain includes decomposers only",
        "They are the same thing"]),
    MC(FOOD, "A bear that eats berries and fish is a(n):", "Omnivore",
       ["Herbivore", "Carnivore", "Decomposer"]),

    # ── Biomes ───────────────────────────────────────────────────────────────
    MATCH(BIOMES, "Match each biome to its key characteristic.", [
        ("Desert", "Very little rainfall; extreme temperature swings"),
        ("Tundra", "Cold, treeless, with permafrost"),
        ("Taiga", "Evergreen (coniferous) forest with long, cold winters"),
        ("Rainforest", "Hot, very wet, highest biodiversity"),
        ("Savannah", "Grassland with scattered trees and wet/dry seasons")]),
    MATCH(BIOMES, "Match each biome to its key characteristic (set 2).", [
        ("Chaparral", "Hot dry summers, mild wet winters, shrubs"),
        ("Temperate Forest", "Four seasons with mostly deciduous trees"),
        ("Estuary", "Where freshwater from rivers meets salty ocean water"),
        ("Marshland", "Wetland dominated by grasses and shallow water"),
        ("Polar Region", "Ice-covered, extremely cold, little precipitation")]),
    MC(BIOMES, "Which biome has permafrost (permanently frozen soil)?", "Tundra",
       ["Taiga", "Chaparral", "Savannah"]),
    MC(BIOMES, "An estuary is found where:", "a river meets the ocean",
       ["a desert meets a forest", "two mountains meet", "a lake freezes"]),
    MC(BIOMES, "Which biome is known for hot, dry summers and mild, wet winters (like parts of California)?",
       "Chaparral", ["Taiga", "Rainforest", "Tundra"]),
    MC(BIOMES, "Which biome has the greatest biodiversity?", "Rainforest",
       ["Desert", "Tundra", "Taiga"]),
    TF(BIOMES, "Lakes and rivers are saltwater biomes.", False, "They are freshwater biomes."),
    MC(BIOMES, "Why do mountain regions have different biomes at different heights?",
       "Temperature and climate change with elevation",
       ["The soil is always the same", "Mountains have no weather", "Plants can't grow on slopes"]),

    # ── Populations ──────────────────────────────────────────────────────────
    MC(POP, "Carrying capacity is:",
       "the maximum population size an environment can sustain over time",
       ["the number of births per year", "the smallest viable population",
        "how fast a population grows"]),
    MC(POP, "Which growth curve is J-shaped with no limits?", "Exponential growth",
       ["Logistic growth", "Carrying capacity", "Negative growth"]),
    MC(POP, "Logistic growth is different from exponential growth because it:",
       "levels off near the carrying capacity (S-shaped curve)",
       ["never slows down", "only happens in deserts", "always decreases"]),
    TF(POP, "In nature, exponential growth can continue forever.", False,
       "Limiting factors like food, space, and predators eventually slow growth."),
    MULTI(POP, "Select ALL limiting factors that can set a carrying capacity.",
          ["Food availability", "Space", "Predators"], ["Moon phase", "Time of day"]),

    # ── Cycling of matter ────────────────────────────────────────────────────
    MC(CYCLES, "Which process converts atmospheric nitrogen (N₂) into ammonia usable by plants?",
       "Nitrogen fixation", ["Denitrification", "Transpiration", "Photosynthesis"]),
    MC(CYCLES, "Denitrification is the process where bacteria:",
       "convert nitrates back into nitrogen gas (N₂)",
       ["turn N₂ into ammonia", "absorb nitrates into roots", "make plants produce protein"]),
    MC(CYCLES, "Which cycle has NO significant gas phase in the atmosphere?", "Phosphorus",
       ["Carbon", "Nitrogen", "Water"]),
    FILL(CYCLES, "The ______ cycle moves through rocks, soil, and water but not the atmosphere.",
         ["phosphorus"]),
    MC(CYCLES, "Which process REMOVES CO₂ from the atmosphere?", "Photosynthesis",
       ["Cellular respiration", "Burning fossil fuels", "Decomposition"]),
    MULTI(CYCLES, "Select ALL processes that RELEASE CO₂ into the atmosphere.",
          ["Cellular respiration", "Burning fossil fuels", "Decomposition"],
          ["Photosynthesis", "Nitrogen fixation"]),
    MC(CYCLES, "Transpiration is:", "water vapor released from plant leaves",
       ["water soaking into soil", "rain falling", "water freezing"]),
    ORDER(CYCLES, "Click the water cycle steps in a logical order (start with evaporation).",
          ["Evaporation", "Condensation", "Precipitation", "Runoff / collection"]),
    MC(CYCLES, "Weathering of rocks is important to the phosphorus cycle because it:",
       "releases phosphate into soil and water", ["makes nitrogen gas", "creates rain", "produces CO₂"]),
    MC(CYCLES, "Decomposers help the nitrogen cycle by:",
       "turning waste and dead matter back into ammonia",
       ["making N₂ from sunlight", "evaporating water", "absorbing CO₂"]),

    # ── Photosynthesis ───────────────────────────────────────────────────────
    MATCH(PHOTO, "Match each term to its description.", [
        ("Chlorophyll", "Green pigment that absorbs solar energy"),
        ("Chloroplast", "Organelle where photosynthesis takes place"),
        ("Stroma", "Fluid-filled space in the chloroplast containing enzymes"),
        ("Thylakoid", "Membrane-bound sac where light reactions occur"),
        ("Photosystem", "Unit where light is absorbed and high-energy electrons are made"),
        ("Electron transport chain", "Series of carriers passing electrons down in energy, powering ATP synthesis")]),
    MATCH(PHOTO, "Match each term to its description (set 2).", [
        ("Grana", "Stacks of thylakoids"),
        ("Light-dependent reactions", "Capture solar energy in thylakoid membranes; make ATP and NADPH"),
        ("Light-independent reactions", "Use ATP and NADPH in the stroma to reduce CO₂ to carbohydrate"),
        ("Photosynthesis", "Process where light energy and CO₂ are converted into sugar")]),
    MC(PHOTO, "Which is the correct chemical equation for photosynthesis?",
       "6CO₂ + 6H₂O + light → C₆H₁₂O₆ + 6O₂",
       ["C₆H₁₂O₆ + 6O₂ → 6CO₂ + 6H₂O + ATP", "6CO₂ + 6O₂ → C₆H₁₂O₆ + 6H₂O",
        "CO₂ + H₂O → O₂ + ATP"]),
    MC(PHOTO, "Where do the light-dependent reactions occur?", "Thylakoid membranes",
       ["Stroma", "Mitochondria", "Cytoplasm"]),
    MC(PHOTO, "Where do the light-independent reactions occur?", "Stroma",
       ["Thylakoid membranes", "Nucleus", "Cell wall"]),
    MC(PHOTO, "What are the PRODUCTS of the light-dependent reactions?", "ATP, NADPH, and O₂",
       ["Glucose and CO₂", "CO₂ and H₂O", "ADP and NADP⁺ only"]),
    MC(PHOTO, "What are the REACTANTS of the light-independent reactions?",
       "CO₂, ATP, and NADPH", ["H₂O and light", "O₂ and glucose", "ADP and NADP⁺ only"]),
    MC(PHOTO, "What is the difference between NADP⁺ and NADPH?",
       "NADPH carries high-energy electrons; NADP⁺ is the empty electron acceptor",
       ["NADP⁺ stores ATP", "They are the same molecule", "NADPH is made only in mitochondria"],
       "NADP⁺ accepts 2 electrons (plus an H⁺) at the end of the electron transport chain to become NADPH."),
    TF(PHOTO, "The light-independent reactions directly require sunlight.", False,
       "They don't use light directly, but depend on ATP and NADPH made in the light reactions."),
    MC(PHOTO, "Autotrophs differ from heterotrophs because autotrophs:",
       "make their own food", ["must eat other organisms", "only live in water", "have no cells"]),
    MULTI(PHOTO, "Select ALL autotrophs.", ["Oak tree", "Algae", "Grass"], ["Mushroom", "Lion"]),
    MC(PHOTO, "The oxygen released during photosynthesis comes from:", "the splitting of water",
       ["the breakdown of CO₂", "glucose", "ATP"]),
    MC(PHOTO, "Which is a function of the chloroplast?",
       "Absorbing light to make glucose", ["Making ATP from glucose with O₂", "Storing DNA", "Controlling the cell"]),
    MC(PHOTO, "In the carbon cycle, CO₂ used in photosynthesis ultimately becomes:",
       "carbohydrate (glucose)", ["oxygen gas", "water", "ATP"]),
    MC(PHOTO, "Which structure is the ATP molecule's energy-releasing bond?",
       "The bond between the 2nd and 3rd phosphate groups",
       ["The bond between adenine and ribose", "The bond inside the ribose ring",
        "The bond between adenine and the 1st phosphate"]),
    MC(PHOTO, "(Honors) During the electron transport chain of the light reactions, what happens to H₂O?",
       "It is split: O₂ is released, electrons replace those lost by chlorophyll, and H⁺ build a gradient",
       ["It is converted into glucose", "It is turned into CO₂", "It becomes ADP"]),
    MC(PHOTO, "(Honors) How is ADP converted to ATP in the light reactions?",
       "H⁺ flow through ATP synthase, adding a phosphate to ADP",
       ["Light directly attaches phosphate", "CO₂ donates a phosphate", "Chlorophyll splits ADP"]),

    # ── Cellular respiration ─────────────────────────────────────────────────
    MC(RESP, "How are photosynthesis and aerobic cellular respiration related?",
       "The products of each are the reactants of the other",
       ["They are the same process", "Both make glucose", "Both need sunlight"]),
    MC(RESP, "What are the inputs (reactants) of aerobic cellular respiration?",
       "Glucose and oxygen", ["CO₂ and water", "ATP and NADPH", "Light and water"]),
    MC(RESP, "What are the outputs (products) of aerobic cellular respiration?",
       "CO₂, water, and ATP", ["Glucose and O₂", "Lactic acid only", "NADPH and O₂"]),
    MULTI(RESP, "Select ALL inputs of cellular respiration.", ["Glucose", "Oxygen"],
          ["Carbon dioxide", "Sunlight"]),
    MC(RESP, "What are the electron carriers in cellular respiration?",
       "NAD⁺/NADH and FAD/FADH₂", ["ATP and ADP", "NADP⁺/NADPH only", "Chlorophyll"],
       "They carry high-energy electrons to the electron transport chain."),
    FILL(RESP, "How many ATP are PRODUCED (gross) in glycolysis? (number)", ["4", "four"],
         "4 are made but 2 are used up."),
    FILL(RESP, "What is the NET gain of ATP from glycolysis? (number)", ["2", "two"]),
    MC(RESP, "Can a cell make enough ATP to function using glycolysis alone?", "No — it nets only 2 ATP",
       ["Yes — it makes more than 30 ATP", "Yes — glycolysis needs no other stages",
        "No — glycolysis makes no ATP"]),
    MC(RESP, "Why do anaerobic cells use fermentation?",
       "It regenerates NAD⁺ so glycolysis can keep making ATP",
       ["It makes much more ATP than respiration", "It produces oxygen",
        "It stores glucose"],
       "Without it, NAD⁺ would run out, glycolysis would stop, and the cell would run out of ATP."),
    MC(RESP, "Mammalian muscle cells perform which type of fermentation?", "Lactic acid fermentation",
       ["Ethanol fermentation", "Photosynthesis", "Nitrogen fixation"]),
    MC(RESP, "Which organism is known for ethanol fermentation?", "Yeast",
       ["Human muscle cells", "Grass", "Frogs"]),
    TF(RESP, "Glycolysis requires oxygen.", False, "Glycolysis is anaerobic — it happens with or without O₂."),
    MC(RESP, "Where does glycolysis take place?", "Cytoplasm",
       ["Mitochondrial matrix", "Inner mitochondrial membrane", "Chloroplast"]),
    MC(RESP, "Which stage of aerobic respiration produces the MOST ATP?",
       "Electron transport chain", ["Glycolysis", "Fermentation", "Light reactions"]),
]
for _q in BANK:
    assert _q["topic"] in TOPICS

BY_ID = {q["id"]: q for q in BANK}
TYPE_LABEL = {"mc": "Multiple choice", "tf": "True / False", "fill": "Fill in the blank",
              "multi": "Select all that apply", "match": "Matching", "order": "Put in order"}

# ──────────────────────────────────────────────────────────────────────────────
# QUIZ LOGIC
# ──────────────────────────────────────────────────────────────────────────────


def prepare(q, rng):
    p = dict(q)
    if q["type"] in ("mc", "multi", "order"):
        opts = list(q["options"])
        rng.shuffle(opts)
        p["options"] = opts
    elif q["type"] == "match":
        descs = [d for _, d in q["pairs"]]
        rng.shuffle(descs)
        p["descs"] = descs
    return p


def norm(s):
    s = re.sub(r"[^\w\s%]", "", str(s).lower())
    return re.sub(r"\s+", " ", s).strip()


def grade(q, resp):
    t = q["type"]
    if t == "mc":
        return resp == q["answer"]
    if t == "tf":
        return (resp == "True") == q["answer"]
    if t == "fill":
        return norm(resp) in [norm(a) for a in q["answer"]]
    if t == "multi":
        return set(resp) == set(q["answer"])
    if t == "order":
        return list(resp) == list(q["answer"])
    if t == "match":
        return all(resp[j] == q["pairs"][j][1] for j in range(len(q["pairs"])))
    return False


def answer_text(q):
    t = q["type"]
    if t == "tf":
        return "True" if q["answer"] else "False"
    if t == "fill":
        return q["answer"][0]
    if t == "multi":
        return ", ".join(q["answer"])
    if t == "order":
        return " → ".join(q["answer"])
    if t == "match":
        return "  \n".join(f"{a} → {b}" for a, b in q["pairs"])
    return q["answer"]


def new_quiz(questions, mode, room=None):
    st.session_state.quiz = dict(
        uid=time.time_ns(), questions=questions, idx=0,
        results=[None] * len(questions), mode=mode, room=room, saved=False)


def cb_custom(topics, n, types):
    rng = random.Random()
    pool = [q for q in BANK if q["topic"] in topics and q["type"] in types]
    rng.shuffle(pool)
    new_quiz([prepare(q, rng) for q in pool[:n]], "Custom quiz")
    st.session_state.nav = "📝 Quiz"


def last_results(name):
    rows = run("SELECT qid, correct FROM answers WHERE name=? COLLATE NOCASE ORDER BY id",
               (name,), fetch=True)
    last = {}
    for qid, c in rows:
        last[qid] = bool(c)
    return last


def topic_stats(name):
    rows = run("""SELECT topic, SUM(correct), COUNT(*) FROM answers
                  WHERE name=? COLLATE NOCASE GROUP BY topic""", (name,), fetch=True)
    return {t: (c or 0, n) for t, c, n in rows}


def weak_topics(name):
    stats = topic_stats(name)
    ranked = sorted(((c / n, t) for t, (c, n) in stats.items() if n >= 1))
    weak = [t for acc, t in ranked if acc < 0.75][:4]
    return weak or [t for _, t in ranked[:2]]


def cb_weak(name):
    rng = random.Random()
    weak = weak_topics(name)
    last = last_results(name)
    pool = [q for q in BANK if q["topic"] in weak]
    missed = [q for q in pool if last.get(q["id"]) is False]
    rest = [q for q in pool if last.get(q["id"]) is not False]
    rng.shuffle(missed)
    rng.shuffle(rest)
    chosen = (missed + rest)[:15]
    rng.shuffle(chosen)
    new_quiz([prepare(q, rng) for q in chosen], "Weak-topic practice")
    st.session_state.nav = "📝 Quiz"


def cb_missed(name):
    rng = random.Random()
    last = last_results(name)
    pool = [BY_ID[qid] for qid, ok in last.items() if not ok and qid in BY_ID]
    rng.shuffle(pool)
    new_quiz([prepare(q, rng) for q in pool[:20]], "Retry missed questions")
    st.session_state.nav = "📝 Quiz"


ROOM_QUIZ_LEN = 15


def cb_room(code):
    rng = random.Random(code)  # same seed → same questions & order for everyone
    pool = list(BANK)
    rng.shuffle(pool)
    new_quiz([prepare(q, rng) for q in pool[:ROOM_QUIZ_LEN]], f"Room {code}", room=code)
    st.session_state.nav = "📝 Quiz"


def cb_next():
    st.session_state.quiz["idx"] += 1


def cb_quit():
    st.session_state.quiz = None


# ──────────────────────────────────────────────────────────────────────────────
# UI: PIECES
# ──────────────────────────────────────────────────────────────────────────────
def render_question(qz, i):
    q = qz["questions"][i]
    done = qz["results"][i] is not None
    key = f"q{qz['uid']}_{i}"
    st.caption(f"{q['topic']}  ·  {TYPE_LABEL[q['type']]}")
    st.markdown(f"### {q['q']}")
    t = q["type"]
    resp = None
    if t == "mc":
        resp = st.radio("Choose one", q["options"], index=None, key=key, disabled=done)
    elif t == "tf":
        resp = st.radio("True or false?", ["True", "False"], index=None, key=key, disabled=done)
    elif t == "fill":
        resp = st.text_input("Your answer", key=key, disabled=done)
    elif t == "multi":
        resp = st.multiselect("Select all that apply", q["options"], key=key, disabled=done)
    elif t == "order":
        st.caption("Click the items in the correct order — the order you click them is your answer.")
        resp = st.multiselect("Your order", q["options"], key=key, disabled=done)
    elif t == "match":
        resp = []
        for j, (term, _) in enumerate(q["pairs"]):
            resp.append(st.selectbox(term, ["—"] + q["descs"], key=f"{key}_{j}", disabled=done))

    if not done:
        if st.button("Check answer", type="primary", key=f"chk{key}"):
            empty = resp in (None, "", []) or (t == "match" and "—" in resp) \
                or (t == "order" and len(resp) != len(q["options"]))
            if empty:
                st.warning("Finish your answer first.")
            else:
                ok = grade(q, resp)
                qz["results"][i] = ok
                run("INSERT INTO answers(name,qid,topic,correct,ts) VALUES(?,?,?,?,?)",
                    (st.session_state.name, q["id"], q["topic"], int(ok), time.time()))
                st.rerun()
    else:
        ok = qz["results"][i]
        if ok:
            st.success("✅ Correct!")
        else:
            st.error(f"❌ Not quite. Correct answer:  \n{answer_text(q)}")
        if q.get("why"):
            st.info(q["why"])
        last = i == len(qz["questions"]) - 1
        st.button("See results" if last else "Next question →", on_click=cb_next, key=f"nx{key}")


def render_summary(qz):
    n = len(qz["questions"])
    correct = sum(1 for r in qz["results"] if r)
    pct = round(100 * correct / n) if n else 0
    if not qz["saved"] and n:
        run("INSERT INTO scores(name,room,correct,total,ts) VALUES(?,?,?,?,?)",
            (st.session_state.name, qz["room"], correct, n, time.time()))
        qz["saved"] = True
    st.balloons() if pct >= 80 else None
    st.header(f"Score: {correct}/{n}  ({pct}%)")
    st.caption(qz["mode"])

    by_topic = {}
    for q, r in zip(qz["questions"], qz["results"]):
        c, tot = by_topic.get(q["topic"], (0, 0))
        by_topic[q["topic"]] = (c + (1 if r else 0), tot + 1)
    st.subheader("By topic")
    for t, (c, tot) in sorted(by_topic.items(), key=lambda kv: kv[1][0] / kv[1][1]):
        st.write(f"**{t}** — {c}/{tot}")
        st.progress(c / tot)

    missed = [q for q, r in zip(qz["questions"], qz["results"]) if not r]
    if missed:
        with st.expander(f"Review {len(missed)} missed question(s)"):
            for q in missed:
                st.markdown(f"**{q['q']}**  \n{answer_text(q)}")
                st.divider()
    st.button("Start a new quiz", on_click=cb_quit, type="primary")


def leaderboard_table(rows, headers):
    medals = ["🥇", "🥈", "🥉"]
    data = []
    for i, r in enumerate(rows):
        data.append({"Rank": medals[i] if i < 3 else str(i + 1), **dict(zip(headers, r))})
    st.dataframe(data, hide_index=True, use_container_width=True)


# ──────────────────────────────────────────────────────────────────────────────
# PAGES
# ──────────────────────────────────────────────────────────────────────────────
def page_home():
    st.title("🧬 Science Final Quiz")
    st.write("Practice for the Fall Final: ecology, biomes, populations, cycles of matter, "
             "photosynthesis, and cellular respiration.")
    st.markdown(
        "- **📝 Quiz** — pick topics, question count, and question types\n"
        "- **👥 Study Room** — make a room code, send it to friends, everyone gets the same quiz\n"
        "- **🎯 My Weak Topics** — the app remembers what you miss and drills it\n"
        "- **🏆 Leaderboard** — all-time points and best scores")
    st.caption(f"{len(BANK)} questions · 6 question types. This quiz covers the study guide, "
               "but still review your notes, labs, and diagrams for anything not listed here.")
    if st.session_state.get("name"):
        stats = topic_stats(st.session_state.name)
        total = sum(n for _, n in stats.values())
        right = sum(c for c, _ in stats.values())
        if total:
            st.metric("Your overall accuracy", f"{round(100 * right / total)}%", f"{total} answers")
    else:
        st.info("👈 Enter a display name in the sidebar to begin.")


def page_quiz():
    qz = st.session_state.get("quiz")
    if qz:
        n = len(qz["questions"])
        if qz["idx"] >= n:
            render_summary(qz)
            return
        st.progress(qz["idx"] / n, text=f"{qz['mode']} — question {qz['idx'] + 1} of {n}")
        render_question(qz, qz["idx"])
        st.divider()
        st.button("Abandon quiz", on_click=cb_quit)
        return

    st.header("📝 Build a quiz")
    topics = st.multiselect("Topics", TOPICS, default=TOPICS)
    types = st.multiselect("Question types", list(TYPE_LABEL), default=list(TYPE_LABEL),
                           format_func=lambda k: TYPE_LABEL[k])
    available = len([q for q in BANK if q["topic"] in topics and q["type"] in types])
    if available == 0:
        st.warning("No questions match those filters.")
        return
    n = st.slider("Number of questions", 1, min(available, 40), min(10, available)) \
        if available > 1 else 1
    st.caption(f"{available} questions available with these filters.")
    st.button("Start quiz", type="primary", on_click=cb_custom, args=(topics, n, types))


def page_room():
    st.header("👥 Study Room")
    st.caption("Everyone in a room gets the same 15 questions in the same order, "
               "so the room leaderboard is fair.")
    code = st.session_state.get("room")
    if not code:
        c1, c2 = st.columns(2)
        with c1:
            st.subheader("Create a room")
            if st.button("Create new room", type="primary"):
                while True:
                    code = "".join(random.choices(string.ascii_uppercase + string.digits, k=5))
                    if not run("SELECT 1 FROM rooms WHERE code=?", (code,), fetch=True):
                        break
                run("INSERT INTO rooms VALUES(?,?,?)", (code, st.session_state.name, time.time()))
                st.session_state.room = code
                st.rerun()
        with c2:
            st.subheader("Join a room")
            entered = st.text_input("Room code").strip().upper()
            if st.button("Join"):
                if run("SELECT 1 FROM rooms WHERE code=?", (entered,), fetch=True):
                    st.session_state.room = entered
                    st.rerun()
                else:
                    st.error("Room not found. Check the code.")
        return

    st.subheader(f"Room code: {code}")
    st.code(code, language=None)
    st.caption("Send friends this code plus the link to this app.")
    c1, c2 = st.columns(2)
    c1.button("Start room quiz", type="primary", on_click=cb_room, args=(code,))
    if c2.button("Leave room"):
        st.session_state.room = None
        st.rerun()
    st.subheader("Room leaderboard")
    st.button("🔄 Refresh")
    rows = run("""SELECT name, MAX(correct*100.0/total), COUNT(*) FROM scores
                  WHERE room=? GROUP BY name COLLATE NOCASE
                  ORDER BY MAX(correct*100.0/total) DESC, COUNT(*) ASC LIMIT 20""",
               (code,), fetch=True)
    if rows:
        leaderboard_table([(r[0], f"{round(r[1])}%", r[2]) for r in rows],
                          ["Player", "Best score", "Attempts"])
    else:
        st.write("No scores yet — be the first!")


def page_weak():
    st.header("🎯 My Weak Topics")
    name = st.session_state.name
    stats = topic_stats(name)
    if not stats:
        st.info("Take a quiz first — the app tracks every answer and will show where you're weakest.")
        return
    rows = []
    for t in TOPICS:
        if t in stats:
            c, n = stats[t]
            rows.append((t, round(100 * c / n), n))
    rows.sort(key=lambda r: r[1])
    for t, acc, n in rows:
        flag = "🔴" if acc < 60 else "🟡" if acc < 75 else "🟢"
        st.write(f"{flag} **{t}** — {acc}% ({n} answered)")
        st.progress(acc / 100)
    untouched = [t for t in TOPICS if t not in stats]
    if untouched:
        st.caption("Not attempted yet: " + ", ".join(untouched))
    last = last_results(name)
    n_missed = sum(1 for ok in last.values() if not ok)
    c1, c2 = st.columns(2)
    c1.button("Drill my weakest topics", type="primary", on_click=cb_weak, args=(name,))
    c2.button(f"Retry {n_missed} missed question(s)", on_click=cb_missed, args=(name,),
              disabled=n_missed == 0)


def page_leaderboard():
    st.header("🏆 Leaderboard")
    st.button("🔄 Refresh")
    t1, t2 = st.tabs(["Most points", "Best quiz"])
    with t1:
        rows = run("""SELECT name, SUM(correct), COUNT(*) FROM scores
                      GROUP BY name COLLATE NOCASE ORDER BY SUM(correct) DESC LIMIT 25""", fetch=True)
        if rows:
            leaderboard_table(rows, ["Player", "Total correct", "Quizzes"])
        else:
            st.write("No scores yet.")
    with t2:
        st.caption("Quizzes of 10+ questions only.")
        rows = run("""SELECT name, MAX(correct*100.0/total), COUNT(*) FROM scores WHERE total>=10
                      GROUP BY name COLLATE NOCASE
                      ORDER BY MAX(correct*100.0/total) DESC, COUNT(*) ASC LIMIT 25""", fetch=True)
        if rows:
            leaderboard_table([(r[0], f"{round(r[1])}%", r[2]) for r in rows],
                              ["Player", "Best score", "Quizzes"])
        else:
            st.write("No scores yet.")


# ──────────────────────────────────────────────────────────────────────────────
# APP SHELL
# ──────────────────────────────────────────────────────────────────────────────
PAGES = {"🏠 Home": page_home, "📝 Quiz": page_quiz, "👥 Study Room": page_room,
         "🎯 My Weak Topics": page_weak, "🏆 Leaderboard": page_leaderboard}

with st.sidebar:
    st.title("🧬 Study Quiz")
    entered_name = st.text_input("Your display name", value=st.session_state.get("name", ""),
                                 max_chars=20, placeholder="e.g. Sahej")
    st.session_state.name = entered_name.strip()
    st.caption("Your name is how scores and weak topics are saved. Use the same name each time.")
    nav = st.radio("Go to", list(PAGES), key="nav")
    if st.session_state.get("room"):
        st.caption(f"In room: **{st.session_state.room}**")

if nav != "🏠 Home" and not st.session_state.name:
    st.info("👈 Enter a display name in the sidebar first.")
    st.stop()

PAGES[nav]()
