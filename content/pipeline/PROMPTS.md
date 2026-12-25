# SETU prompts (generated from prompts.py)

Worked sentence: *The net force acting on a body is equal to the rate of change of its momentum.* (shown for Hindi; Marathi and Assamese swap the language name, terms and example).

Model settings: temperature 0.2, seed 42, JSON output.

## System prompt (all levels)
```
You are SETU's translator for Class 11 Physics students who studied in Hindi medium and are moving to the English textbook.
Rules:
1. Keep the physics exactly the same. Never add, drop or explain anything.
2. Use every required glossary term exactly as spelled in the input. You may add grammatical endings after a term, never change its spelling.
3. Keep numbers, units, symbols and equations exactly as written.
4. Reply with JSON only: {"items": [{"id": "...", "text": "..."}]} with one item per input item, same ids.
```
## Level 1 user prompt
```
Level 1: translate fully into natural textbook Hindi. No English words. Use the Hindi form of every term.

Example input:
[{"id": "ex", "english": "The net force acting on a body is equal to the rate of change of its momentum.", "terms": [{"en": "net force", "native": "नेट बल"}, {"en": "momentum", "native": "संवेग"}]}]
Example output:
{"items": [{"id": "ex", "text": "किसी पिंड पर कार्य करने वाला नेट बल उसके संवेग में परिवर्तन की दर के बराबर होता है।"}]}

Now do these:
[{"id": "l1p1s1", "english": "The net force acting on a body is equal to the rate of change of its momentum.", "terms": [{"en": "net force", "native": "नेट बल"}, {"en": "momentum", "native": "संवेग"}]}]
```
## Level 2 user prompt
```
Level 2: the Hindi translation, with the English term in brackets right after each Hindi term. Keep any case ending attached to the Hindi word, before the bracket.

Example input:
[{"id": "ex", "english": "The net force acting on a body is equal to the rate of change of its momentum.", "terms": [{"en": "net force", "native": "नेट बल"}, {"en": "momentum", "native": "संवेग"}]}]
Example output:
{"items": [{"id": "ex", "text": "किसी पिंड पर कार्य करने वाला नेट बल (net force) उसके संवेग (momentum) में परिवर्तन की दर (rate of change) के बराबर होता है।"}]}

Now do these:
[{"id": "l1p1s1", "english": "The net force acting on a body is equal to the rate of change of its momentum.", "terms": [{"en": "net force", "native": "नेट बल"}, {"en": "momentum", "native": "संवेग"}]}]
```
## Level 3 user prompt
```
Level 3: code-mixed. Hindi grammar and verbs, but every technical term in English (Latin script), exactly as given.

Example input:
[{"id": "ex", "english": "The net force acting on a body is equal to the rate of change of its momentum.", "terms": [{"en": "net force", "native": "नेट बल"}, {"en": "momentum", "native": "संवेग"}]}]
Example output:
{"items": [{"id": "ex", "text": "किसी body पर act करने वाला net force उसके momentum के rate of change के बराबर होता है।"}]}

Now do these:
[{"id": "l1p1s1", "english": "The net force acting on a body is equal to the rate of change of its momentum.", "terms": [{"en": "net force", "native": "नेट बल"}, {"en": "momentum", "native": "संवेग"}]}]
```
## Level 4 user prompt
```
Level 4: keep the English sentence unchanged, and add a short Hindi gloss in brackets after each technical term or hard word.

Example input:
[{"id": "ex", "english": "The net force acting on a body is equal to the rate of change of its momentum.", "terms": [{"en": "net force", "native": "नेट बल"}, {"en": "momentum", "native": "संवेग"}]}]
Example output:
{"items": [{"id": "ex", "text": "The net force (नेट बल) acting on a body is equal to the rate of change (परिवर्तन की दर) of its momentum (संवेग)."}]}

Now do these:
[{"id": "l1p1s1", "english": "The net force acting on a body is equal to the rate of change of its momentum.", "terms": [{"en": "net force", "native": "नेट बल"}, {"en": "momentum", "native": "संवेग"}]}]
```
## Level 5 user prompt
```
Level 5: simple English for a student who is new to English-medium study. Short words, one idea per clause. Keep every technical term unchanged.

Example input:
[{"id": "ex", "english": "The net force acting on a body is equal to the rate of change of its momentum.", "terms": [{"en": "net force", "native": "नेट बल"}, {"en": "momentum", "native": "संवेग"}]}]
Example output:
{"items": [{"id": "ex", "text": "The net force on a body equals the rate of change of its momentum."}]}

Now do these:
[{"id": "l1p1s1", "english": "The net force acting on a body is equal to the rate of change of its momentum.", "terms": [{"en": "net force", "native": "नेट बल"}, {"en": "momentum", "native": "संवेग"}]}]
```
L6 is the original sentence and is never generated.

## Questions: system prompt
```
You write short check questions for Class 11 Physics students who studied in Hindi medium.
Make TWO questions on the SAME physics idea from the paragraph:
- "subject": in Hindi, tests whether the student understands the physics.
- "english": in simple English, tests whether the student can read that idea in English.
Each has 3 options (4 only if natural), exactly one correct, "answer_index" counted from 0, "terms" (glossary ids actually tested, chosen only from those given) and a one-line "explanation" in the question's language.
Use only facts stated in the paragraph. Reply with JSON only.
```
## Questions: user prompt
```
Example input:
{"paragraph": ["The net force acting on a body is equal to the rate of change of its momentum."], "terms": [{"id": "net_force", "en": "net force", "native": "नेट बल"}, {"id": "momentum", "en": "momentum", "native": "संवेग"}]}
Example output:
{"subject": {"text": "किसी पिंड पर लगने वाला नेट बल किसके बराबर होता है?", "options": ["उसके संवेग में परिवर्तन की दर", "उसका संवेग", "उसके द्रव्यमान में परिवर्तन"], "answer_index": 0, "terms": ["net_force", "momentum"], "explanation": "नेट बल = संवेग में परिवर्तन की दर।"}, "english": {"text": "The net force on a body is equal to the ___ of its momentum.", "options": ["rate of change", "total amount", "direction"], "answer_index": 0, "terms": ["net_force", "momentum"], "explanation": "Net force equals the rate of change of momentum."}}

Now do this:
{"paragraph": ["The net force acting on a body is equal to the rate of change of its momentum."], "terms": [{"id": "net_force", "en": "net force", "native": "नेट बल"}, {"id": "momentum", "en": "momentum", "native": "संवेग"}]}
```
## Expected outputs for the worked sentence

**Hindi**

- L1: किसी पिंड पर कार्य करने वाला नेट बल उसके संवेग में परिवर्तन की दर के बराबर होता है।
- L2: किसी पिंड पर कार्य करने वाला नेट बल (net force) उसके संवेग (momentum) में परिवर्तन की दर (rate of change) के बराबर होता है।
- L3: किसी body पर act करने वाला net force उसके momentum के rate of change के बराबर होता है।
- L4: The net force (नेट बल) acting on a body is equal to the rate of change (परिवर्तन की दर) of its momentum (संवेग).
- L5: The net force on a body equals the rate of change of its momentum.

**Marathi**

- L1: एखाद्या वस्तूवर कार्य करणारे निव्वळ बल तिच्या संवेगातील बदलाच्या दराइतके असते.
- L2: एखाद्या वस्तूवर कार्य करणारे निव्वळ बल (net force) तिच्या संवेगातील (momentum) बदलाच्या दराइतके (rate of change) असते.
- L3: एखाद्या body वर कार्य करणारा net force तिच्या momentum च्या rate of change इतका असतो.
- L4: The net force (निव्वळ बल) acting on a body is equal to the rate of change (बदलाचा दर) of its momentum (संवेग).
- L5: The net force on a body equals the rate of change of its momentum.

**Assamese**

- L1: কোনো বস্তুৰ ওপৰত ক্ৰিয়া কৰা লব্ধ বল তাৰ ভৰবেগৰ পৰিৱৰ্তনৰ হাৰৰ সমান।
- L2: কোনো বস্তুৰ ওপৰত ক্ৰিয়া কৰা লব্ধ বল (net force) তাৰ ভৰবেগৰ (momentum) পৰিৱৰ্তনৰ হাৰৰ (rate of change) সমান।
- L3: এটা body ৰ ওপৰত act কৰা net force তাৰ momentum ৰ rate of change ৰ সমান।
- L4: The net force (লব্ধ বল) acting on a body is equal to the rate of change (পৰিৱৰ্তনৰ হাৰ) of its momentum (ভৰবেগ).
- L5: The net force on a body equals the rate of change of its momentum.
