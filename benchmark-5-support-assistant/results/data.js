window.RESULTS = {
 "built": "2026-11-30",
 "docs": 25,
 "pages": 85,
 "questions": 248,
 "model": "Claude Haiku 5.5",
 "top_k": 10,
 "families": [
  {
   "key": "lookup",
   "label": "Lookup",
   "keep": "A value in an ordinary ruled table",
   "count": 40,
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
   "count": 30,
   "example": "In the MP 43-7C hardware: bolts, nuts and torque practices table of hex nut dimensions, what washer face is listed for AN17?",
   "answer": "0.780 in."
  },
  {
   "key": "dense",
   "label": "Dense",
   "keep": "A value in a small-print table of near-identical numbers",
   "count": 25,
   "example": "In the copper wire tables table of Wire table, annealed copper, English units, what ohms per 1,000 ft, 50 °C is listed for gage 7?",
   "answer": "0.53721 ohms"
  },
  {
   "key": "footnote",
   "label": "Footnote",
   "keep": "A marked cell whose note gives the value that applies",
   "count": 30,
   "example": "In the MP 43-7C hardware: bolts, nuts and torque practices table of safety wire diameter by fastener size, what is the spring tension for 1/4 if the fastener is in an engine compartment?",
   "answer": "0.037 in."
  },
  {
   "key": "equation",
   "label": "Equation",
   "keep": "The numerator, denominator or subtracted term of a displayed formula",
   "count": 38,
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
    "correct": 248,
    "wrong": 0,
    "not_answered": 0
   },
   "parse": {
    "correct": 248,
    "wrong_association": 0,
    "value_missing": 0,
    "formula_lost": 0,
    "reading_order": 0,
    "unscoreable": 0
   },
   "retrieval": {
    "correct": 248,
    "evidence_page_not_retrieved": 0,
    "wrong_association": 0,
    "value_missing": 0,
    "formula_lost": 0,
    "reading_order": 0,
    "unscoreable": 0
   },
   "families": {
    "lookup": {
     "correct": 40,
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
     "correct": 30,
     "wrong": 0,
     "not_answered": 0
    },
    "dense": {
     "correct": 25,
     "wrong": 0,
     "not_answered": 0
    },
    "footnote": {
     "correct": 30,
     "wrong": 0,
     "not_answered": 0
    },
    "equation": {
     "correct": 38,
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
   "id": "unsiloed",
   "name": "Unsiloed",
   "reference": false,
   "settings": "https://www.unsiloed.ai/docs/api-reference/parser/parse-document",
   "config": [
    {
     "name": "mode",
     "value": "agentic",
     "note": "The agentic parsing mode, for the highest accuracy"
    },
    {
     "name": "merge_tables",
     "value": "false",
     "note": "The default. The docs' high-accuracy example sets it to true, but the API ignores it: nothing is merged either way"
    },
    {
     "name": "enhance_reading_order",
     "value": "true",
     "note": "Re-orders text on multi-column pages, as the docs recommend for multi-column layouts"
    },
    {
     "name": "validate_segments",
     "value": "[\"Table\", \"Formula\"]",
     "note": "A second pass checks the segments labelled as tables and formulas. The docs' example adds Picture, which drops footnote marks and grouped table headings on these documents"
    },
    {
     "name": "segment_analysis",
     "value": "{\"Table\": {\"html\": \"VLM\", \"markdown\": \"VLM\"}}",
     "note": "Tables are transcribed by the vision-language model, as HTML and Markdown"
    }
   ],
   "answers": {
    "correct": 233,
    "wrong": 1,
    "not_answered": 14
   },
   "parse": {
    "correct": 231,
    "wrong_association": 16,
    "value_missing": 0,
    "formula_lost": 1,
    "reading_order": 0,
    "unscoreable": 0
   },
   "retrieval": {
    "correct": 226,
    "evidence_page_not_retrieved": 0,
    "wrong_association": 16,
    "value_missing": 4,
    "formula_lost": 2,
    "reading_order": 0,
    "unscoreable": 0
   },
   "families": {
    "lookup": {
     "correct": 40,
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
     "correct": 27,
     "wrong": 0,
     "not_answered": 3
    },
    "dense": {
     "correct": 24,
     "wrong": 0,
     "not_answered": 1
    },
    "footnote": {
     "correct": 23,
     "wrong": 0,
     "not_answered": 7
    },
    "equation": {
     "correct": 37,
     "wrong": 1,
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
     "value": "parse_performance",
     "note": "The performance engine, Extend's more accurate parse engine"
    },
    {
     "name": "target",
     "value": "markdown",
     "note": "Returns Markdown"
    },
    {
     "name": "chunkingStrategy.type",
     "value": "page",
     "note": "One chunk per page"
    },
    {
     "name": "engineVersion",
     "value": "2.5.0",
     "note": "Pinned to the newest version, which the API's 'latest' didn't yet point to"
    },
    {
     "name": "blockOptions.formulas.enabled",
     "value": "true",
     "note": "Returns formulas as formula blocks"
    },
    {
     "name": "blockOptions.tables.targetFormat",
     "value": "html",
     "note": "Returns tables as HTML"
    },
    {
     "name": "blockOptions.tables.agentic.enabled",
     "value": "true",
     "note": "An extra agentic pass over tables"
    },
    {
     "name": "blockOptions.tables.tableHeaderContinuationEnabled",
     "value": "true",
     "note": "Repeats a table's headings on each page it spans, as the best-practices page recommends for multi-page tables"
    },
    {
     "name": "blockOptions.text.agentic.enabled",
     "value": "true",
     "note": "An extra agentic pass over text"
    }
   ],
   "answers": {
    "correct": 231,
    "wrong": 0,
    "not_answered": 17
   },
   "parse": {
    "correct": 231,
    "wrong_association": 17,
    "value_missing": 0,
    "formula_lost": 0,
    "reading_order": 0,
    "unscoreable": 0
   },
   "retrieval": {
    "correct": 223,
    "evidence_page_not_retrieved": 2,
    "wrong_association": 21,
    "value_missing": 2,
    "formula_lost": 0,
    "reading_order": 0,
    "unscoreable": 0
   },
   "families": {
    "lookup": {
     "correct": 40,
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
     "correct": 21,
     "wrong": 0,
     "not_answered": 9
    },
    "dense": {
     "correct": 25,
     "wrong": 0,
     "not_answered": 0
    },
    "footnote": {
     "correct": 24,
     "wrong": 0,
     "not_answered": 6
    },
    "equation": {
     "correct": 36,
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
   "id": "llama",
   "name": "LlamaParse",
   "reference": false,
   "settings": "https://developers.llamaindex.ai/llamaparse/parse/guides/tiers/",
   "config": [
    {
     "name": "tier",
     "value": "agentic_plus",
     "note": "The highest-accuracy tier, recommended for dense reports, equations and multi-column layouts"
    },
    {
     "name": "version",
     "value": "latest",
     "note": "The newest parser version"
    }
   ],
   "answers": {
    "correct": 238,
    "wrong": 5,
    "not_answered": 5
   },
   "parse": {
    "correct": 237,
    "wrong_association": 8,
    "value_missing": 1,
    "formula_lost": 2,
    "reading_order": 0,
    "unscoreable": 0
   },
   "retrieval": {
    "correct": 236,
    "evidence_page_not_retrieved": 0,
    "wrong_association": 7,
    "value_missing": 3,
    "formula_lost": 2,
    "reading_order": 0,
    "unscoreable": 0
   },
   "families": {
    "lookup": {
     "correct": 40,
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
     "correct": 28,
     "wrong": 0,
     "not_answered": 2
    },
    "dense": {
     "correct": 25,
     "wrong": 0,
     "not_answered": 0
    },
    "footnote": {
     "correct": 24,
     "wrong": 3,
     "not_answered": 3
    },
    "equation": {
     "correct": 36,
     "wrong": 2,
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
     "value": "r-1",
     "note": "The r-1 model. The docs say its output is accurate by default and recommend against LLM enrichment, so none is sent"
    },
    {
     "name": "retrieval.chunking.chunk_mode",
     "value": "page",
     "note": "One chunk per page"
    }
   ],
   "answers": {
    "correct": 235,
    "wrong": 7,
    "not_answered": 6
   },
   "parse": {
    "correct": 236,
    "wrong_association": 10,
    "value_missing": 2,
    "formula_lost": 0,
    "reading_order": 0,
    "unscoreable": 0
   },
   "retrieval": {
    "correct": 227,
    "evidence_page_not_retrieved": 0,
    "wrong_association": 15,
    "value_missing": 6,
    "formula_lost": 0,
    "reading_order": 0,
    "unscoreable": 0
   },
   "families": {
    "lookup": {
     "correct": 38,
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
     "correct": 29,
     "wrong": 1,
     "not_answered": 0
    },
    "dense": {
     "correct": 23,
     "wrong": 0,
     "not_answered": 2
    },
    "footnote": {
     "correct": 24,
     "wrong": 5,
     "not_answered": 1
    },
    "equation": {
     "correct": 36,
     "wrong": 0,
     "not_answered": 2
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
   "asked": 248,
   "credited": 0
  },
  {
   "label": "Part removed",
   "meaning": "The answer's note, formula term or step removed",
   "asked": 88,
   "credited": 0
  },
  {
   "label": "Values rotated",
   "meaning": "Each table row's values moved one column",
   "asked": 190,
   "credited": 8
  }
 ]
};
