"""Writes content/chapter.schema.json from app/schemas.py (run from backend/)."""
import json

from .content import CONTENT_DIR
from .schemas import Chapter

if __name__ == "__main__":
    path = CONTENT_DIR / "chapter.schema.json"
    path.write_text(json.dumps(Chapter.model_json_schema(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("wrote", path)
