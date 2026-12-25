# Content pipeline (Member 3)

Run in Google Colab, in order. Prompts: [PROMPTS.md](PROMPTS.md). Shared code: `setu.py`.

| Notebook | GPU | Needs (Colab secrets) |
|---|---|---|
| 00_extract_books (PDFs to text sheet) | optional | none |
| 01_load, 02_split_tag | no | none |
| 03_levels, 05_questions | no | `GEMINI_API_KEY` |
| 04_checks | yes | `GEMINI_API_KEY`, `HF_TOKEN` |
| 06_review, 08_export | no | none |
| 07_audio | yes | `HF_TOKEN`, `SUPABASE_URL`, `SUPABASE_SERVICE_KEY` |

Accept the model conditions on Hugging Face before 04 (IndicTrans2) and 07 (Indic Parler-TTS).

## Colab limits and saving progress
- Free sessions disconnect when idle and after several hours, and a GPU is not guaranteed. `/content` is wiped.
- Every step saves to `MyDrive/setu_work` as it goes. After a disconnect, run the notebook again from the top; finished work is skipped.
- Run one notebook at a time: they share the Gemini cache file.
- Gemini free quotas are per project and per day. Check yours in AI Studio and set `SECONDS_BETWEEN_CALLS` in `setu.py`.
- Change `setu.py` only on GitHub, then delete `/content/setu` (or start a new session) to pull it.

## Real textbook text
Paste the NCERT English (and official Hindi/Marathi where it exists) into the `text` tab, one row per
paragraph, or one row per sentence if the translation's sentence count differs. L1 uses your official
text when given. L6 is always your English cell.

New sentences get new ids. Question and sentence ids from the mock are not preserved for new text,
so check `tests/` and the placement quiz after swapping.
