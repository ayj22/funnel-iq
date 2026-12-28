"""What each figure and section on the screen is, why it matters and how it helps."""
from agent.explain import md

PROBLEM = "A drop-off that affects one group of shoppers hides inside the overall conversion rate."

NOTES = {
    "Friction point": ("One group of shoppers that falls behind at one step.",
        "The overall rate hides it, because other groups make up for it.",
        "Start with the first one. It loses the most orders."),
    "Experiment card": ("A ready plan for a test of a fix.",
        "A gap shows where people stop, not why.",
        "Hand it to your product team to run."),
    "Orders lost per week": ("Value of the orders this group would bring if it did as well as others.",
        "It turns a percentage into money.",
        "Compare it with the cost of the fix."),
    "Continue today": ("Share of this group that goes on to the next step.",
        "The gap to other shoppers is the room to improve.",
        "It is the number the fix must raise."),
    "Visitors per group": ("Visitors needed in each half of the test.",
        "With fewer, luck can look like success.",
        "Do not stop the test before you reach it."),
    "Where every segment stands": ("Each group's gap to other shoppers at each step.",
        "It shows whether a problem is in one group or everywhere.",
        "Look for the darkest red cells."),
    "Brief": ("A short summary of the figures on this page, in plain words.",
        "Leaders need the point first, not a chart to decode.",
        "Copy it into a message. Any figure that is not in the facts is rejected."),
}


def tip(name: str) -> str:
    """For the `help` of a Streamlit element."""
    return md(NOTES[name])
