window.RESULTS = {
 "built": "2026-12-01",
 "docs": 42,
 "pages": 136,
 "questions": 372,
 "model": "Claude Haiku 5.5",
 "top_k": 10,
 "reader_runs": 4,
 "sets": [
  {
   "id": "base",
   "label": "Base set",
   "docs": 25,
   "pages": 85,
   "questions": 248
  },
  {
   "id": "hard-1",
   "label": "Hard-layouts set",
   "docs": 17,
   "pages": 51,
   "questions": 124
  }
 ],
 "families": [
  {
   "key": "lookup",
   "label": "Lookup",
   "keep": "A value in an ordinary ruled table",
   "count": 53,
   "example": "What is the shear nut maximum for 1/4-28 in the recommended torque values for steel tension nuts table of the MP 43-7C hardware: bolts, nuts and torque practices?",
   "answer": "128 in.-lb"
  },
  {
   "key": "columns",
   "label": "Columns",
   "keep": "The order of steps that run across a column break",
   "count": 20,
   "example": "What follows \"hold the bolt head with a box wrench\" in the nut removal steps of the MP 43-7C hardware: bolts, nuts and torque practices?",
   "answer": "Break the nut loose with a steady pull"
  },
  {
   "key": "hierarchy",
   "label": "Hierarchy",
   "keep": "A value under two or three levels of headings, in a row group",
   "count": 45,
   "example": "What is the corrosion-resistant steel, single shear for 5/16 (nas close tolerance) in the bolt shear strength table of the MP 43-7C hardware: bolts, nuts and torque practices?",
   "answer": "10712 lb"
  },
  {
   "key": "continuation",
   "label": "Continuation",
   "keep": "A row on a page whose table headings were printed on the page before",
   "count": 63,
   "example": "In the MP 43-7C hardware: bolts, nuts and torque practices table of hex nut dimensions, what washer face is listed for AN17?",
   "answer": "0.780 in."
  },
  {
   "key": "dense",
   "label": "Dense",
   "keep": "A value in a small-print table of near-identical numbers",
   "count": 50,
   "example": "In the copper wire tables table of Wire table, annealed copper, English units, what ohms per 1,000 ft, 50 °C is listed for gage 7?",
   "answer": "0.53721 ohms"
  },
  {
   "key": "footnote",
   "label": "Footnote",
   "keep": "A marked cell whose note gives the value that applies",
   "count": 53,
   "example": "In the MP 43-7C hardware: bolts, nuts and torque practices table of safety wire diameter by fastener size, what is the spring tension for 1/4 if the fastener is in an engine compartment?",
   "answer": "0.037 in."
  },
  {
   "key": "equation",
   "label": "Equation",
   "keep": "The numerator, denominator or subtracted term of a displayed formula",
   "count": 68,
   "example": "What gets divided in the conduction rate expression in the Heat Transfer handbook section on Conduction Through Walls and Pipes?",
   "answer": "T_h - T_c"
  },
  {
   "key": "rotation",
   "label": "Rotation",
   "keep": "A value in a table printed sideways",
   "count": 20,
   "example": "What is the clamp spacing level flight for Coaxial RG-400 in the bend radius and clamp spacing for wire bundles table of the MP 43-11A electrical wiring and circuit protection practices?",
   "answer": "2.9 in."
  }
 ],
 "sources": [
  {
   "id": "reference",
   "name": "Reference transcript",
   "reference": true,
   "settings": "A faithful transcript of every page, typed from the generator",
   "config": [],
   "answers": {
    "correct": 370,
    "wrong": 0,
    "not_answered": 2
   },
   "runs": [
    {
     "correct": 370,
     "wrong": 0,
     "not_answered": 2
    },
    {
     "correct": 371,
     "wrong": 0,
     "not_answered": 1
    },
    {
     "correct": 371,
     "wrong": 0,
     "not_answered": 1
    },
    {
     "correct": 370,
     "wrong": 1,
     "not_answered": 1
    }
   ],
   "by_set": {
    "base": {
     "correct": 248,
     "wrong": 0,
     "not_answered": 0
    },
    "hard-1": {
     "correct": 122,
     "wrong": 0,
     "not_answered": 2
    }
   },
   "parse": {
    "correct": 372,
    "wrong_association": 0,
    "value_missing": 0,
    "formula_lost": 0,
    "reading_order": 0,
    "unscoreable": 0
   },
   "retrieval": {
    "correct": 372,
    "evidence_page_not_retrieved": 0,
    "wrong_association": 0,
    "value_missing": 0,
    "formula_lost": 0,
    "reading_order": 0,
    "unscoreable": 0
   },
   "families": {
    "lookup": {
     "correct": 53,
     "wrong": 0,
     "not_answered": 0
    },
    "columns": {
     "correct": 20,
     "wrong": 0,
     "not_answered": 0
    },
    "hierarchy": {
     "correct": 45,
     "wrong": 0,
     "not_answered": 0
    },
    "continuation": {
     "correct": 61,
     "wrong": 0,
     "not_answered": 2
    },
    "dense": {
     "correct": 50,
     "wrong": 0,
     "not_answered": 0
    },
    "footnote": {
     "correct": 53,
     "wrong": 0,
     "not_answered": 0
    },
    "equation": {
     "correct": 68,
     "wrong": 0,
     "not_answered": 0
    },
    "rotation": {
     "correct": 20,
     "wrong": 0,
     "not_answered": 0
    }
   }
  },
  {
   "id": "extend",
   "name": "Extend",
   "reference": false,
   "settings": "https://docs.extend.ai/2026-02-09/parsing/best-practices; https://docs.extend.ai/2026-02-09/model-versioning/parse/parse-performance",
   "config": [
    {
     "name": "engine",
     "value": "parse_performance"
    },
    {
     "name": "target",
     "value": "markdown"
    },
    {
     "name": "chunkingStrategy.type",
     "value": "page"
    },
    {
     "name": "engineVersion",
     "value": "2.5.0"
    },
    {
     "name": "blockOptions.formulas.enabled",
     "value": "true"
    },
    {
     "name": "blockOptions.tables.targetFormat",
     "value": "html"
    },
    {
     "name": "blockOptions.tables.agentic.enabled",
     "value": "true"
    },
    {
     "name": "blockOptions.tables.tableHeaderContinuationEnabled",
     "value": "true"
    },
    {
     "name": "blockOptions.text.agentic.enabled",
     "value": "true"
    }
   ],
   "answers": {
    "correct": 340,
    "wrong": 1,
    "not_answered": 31
   },
   "runs": [
    {
     "correct": 340,
     "wrong": 1,
     "not_answered": 31
    },
    {
     "correct": 336,
     "wrong": 1,
     "not_answered": 35
    },
    {
     "correct": 336,
     "wrong": 4,
     "not_answered": 32
    },
    {
     "correct": 334,
     "wrong": 4,
     "not_answered": 34
    }
   ],
   "by_set": {
    "base": {
     "correct": 231,
     "wrong": 0,
     "not_answered": 17
    },
    "hard-1": {
     "correct": 109,
     "wrong": 1,
     "not_answered": 14
    }
   },
   "parse": {
    "correct": 342,
    "wrong_association": 29,
    "value_missing": 0,
    "formula_lost": 1,
    "reading_order": 0,
    "unscoreable": 0
   },
   "retrieval": {
    "correct": 330,
    "evidence_page_not_retrieved": 2,
    "wrong_association": 36,
    "value_missing": 3,
    "formula_lost": 1,
    "reading_order": 0,
    "unscoreable": 0
   },
   "families": {
    "lookup": {
     "correct": 53,
     "wrong": 0,
     "not_answered": 0
    },
    "columns": {
     "correct": 20,
     "wrong": 0,
     "not_answered": 0
    },
    "hierarchy": {
     "correct": 45,
     "wrong": 0,
     "not_answered": 0
    },
    "continuation": {
     "correct": 49,
     "wrong": 0,
     "not_answered": 14
    },
    "dense": {
     "correct": 50,
     "wrong": 0,
     "not_answered": 0
    },
    "footnote": {
     "correct": 42,
     "wrong": 0,
     "not_answered": 11
    },
    "equation": {
     "correct": 61,
     "wrong": 1,
     "not_answered": 6
    },
    "rotation": {
     "correct": 20,
     "wrong": 0,
     "not_answered": 0
    }
   }
  },
  {
   "id": "landing",
   "name": "LandingAI",
   "reference": false,
   "settings": "https://docs.landing.ai/dpt3/parse-models",
   "config": [
    {
     "name": "model",
     "value": "dpt-3-pro-latest"
    },
    {
     "name": "service_tier",
     "value": "standard"
    }
   ],
   "answers": {
    "correct": 311,
    "wrong": 7,
    "not_answered": 54
   },
   "runs": [
    {
     "correct": 311,
     "wrong": 7,
     "not_answered": 54
    },
    {
     "correct": 314,
     "wrong": 10,
     "not_answered": 48
    },
    {
     "correct": 311,
     "wrong": 9,
     "not_answered": 52
    },
    {
     "correct": 312,
     "wrong": 7,
     "not_answered": 53
    }
   ],
   "by_set": {
    "base": {
     "correct": 211,
     "wrong": 4,
     "not_answered": 33
    },
    "hard-1": {
     "correct": 100,
     "wrong": 3,
     "not_answered": 21
    }
   },
   "parse": {
    "correct": 246,
    "wrong_association": 88,
    "value_missing": 5,
    "formula_lost": 33,
    "reading_order": 0,
    "unscoreable": 0
   },
   "retrieval": {
    "correct": 240,
    "evidence_page_not_retrieved": 0,
    "wrong_association": 90,
    "value_missing": 10,
    "formula_lost": 32,
    "reading_order": 0,
    "unscoreable": 0
   },
   "families": {
    "lookup": {
     "correct": 50,
     "wrong": 0,
     "not_answered": 3
    },
    "columns": {
     "correct": 20,
     "wrong": 0,
     "not_answered": 0
    },
    "hierarchy": {
     "correct": 39,
     "wrong": 0,
     "not_answered": 6
    },
    "continuation": {
     "correct": 56,
     "wrong": 0,
     "not_answered": 7
    },
    "dense": {
     "correct": 41,
     "wrong": 0,
     "not_answered": 9
    },
    "footnote": {
     "correct": 20,
     "wrong": 5,
     "not_answered": 28
    },
    "equation": {
     "correct": 65,
     "wrong": 2,
     "not_answered": 1
    },
    "rotation": {
     "correct": 20,
     "wrong": 0,
     "not_answered": 0
    }
   }
  },
  {
   "id": "llama",
   "name": "LlamaParse",
   "reference": false,
   "settings": "https://developers.llamaindex.ai/llamaparse/parse/guides/tiers/",
   "config": [
    {
     "name": "tier",
     "value": "agentic_plus"
    },
    {
     "name": "version",
     "value": "latest"
    }
   ],
   "answers": {
    "correct": 349,
    "wrong": 9,
    "not_answered": 14
   },
   "runs": [
    {
     "correct": 349,
     "wrong": 9,
     "not_answered": 14
    },
    {
     "correct": 347,
     "wrong": 9,
     "not_answered": 16
    },
    {
     "correct": 348,
     "wrong": 9,
     "not_answered": 15
    },
    {
     "correct": 351,
     "wrong": 10,
     "not_answered": 11
    }
   ],
   "by_set": {
    "base": {
     "correct": 238,
     "wrong": 5,
     "not_answered": 5
    },
    "hard-1": {
     "correct": 111,
     "wrong": 4,
     "not_answered": 9
    }
   },
   "parse": {
    "correct": 354,
    "wrong_association": 14,
    "value_missing": 2,
    "formula_lost": 2,
    "reading_order": 0,
    "unscoreable": 0
   },
   "retrieval": {
    "correct": 352,
    "evidence_page_not_retrieved": 0,
    "wrong_association": 13,
    "value_missing": 5,
    "formula_lost": 2,
    "reading_order": 0,
    "unscoreable": 0
   },
   "families": {
    "lookup": {
     "correct": 53,
     "wrong": 0,
     "not_answered": 0
    },
    "columns": {
     "correct": 20,
     "wrong": 0,
     "not_answered": 0
    },
    "hierarchy": {
     "correct": 45,
     "wrong": 0,
     "not_answered": 0
    },
    "continuation": {
     "correct": 53,
     "wrong": 0,
     "not_answered": 10
    },
    "dense": {
     "correct": 50,
     "wrong": 0,
     "not_answered": 0
    },
    "footnote": {
     "correct": 43,
     "wrong": 6,
     "not_answered": 4
    },
    "equation": {
     "correct": 65,
     "wrong": 3,
     "not_answered": 0
    },
    "rotation": {
     "correct": 20,
     "wrong": 0,
     "not_answered": 0
    }
   }
  },
  {
   "id": "reducto",
   "name": "Reducto",
   "reference": false,
   "settings": "https://docs.reducto.ai/parse/r-1",
   "config": [
    {
     "name": "settings.model",
     "value": "r-1"
    },
    {
     "name": "retrieval.chunking.chunk_mode",
     "value": "page"
    }
   ],
   "answers": {
    "correct": 353,
    "wrong": 10,
    "not_answered": 9
   },
   "runs": [
    {
     "correct": 353,
     "wrong": 10,
     "not_answered": 9
    },
    {
     "correct": 352,
     "wrong": 9,
     "not_answered": 11
    },
    {
     "correct": 349,
     "wrong": 7,
     "not_answered": 16
    },
    {
     "correct": 351,
     "wrong": 9,
     "not_answered": 12
    }
   ],
   "by_set": {
    "base": {
     "correct": 235,
     "wrong": 7,
     "not_answered": 6
    },
    "hard-1": {
     "correct": 118,
     "wrong": 3,
     "not_answered": 3
    }
   },
   "parse": {
    "correct": 357,
    "wrong_association": 12,
    "value_missing": 3,
    "formula_lost": 0,
    "reading_order": 0,
    "unscoreable": 0
   },
   "retrieval": {
    "correct": 343,
    "evidence_page_not_retrieved": 0,
    "wrong_association": 22,
    "value_missing": 7,
    "formula_lost": 0,
    "reading_order": 0,
    "unscoreable": 0
   },
   "families": {
    "lookup": {
     "correct": 51,
     "wrong": 1,
     "not_answered": 1
    },
    "columns": {
     "correct": 20,
     "wrong": 0,
     "not_answered": 0
    },
    "hierarchy": {
     "correct": 45,
     "wrong": 0,
     "not_answered": 0
    },
    "continuation": {
     "correct": 59,
     "wrong": 1,
     "not_answered": 3
    },
    "dense": {
     "correct": 47,
     "wrong": 1,
     "not_answered": 2
    },
    "footnote": {
     "correct": 45,
     "wrong": 7,
     "not_answered": 1
    },
    "equation": {
     "correct": 66,
     "wrong": 0,
     "not_answered": 2
    },
    "rotation": {
     "correct": 20,
     "wrong": 0,
     "not_answered": 0
    }
   }
  },
  {
   "id": "unsiloed",
   "name": "Unsiloed",
   "reference": false,
   "settings": "https://www.unsiloed.ai/docs/api-reference/parser/parse-document",
   "config": [
    {
     "name": "mode",
     "value": "agentic"
    },
    {
     "name": "merge_tables",
     "value": "false"
    },
    {
     "name": "enhance_reading_order",
     "value": "true"
    },
    {
     "name": "validate_segments",
     "value": "[\"Table\", \"Formula\"]"
    },
    {
     "name": "segment_analysis",
     "value": "{\"Table\": {\"html\": \"VLM\", \"markdown\": \"VLM\"}}"
    }
   ],
   "answers": {
    "correct": 331,
    "wrong": 3,
    "not_answered": 38
   },
   "runs": [
    {
     "correct": 331,
     "wrong": 3,
     "not_answered": 38
    },
    {
     "correct": 331,
     "wrong": 3,
     "not_answered": 38
    },
    {
     "correct": 332,
     "wrong": 4,
     "not_answered": 36
    },
    {
     "correct": 333,
     "wrong": 2,
     "not_answered": 37
    }
   ],
   "by_set": {
    "base": {
     "correct": 233,
     "wrong": 1,
     "not_answered": 14
    },
    "hard-1": {
     "correct": 98,
     "wrong": 2,
     "not_answered": 24
    }
   },
   "parse": {
    "correct": 325,
    "wrong_association": 42,
    "value_missing": 1,
    "formula_lost": 3,
    "reading_order": 0,
    "unscoreable": 1
   },
   "retrieval": {
    "correct": 320,
    "evidence_page_not_retrieved": 0,
    "wrong_association": 44,
    "value_missing": 5,
    "formula_lost": 3,
    "reading_order": 0,
    "unscoreable": 0
   },
   "families": {
    "lookup": {
     "correct": 53,
     "wrong": 0,
     "not_answered": 0
    },
    "columns": {
     "correct": 20,
     "wrong": 0,
     "not_answered": 0
    },
    "hierarchy": {
     "correct": 42,
     "wrong": 0,
     "not_answered": 3
    },
    "continuation": {
     "correct": 52,
     "wrong": 1,
     "not_answered": 10
    },
    "dense": {
     "correct": 49,
     "wrong": 0,
     "not_answered": 1
    },
    "footnote": {
     "correct": 28,
     "wrong": 1,
     "not_answered": 24
    },
    "equation": {
     "correct": 67,
     "wrong": 1,
     "not_answered": 0
    },
    "rotation": {
     "correct": 20,
     "wrong": 0,
     "not_answered": 0
    }
   }
  }
 ],
 "checks": [
  {
   "label": "Answer deleted",
   "meaning": "The value, formula symbol or step removed from the excerpts",
   "asked": 372,
   "credited": 0
  },
  {
   "label": "Part removed",
   "meaning": "The answer's note, formula term or step removed",
   "asked": 141,
   "credited": 0
  },
  {
   "label": "Values rotated",
   "meaning": "Each table row's values moved one column",
   "asked": 284,
   "credited": 8
  }
 ]
};
