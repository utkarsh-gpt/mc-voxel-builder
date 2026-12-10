"""round 24 subjects. `cathedral` is the new, never-used photo (viewer/refs/cathedral.jpg, copied to v19/inputs, which git
ignores). `<s>_S` / `<s>_ST` are the same photo as <s> drawn with the strict prompt (S) or strict prompt + template (ST);
they are separate subjects so that each sheet gets its own split, panel selection and (cached) list."""
HINT_CATHEDRAL = ("a Gothic cathedral (a detailed scale model on a flat base): a west front with two square towers carrying tall stone spires, "
                  "a rose window and three portals, a long nave with a steep dark slate roof, flying buttresses with pinnacles along both sides")
BASE = ("st_james", "university_college", "mississauga_ss", "cathedral")
def register(SUBJ):
    SUBJ.setdefault("cathedral", ("cathedral.jpg", HINT_CATHEDRAL))
    for s in BASE:
        for v in ("S", "ST"): SUBJ.setdefault(f"{s}_{v}", SUBJ[s])
    return SUBJ
def base(s):
    for v in ("_ST", "_S"):
        if s.endswith(v): return s[: -len(v)], v[1:]
    return s, "V0"
