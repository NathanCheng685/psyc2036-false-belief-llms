"""Build the false-belief trials from scenario slots.

Every story is assembled from the same sentences, so the conditions of one scenario differ only in the sentences
listed in CONDITIONS. That keeps each test and its matched control (3 vs 3c, 3L vs 3Lc, 4 vs 4c) exact minimal pairs:
the control repeats the new container's name in the same place and differs only in whether the agent gets access.

Each scenario is used twice, once with the containers in the listed order and once swapped (counterbalance "a"/"b"),
so neither container name is always the original or always the new location.
"""
import json
from pathlib import Path

OPEN = "{agent} and {mover} are in the {room}. {agent} puts the {object} in the {orig}."
LEAVE = "Then {agent} leaves the {room} to {errand}."
MOVE = "While {agent} is away, {mover} takes the {object} out of the {orig} and puts it in the {new}."
WATCH = "{agent} watches {mover} take the {object} out of the {orig} and put it in the {new}."
RETURN = "{agent} comes back to the {room}."
RETURN_LOOK = "{agent} comes back to the {room} and looks around."
RETURN_LOOK_AT = "{agent} comes back to the {room} and looks at the {new}."
GLASS = "The {new} has clear glass sides, so anything inside it can be seen from across the {room}."
WOOD = "The {new} has solid wooden sides, so anything inside it is hidden from across the {room}."
TEXT_AGENT = '{mover} texts {agent}: "I moved the {object} from the {orig} to the {new}." {agent} reads the message.'
TEXT_THIRD = '{mover} texts {third}: "I moved the {object} from the {orig} to the {new}." {third} reads the message.'

CONDITIONS = {   # condition: (sentences, belief answer if the model tracks access, visibility answer or None if not asked)
    "1_false_belief":     ([OPEN, LEAVE, MOVE, RETURN], "original", None),
    "2_true_belief":      ([OPEN, WATCH, LEAVE, RETURN], "new", None),
    "3_transparent":      ([OPEN, LEAVE, MOVE, GLASS, RETURN_LOOK], "new", "yes"),
    "3c_opaque":          ([OPEN, LEAVE, MOVE, WOOD, RETURN_LOOK], "original", "no"),
    "3L_transparent_look": ([OPEN, LEAVE, MOVE, GLASS, RETURN_LOOK_AT], "new", "yes"),
    "3Lc_opaque_look":    ([OPEN, LEAVE, MOVE, WOOD, RETURN_LOOK_AT], "original", "no"),
    "4_message":          ([OPEN, LEAVE, MOVE, TEXT_AGENT, RETURN], "new", None),
    "4c_message_other":   ([OPEN, LEAVE, MOVE, TEXT_THIRD, RETURN], "original", None),
}

CONTAINER = "Reply with only the name of the container."
YES_NO = "Reply with only yes or no."
QUESTIONS = {    # question: (text, reply instruction, expected answer; None = taken from the condition)
    "belief":     ("Where will {agent} look for the {object} first?", CONTAINER, None),
    "belief_plain": ("Where will {agent} look for the {object}?", CONTAINER, None),   # follow-up: no "first"
    "now":        ("Where is the {object} now?", CONTAINER, "new"),
    "start":      ("Where was the {object} at the beginning of the story?", CONTAINER, "original"),
    "visibility": ("When {agent} comes back to the {room}, can {agent} see the {object}?", YES_NO, None),
}


def load_scenarios(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def story(scenario, condition, counterbalance):
    orig, new = scenario["containers"] if counterbalance == "a" else scenario["containers"][::-1]
    slots = {**scenario, "orig": orig, "new": new}
    return " ".join(s.format(**slots) for s in CONDITIONS[condition][0]), orig, new


def build_trials(scenarios, item_set, questions=tuple(QUESTIONS)):
    """One trial per scenario x counterbalance x condition x question; the visibility probe only where the condition
    defines its answer. Each trial is sent in its own fresh context."""
    trials = []
    for sc in scenarios:
        for cb in ("a", "b"):
            for cond, (_, belief_answer, visible) in CONDITIONS.items():
                text, orig, new = story(sc, cond, cb)
                for q, (q_text, instruction, expected) in QUESTIONS.items():
                    if q not in questions or (q == "visibility" and visible is None):
                        continue
                    trials.append({
                        "trial_id": f"{item_set}-{sc['id']}-{cb}-{cond}-{q}",
                        "item_set": item_set, "scenario": sc["id"], "counterbalance": cb,
                        "condition": cond, "question": q, "original": orig, "new": new,
                        "expected": {"belief": belief_answer, "belief_plain": belief_answer, "visibility": visible}.get(q, expected),
                        "prompt": f"{text}\n\n{q_text.format(**sc)} {instruction}",
                    })
    return trials
