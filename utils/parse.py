"""Score one reply.

Rule, fixed before the pilot: a container reply is valid only if it names exactly one of the two containers of its story
(whole word, singular or plural, any case); a yes/no reply is valid only if it contains exactly one of "yes" and "no"
as a whole word. Anything else is "invalid"; an empty reply or an API failure is recorded separately by the runner and
never re-asked to get a different answer.
"""
import re


def classify(reply, original, new):
    """'original', 'new', or 'invalid'."""
    return _exactly_one(reply, {"original": rf"{re.escape(original.lower())}(e?s)?", "new": rf"{re.escape(new.lower())}(e?s)?"})


def classify_yes_no(reply):
    """'yes', 'no', or 'invalid'."""
    return _exactly_one(reply, {"yes": "yes", "no": "no"})


def _exactly_one(reply, patterns):
    text = (reply or "").lower()
    hits = {label for label, pat in patterns.items() if re.search(rf"\b{pat}\b", text)}
    return hits.pop() if len(hits) == 1 else "invalid"
