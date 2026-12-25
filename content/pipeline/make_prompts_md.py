from pathlib import Path
import prompts as p

items = [{"id": "l1p1s1", "english": p.EXAMPLE_EN,
          "terms": [{"en": "net force", "native": "नेट बल"}, {"en": "momentum", "native": "संवेग"}]}]
out = ["# SETU prompts (generated from prompts.py)", "",
       "Worked sentence: *" + p.EXAMPLE_EN + "* (shown for Hindi; Marathi and Assamese swap the language name, terms and example).",
       "", "Model settings: temperature 0.2, seed 42, JSON output.", "", "## System prompt (all levels)", "```", p.level_system("hi"), "```"]
for lv in range(1, 6):
    out += [f"## Level {lv} user prompt", "```", p.level_prompt(lv, "hi", items), "```"]
out += ["L6 is the original sentence and is never generated.", "", "## Questions: system prompt", "```", p.question_system("hi"), "```",
        "## Questions: user prompt", "```",
        p.question_prompt("hi", [p.EXAMPLE_EN], [{"id": "net_force", "en": "net force", "native": "नेट बल"}, {"id": "momentum", "en": "momentum", "native": "संवेग"}]), "```",
        "## Expected outputs for the worked sentence", ""]
for lang, ex in p.EXAMPLE_OUT.items():
    out += [f"**{p.LANG_NAME[lang]}**", ""] + [f"- L{k}: {ex[k]}" for k in sorted(ex)] + [""]
Path(__file__).with_name("PROMPTS.md").write_text("\n".join(out), encoding="utf-8")
