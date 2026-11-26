window.RESULTS = {
 "dataset": "business-documents-v1",
 "built": "2026-11-26",
 "docs": 90,
 "pilot": false,
 "types": [
  {
   "key": "formatting",
   "label": "Formatting only",
   "weight": 0.1,
   "meaning": "Every letter and digit is right; only punctuation or spacing differs",
   "harmful": false
  },
  {
   "key": "extra_text",
   "label": "Right value plus nearby text",
   "weight": 0.25,
   "meaning": "The whole right value, with nearby printed text (a count or a note) attached",
   "harmful": false
  },
  {
   "key": "same_glyph",
   "label": "Equivalent character (depends on font)",
   "weight": 0.25,
   "meaning": "Characters that are drawn the same in many fonts (0/O, 1/I/l); a format check catches it",
   "harmful": false
  },
  {
   "key": "blank",
   "label": "Left blank",
   "weight": 0.5,
   "meaning": "Left blank although the document has a value; the gap is visible in the database",
   "harmful": false
  },
  {
   "key": "confusable_id",
   "label": "Look-alike character in an ID",
   "weight": 1.0,
   "meaning": "A different character in an identifier (S/5, Z/2, B/8...): it points to the wrong record",
   "harmful": true
  },
  {
   "key": "wrong_id",
   "label": "Wrong ID",
   "weight": 1.0,
   "meaning": "An identifier with characters missing, added or replaced",
   "harmful": true
  },
  {
   "key": "wrong_value",
   "label": "Different value",
   "weight": 1.0,
   "meaning": "A different value altogether, such as text from another field or a guess",
   "harmful": true
  },
  {
   "key": "wrong_text",
   "label": "Misspelled text",
   "weight": 1.0,
   "meaning": "Text spelled differently (often \"corrected\" into a more common word)",
   "harmful": true
  },
  {
   "key": "wrong_number",
   "label": "Wrong digit in a number",
   "weight": 1.5,
   "meaning": "A wrong digit in an amount, quantity or date: a valid-looking figure that flows into totals",
   "harmful": true
  }
 ],
 "examples": {
  "wrong_value": {
   "truth": "WM",
   "value": "NM"
  },
  "blank": {
   "truth": "1.55",
   "value": "(blank)"
  },
  "confusable_id": {
   "truth": "BDU",
   "value": "BOU"
  },
  "wrong_id": {
   "truth": "MYY",
   "value": "HMY"
  },
  "wrong_number": {
   "truth": "36.0",
   "value": "35"
  },
  "formatting": {
   "truth": "68340-03",
   "value": "68340.03"
  },
  "same_glyph": {
   "truth": "YB0TS48895",
   "value": "YBOTS48895"
  },
  "wrong_text": {
   "truth": "GS 2S22181",
   "value": "GS 2522181"
  },
  "extra_text": {
   "truth": "ELECTRIC FANS, BOXED",
   "value": "ELECTRIC FANS, BOXED (248 CTN)"
  }
 },
 "providers": [
  {
   "id": "extend",
   "name": "Extend",
   "signal": "`reviewAgentScore` (1\u20135, divided by 5)",
   "values": 4027,
   "docs": 90,
   "zero_error": {
    "automated": 0,
    "pct": 0.0,
    "top_mistake": 1.0
   },
   "accuracy": {
    "wrong": 71,
    "pct": 98.23690091879811
   },
   "docs_correct": 58,
   "extra_rows": 10,
   "types": {
    "formatting": 1,
    "extra_text": 2,
    "same_glyph": 1,
    "blank": 4,
    "confusable_id": 31,
    "wrong_id": 11,
    "wrong_value": 3,
    "wrong_text": 3,
    "wrong_number": 15
   },
   "through": {
    "formatting": 1,
    "extra_text": 2,
    "same_glyph": 0,
    "blank": 0,
    "confusable_id": 29,
    "wrong_id": 8,
    "wrong_value": 2,
    "wrong_text": 2,
    "wrong_number": 10
   },
   "through_total": 54,
   "outcomes": {
    "auto_right": 3947,
    "auto_wrong": 54,
    "flag_wrong": 17,
    "flag_right": 9
   },
   "automated_pct": 99.35435808294015,
   "review_rule": "Review any review-agent score of 4 or below",
   "review_source": "docs.extend.ai, Review Agent: \"Score <= 4: Consider reviewing if you are extremely sensitive to accuracy\""
  },
  {
   "id": "llama",
   "name": "LlamaExtract",
   "signal": "`field_metadata` `confidence`",
   "values": 4027,
   "docs": 90,
   "zero_error": {
    "automated": 90,
    "pct": 2.2349143282840824,
    "top_mistake": 0.9939226197536986
   },
   "accuracy": {
    "wrong": 73,
    "pct": 98.18723615594736
   },
   "docs_correct": 65,
   "extra_rows": 0,
   "types": {
    "formatting": 2,
    "extra_text": 1,
    "same_glyph": 1,
    "blank": 0,
    "confusable_id": 26,
    "wrong_id": 20,
    "wrong_value": 5,
    "wrong_text": 3,
    "wrong_number": 15
   },
   "through": {
    "formatting": 2,
    "extra_text": 1,
    "same_glyph": 1,
    "blank": 0,
    "confusable_id": 26,
    "wrong_id": 20,
    "wrong_value": 5,
    "wrong_text": 3,
    "wrong_number": 15
   },
   "through_total": 73,
   "outcomes": {
    "auto_right": 3941,
    "auto_wrong": 73,
    "flag_wrong": 0,
    "flag_right": 13
   },
   "automated_pct": 99.67717904147008,
   "review_rule": "Review anything scored below 0.80",
   "review_source": "developers.llamaindex.ai, Extract extensions, confidence scores: worked example \"With a review threshold of 0.8\"; the docs leave the threshold to the application"
  },
  {
   "id": "reducto",
   "name": "Reducto",
   "signal": "citation `confidence` label (\"high\" or \"low\")",
   "values": 4027,
   "docs": 90,
   "zero_error": {
    "automated": 0,
    "pct": 0.0,
    "top_mistake": 0.996
   },
   "accuracy": {
    "wrong": 119,
    "pct": 97.04494661037994
   },
   "docs_correct": 55,
   "extra_rows": 8,
   "types": {
    "formatting": 0,
    "extra_text": 8,
    "same_glyph": 2,
    "blank": 1,
    "confusable_id": 24,
    "wrong_id": 26,
    "wrong_value": 6,
    "wrong_text": 9,
    "wrong_number": 43
   },
   "through": {
    "formatting": 0,
    "extra_text": 8,
    "same_glyph": 2,
    "blank": 0,
    "confusable_id": 24,
    "wrong_id": 26,
    "wrong_value": 6,
    "wrong_text": 9,
    "wrong_number": 43
   },
   "through_total": 118,
   "outcomes": {
    "auto_right": 3844,
    "auto_wrong": 118,
    "flag_wrong": 1,
    "flag_right": 64
   },
   "automated_pct": 98.38589520735039,
   "review_rule": "Review anything Reducto labels \"low\" confidence",
   "review_source": "docs.reducto.ai, citations: confidence \"high\" or \"low\"; no extraction threshold documented"
  },
  {
   "id": "unsiloed",
   "name": "Unsiloed",
   "signal": "`score.extraction_score`",
   "values": 4027,
   "docs": 90,
   "zero_error": {
    "automated": 101,
    "pct": 2.508070523963248,
    "top_mistake": 0.99
   },
   "accuracy": {
    "wrong": 48,
    "pct": 98.80804569158182
   },
   "docs_correct": 68,
   "extra_rows": 0,
   "types": {
    "formatting": 0,
    "extra_text": 2,
    "same_glyph": 1,
    "blank": 2,
    "confusable_id": 22,
    "wrong_id": 11,
    "wrong_value": 1,
    "wrong_text": 0,
    "wrong_number": 9
   },
   "through": {
    "formatting": 0,
    "extra_text": 1,
    "same_glyph": 0,
    "blank": 0,
    "confusable_id": 8,
    "wrong_id": 0,
    "wrong_value": 1,
    "wrong_text": 0,
    "wrong_number": 4
   },
   "through_total": 14,
   "outcomes": {
    "auto_right": 3533,
    "auto_wrong": 14,
    "flag_wrong": 34,
    "flag_right": 446
   },
   "automated_pct": 88.08045691581823,
   "review_rule": "Review anything scored below 0.90",
   "review_source": "docs.unsiloed.ai, confidence scores: only 0.9-1.0 is \"very likely correct\""
  }
 ]
};
