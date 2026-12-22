"""Approval policy: decide WHEN an action needs a human Yes.

Pure functions - no GUI, no state. The rule of the house: auto-click mode
is NOT a safety boundary. High-impact effects always ask, whatever the
toggles say.
"""

HIGH_IMPACT_WORDS = (
    "send", "delete", "remove", "uninstall", "pay", "buy", "purchase",
    "post", "publish", "share", "submit", "checkout", "order", "confirm",
    "erase", "overwrite", "close",
)


def is_high_impact(*texts):
    """True if any label/content mentions an irreversible-ish effect."""
    blob = " ".join(t or "" for t in texts).lower()
    return any(word in blob for word in HIGH_IMPACT_WORDS)


def needs_approval(confirm_on, force_confirm=False, high_impact=False,
                   is_click=False, is_effect=False):
    """The single policy decision for any action.

    confirm_on   : the user's "Confirm clicks" toggle
    force_confirm: one-shot force (voice-originated click, social send)
    high_impact  : irreversible-ish effect -> ALWAYS True
    is_click     : a mouse click on a located point
    is_effect    : typing/pressing keys/search submission
    """
    if force_confirm or high_impact:
        return True
    if confirm_on and (is_click or is_effect):
        return True
    return False
