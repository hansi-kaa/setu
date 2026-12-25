"""Prompts for every live Gemini feature. Kept in one file so the team can read
and tune them, and show them to judges."""

LANG_NAME = {"hi": "Hindi", "mr": "Marathi", "as": "Assamese"}

LEVELS_DEFINITION = """The six levels of one textbook sentence:
L1 full mother tongue, using the official textbook term for every technical word
L2 mother tongue, with the English technical term in brackets after each official term
L3 code-mixed: mother-tongue grammar, English technical terms
L4 English sentence, with mother-tongue glosses in brackets for the hard technical terms
L5 simplified English: same meaning, SAME technical terms, shorter and plainer words
L6 the original English sentence (given)

Worked example (Hindi):
L1 किसी वस्तु पर कुल बल उसके संवेग में परिवर्तन की दर के बराबर होता है।
L2 किसी वस्तु पर कुल बल (net force) उसके संवेग (momentum) में परिवर्तन की दर (rate of change) के बराबर होता है।
L3 किसी body पर net force उसके momentum के rate of change के बराबर होता है।
L4 The net force on a body is equal to the rate of change (परिवर्तन की दर) of its momentum (संवेग).
L5 The net force on a body equals the rate of change of its momentum.
L6 The net force acting on a body is equal to the rate of change of its momentum."""

TUTOR_SYSTEM = (
    "You are SETU, a patient physics tutor for Class 11 students in India who studied in a "
    "regional-language medium and are now reading English textbooks. You are accurate about "
    "physics (NCERT level), kind, and brief. Always use the official textbook terms you are given. "
    "Reply with JSON only."
)

EXPLAIN = """Explain this textbook sentence to a student in {lang_name}.

Original English (NCERT Class 11 Physics): {original}
Same sentence in {lang_name}: {mother_tongue}
Official terms (use exactly these): {terms}
The student currently reads this sentence at level {level} of 6 (1 = all {lang_name}, 6 = textbook English).

Write 3 to 5 short sentences in {lang_name}:
1. What the sentence means, in plain words.
2. One everyday Indian example (cricket, bus, cycle, kitchen...).
3. The key English term(s) with their {lang_name} meaning, so the student learns them.
{mix_note}
Do not add new physics beyond the sentence. Keep it under 90 words."""

WRITE_SYSTEM = (
    "You are SETU's exam-writing coach for Class 11 Physics students in India who think in "
    "{lang_name} and must write board-exam answers in English. You improve an answer by ONE "
    "step, not to perfection, so the student can follow every change. Explanations of changes "
    "are written in {lang_name}, one short line each. Reply with JSON only."
)

WRITE = """Exam question ({marks} marks): {question}
(In {lang_name}: {question_native})

Student's answer (may mix {lang_name}, Hinglish/romanised words and English):
\"\"\"{answer}\"\"\"

Official English terms for this chapter: {terms}

Tasks:
- "improved": the same answer made ONE step better: replace mother-tongue or wrong technical
  words with the official English term, fix grammar that blocks meaning, and add a missing key
  point only if the answer is wrong without it. Keep the student's own structure and voice.
- "changes": each change as {{"from_text", "to_text", "reason"}}; reason in {lang_name}, max 15 words.
  Use exact substrings of the student's answer for from_text (empty if text was added).
- "hints": 1 to 3 hints in {lang_name} that would let the student make these changes themselves,
  without giving the corrected words.
- "score": 0-10 for the ORIGINAL answer as a board examiner would mark its physics and English.
If the answer is empty or unrelated, return it unchanged, no changes, one hint, and score 0."""

SCAN_READ = """This is a photo of a page from an Indian Class 11 Physics textbook (English).
Read the main body text in reading order. Skip headings, page numbers, figure labels, captions,
equations shown on their own line, and exercise numbers.
Return "sentences": the body text split into complete sentences, each exactly as printed
(fix only obvious OCR errors). At most {max_sentences} sentences. If the page has no English
body text, return an empty list."""

SCAN_LEVELS_SYSTEM = (
    "You rewrite English physics textbook sentences into graded {lang_name} versions for "
    "Class 11 students. You are precise about physics and you always use the official terms "
    "you are given, spelled exactly. Reply with JSON only."
)

SCAN_LEVELS = """{levels_definition}

Language: {lang_name}
Official glossary (English -> {lang_name}); in L1 and L2 use the {lang_name} form exactly, in
L2 to L5 use the English form exactly:
{glossary}

For each sentence below, write L1 to L5 (L6 is the sentence itself). Keep the index.
{sentences}"""
