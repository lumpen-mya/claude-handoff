"""pad.py <tokens for the system prompt> <tokens for CLAUDE.md> <folder>: a heavy start, the same text every time (system.txt, CLAUDE.md)."""
import random, sys
R = random.Random(7)
TEAM = "Harbor Orchid Quarry Lantern Meadow Falcon Copper Willow Summit Juniper Anchor Cobalt Maple Raven Prairie Tundra Velvet Zephyr".split()
WHAT = "invoice export|warehouse labels|shift planning|badge printing|visitor parking|catering orders|van routing|cold storage alarms|lost property|meeting room signs|uniform sizes|holiday calendar|supplier onboarding|return shipments|floor cleaning|first aid kits".split("|")
HOW = ["Requests arrive before {h}:00 and are answered the same day by the {t} desk.", "The {t} desk keeps the paper copy for {n} months and then shreds it.",
       "If the form is missing a cost centre, send it back once and close it after {n} days.", "Changes are announced on the board next to entrance {n} on the first Monday of the month.",
       "Ask {t} for a spare key; it is signed out for at most {n} hours.", "The yearly review happens in week {n} together with {t}.",
       "Photos are taken from two sides, with the label readable, and stored under the year.", "Nobody orders more than {n} boxes at a time without asking {t} first."]


def text(tokens, title):
    out, size, i = [f"# {title}\n\nBackground about the office. None of it concerns the code in this folder or the work asked for here.\n"], 0, 0
    while size < tokens * 2.93:
        i += 1
        s = f"\n## {i}. {R.choice(TEAM)}: {R.choice(WHAT)}\n" + " ".join(h.format(h=R.randint(8, 17), n=R.randint(2, 52), t=R.choice(TEAM)) for h in R.sample(HOW, 6)) + "\n"
        out.append(s)
        size += len(s)
    return "".join(out)


open(sys.argv[3] + "/system.txt", "w").write(text(int(sys.argv[1]), "Office handbook, part one"))
open(sys.argv[3] + "/CLAUDE.md", "w").write(text(int(sys.argv[2]), "Office handbook, part two"))
