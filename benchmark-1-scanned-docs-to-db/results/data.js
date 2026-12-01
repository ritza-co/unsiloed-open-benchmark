window.RESULTS = {
 "dataset": "business-documents-v1",
 "built": "2026-12-01",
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
   "truth": "",
   "value": "--"
  },
  "blank": {
   "truth": "4.0",
   "value": "(blank)"
  },
  "wrong_number": {
   "truth": "1.0",
   "value": "4"
  },
  "confusable_id": {
   "truth": "BDU",
   "value": "BOU"
  },
  "wrong_id": {
   "truth": "MYY",
   "value": "HMY"
  },
  "formatting": {
   "truth": "68340-03",
   "value": "68340.03"
  },
  "wrong_text": {
   "truth": "GS 2S22181",
   "value": "GS 2522181"
  },
  "extra_text": {
   "truth": "665882346704",
   "value": "6658823467041G6"
  },
  "same_glyph": {
   "truth": "Adeyemi Mid Cap Value Fd I",
   "value": "ADEYEMI MID CAP VALUE FD 1"
  }
 },
 "providers": [
  {
   "id": "extend",
   "name": "Extend",
   "signal": "`reviewAgentScore` (1\u20135, divided by 5)",
   "values": 4026,
   "docs": 90,
   "accuracy": {
    "wrong": 64,
    "pct": 98.41033283656235
   },
   "docs_correct": 59,
   "extra_rows": 10,
   "types": {
    "formatting": 1,
    "extra_text": 2,
    "same_glyph": 0,
    "blank": 4,
    "confusable_id": 26,
    "wrong_id": 11,
    "wrong_value": 2,
    "wrong_text": 3,
    "wrong_number": 15
   },
   "through": {
    "formatting": 1,
    "extra_text": 2,
    "same_glyph": 0,
    "blank": 0,
    "confusable_id": 25,
    "wrong_id": 8,
    "wrong_value": 1,
    "wrong_text": 2,
    "wrong_number": 10
   },
   "through_total": 49,
   "outcomes": {
    "auto_right": 3951,
    "auto_wrong": 49,
    "flag_wrong": 15,
    "flag_wrong_no_score": 4,
    "flag_right": 11
   },
   "automated_pct": 99.35419771485346,
   "review_rule": "Review any review-agent score of 4 or below",
   "review_source": "docs.extend.ai, Review Agent: \"Score <= 4: Consider reviewing if you are extremely sensitive to accuracy\"",
   "curve": [
    [
     0.0,
     0.0
    ],
    [
     0.0994,
     6.25
    ],
    [
     0.5961,
     23.4375
    ],
    [
     0.6458,
     23.4375
    ],
    [
     100.0,
     100.0
    ]
   ]
  },
  {
   "id": "landing",
   "name": "LandingAI",
   "signal": "none: Extract returns no confidence, and DPT-3 Pro returns none on parsing",
   "values": 4026,
   "docs": 90,
   "accuracy": {
    "wrong": 158,
    "pct": 96.07550919026329
   },
   "docs_correct": 52,
   "extra_rows": 8,
   "types": {
    "formatting": 8,
    "extra_text": 7,
    "same_glyph": 1,
    "blank": 18,
    "confusable_id": 12,
    "wrong_id": 15,
    "wrong_value": 23,
    "wrong_text": 12,
    "wrong_number": 62
   },
   "through": {
    "formatting": 8,
    "extra_text": 7,
    "same_glyph": 1,
    "blank": 18,
    "confusable_id": 12,
    "wrong_id": 15,
    "wrong_value": 23,
    "wrong_text": 12,
    "wrong_number": 62
   },
   "through_total": 158,
   "outcomes": {
    "auto_right": 3868,
    "auto_wrong": 158,
    "flag_wrong": 0,
    "flag_wrong_no_score": 0,
    "flag_right": 0
   },
   "automated_pct": 100.0,
   "review_rule": "No review step: no confidence score is returned, so every value is written straight in",
   "review_source": "docs.landing.ai/dpt3/extract-response (leaves are {value, ranges}); docs.landing.ai/dpt3/parse-response: \"DPT-3 Pro does not include confidence scores\"",
   "curve": [
    [
     0.0,
     0.0
    ],
    [
     100.0,
     100.0
    ]
   ]
  },
  {
   "id": "llama",
   "name": "LlamaExtract",
   "signal": "`field_metadata` `confidence`",
   "values": 4026,
   "docs": 90,
   "accuracy": {
    "wrong": 65,
    "pct": 98.38549428713364
   },
   "docs_correct": 67,
   "extra_rows": 0,
   "types": {
    "formatting": 2,
    "extra_text": 1,
    "same_glyph": 0,
    "blank": 0,
    "confusable_id": 20,
    "wrong_id": 20,
    "wrong_value": 4,
    "wrong_text": 3,
    "wrong_number": 15
   },
   "through": {
    "formatting": 2,
    "extra_text": 1,
    "same_glyph": 0,
    "blank": 0,
    "confusable_id": 20,
    "wrong_id": 20,
    "wrong_value": 4,
    "wrong_text": 3,
    "wrong_number": 15
   },
   "through_total": 65,
   "outcomes": {
    "auto_right": 3948,
    "auto_wrong": 65,
    "flag_wrong": 0,
    "flag_wrong_no_score": 0,
    "flag_right": 13
   },
   "automated_pct": 99.67709885742673,
   "review_rule": "Review anything scored below 0.80",
   "review_source": "developers.llamaindex.ai, Extract extensions, confidence scores: worked example \"With a review threshold of 0.8\"; the docs leave the threshold to the application",
   "curve": [
    [
     0.0,
     0.0
    ],
    [
     0.4968,
     0.0
    ],
    [
     0.5216,
     1.5385
    ],
    [
     1.2668,
     1.5385
    ],
    [
     1.2916,
     3.0769
    ],
    [
     1.3661,
     3.0769
    ],
    [
     1.391,
     4.6154
    ],
    [
     2.8068,
     4.6154
    ],
    [
     2.8316,
     6.1538
    ],
    [
     2.9309,
     6.1538
    ],
    [
     2.9558,
     7.6923
    ],
    [
     3.0551,
     7.6923
    ],
    [
     3.08,
     9.2308
    ],
    [
     3.1048,
     9.2308
    ],
    [
     3.1297,
     10.7692
    ],
    [
     4.918,
     10.7692
    ],
    [
     4.9429,
     12.3077
    ],
    [
     5.6632,
     12.3077
    ],
    [
     5.688,
     13.8462
    ],
    [
     7.1038,
     13.8462
    ],
    [
     7.1287,
     15.3846
    ],
    [
     7.7496,
     15.3846
    ],
    [
     7.7745,
     16.9231
    ],
    [
     8.147,
     16.9231
    ],
    [
     8.1719,
     18.4615
    ],
    [
     8.4948,
     18.4615
    ],
    [
     8.5196,
     20.0
    ],
    [
     8.9419,
     20.0
    ],
    [
     8.9667,
     21.5385
    ],
    [
     9.6125,
     21.5385
    ],
    [
     9.6374,
     23.0769
    ],
    [
     9.9851,
     23.0769
    ],
    [
     10.0099,
     24.6154
    ],
    [
     12.3696,
     24.6154
    ],
    [
     12.3944,
     26.1538
    ],
    [
     14.2822,
     26.1538
    ],
    [
     14.307,
     27.6923
    ],
    [
     15.077,
     27.6923
    ],
    [
     15.1018,
     29.2308
    ],
    [
     15.3502,
     29.2308
    ],
    [
     15.3751,
     30.7692
    ],
    [
     16.2444,
     30.7692
    ],
    [
     16.2692,
     32.3077
    ],
    [
     17.6602,
     32.3077
    ],
    [
     17.685,
     33.8462
    ],
    [
     18.8773,
     33.8462
    ],
    [
     18.9021,
     35.3846
    ],
    [
     20.9389,
     35.3846
    ],
    [
     20.9637,
     36.9231
    ],
    [
     23.2986,
     36.9231
    ],
    [
     23.3234,
     38.4615
    ],
    [
     24.2176,
     38.4615
    ],
    [
     24.2424,
     40.0
    ],
    [
     28.9617,
     40.0
    ],
    [
     28.9866,
     41.5385
    ],
    [
     29.6076,
     41.5385
    ],
    [
     29.6324,
     43.0769
    ],
    [
     31.2966,
     43.0769
    ],
    [
     31.3214,
     44.6154
    ],
    [
     31.9921,
     44.6154
    ],
    [
     32.0169,
     46.1538
    ],
    [
     33.9543,
     46.1538
    ],
    [
     33.9791,
     47.6923
    ],
    [
     34.0785,
     47.6923
    ],
    [
     34.1033,
     49.2308
    ],
    [
     34.4262,
     49.2308
    ],
    [
     34.4511,
     50.7692
    ],
    [
     36.5623,
     50.7692
    ],
    [
     36.5872,
     52.3077
    ],
    [
     37.0343,
     52.3077
    ],
    [
     37.0591,
     53.8462
    ],
    [
     37.8043,
     53.8462
    ],
    [
     37.8291,
     55.3846
    ],
    [
     41.0084,
     55.3846
    ],
    [
     41.0333,
     56.9231
    ],
    [
     42.002,
     56.9231
    ],
    [
     42.0268,
     58.4615
    ],
    [
     44.4858,
     58.4615
    ],
    [
     44.5107,
     60.0
    ],
    [
     47.6155,
     60.0
    ],
    [
     47.6403,
     61.5385
    ],
    [
     47.9881,
     61.5385
    ],
    [
     48.0129,
     63.0769
    ],
    [
     50.7203,
     63.0769
    ],
    [
     50.7452,
     64.6154
    ],
    [
     52.6826,
     64.6154
    ],
    [
     52.7074,
     66.1538
    ],
    [
     53.8997,
     66.1538
    ],
    [
     53.9245,
     67.6923
    ],
    [
     54.8187,
     67.6923
    ],
    [
     54.8435,
     69.2308
    ],
    [
     55.9861,
     69.2308
    ],
    [
     56.0109,
     70.7692
    ],
    [
     58.4203,
     70.7692
    ],
    [
     58.4451,
     72.3077
    ],
    [
     58.6935,
     72.3077
    ],
    [
     58.7183,
     73.8462
    ],
    [
     59.8609,
     73.8462
    ],
    [
     59.8857,
     75.3846
    ],
    [
     59.9354,
     75.3846
    ],
    [
     59.9603,
     76.9231
    ],
    [
     61.6493,
     76.9231
    ],
    [
     61.6741,
     78.4615
    ],
    [
     62.2206,
     78.4615
    ],
    [
     62.2454,
     80.0
    ],
    [
     64.1828,
     80.0
    ],
    [
     64.2077,
     81.5385
    ],
    [
     64.928,
     81.5385
    ],
    [
     64.9528,
     83.0769
    ],
    [
     70.5166,
     83.0769
    ],
    [
     70.5415,
     84.6154
    ],
    [
     74.5156,
     84.6154
    ],
    [
     74.5405,
     86.1538
    ],
    [
     75.3353,
     86.1538
    ],
    [
     75.3602,
     87.6923
    ],
    [
     75.5589,
     87.6923
    ],
    [
     75.5837,
     89.2308
    ],
    [
     76.5276,
     89.2308
    ],
    [
     76.5524,
     90.7692
    ],
    [
     78.1172,
     90.7692
    ],
    [
     78.1421,
     92.3077
    ],
    [
     84.3269,
     92.3077
    ],
    [
     84.3517,
     93.8462
    ],
    [
     86.5872,
     93.8462
    ],
    [
     86.612,
     95.3846
    ],
    [
     89.7417,
     95.3846
    ],
    [
     89.7665,
     96.9231
    ],
    [
     94.3616,
     96.9231
    ],
    [
     94.3865,
     98.4615
    ],
    [
     97.7397,
     98.4615
    ],
    [
     97.7645,
     100.0
    ],
    [
     100.0,
     100.0
    ]
   ]
  },
  {
   "id": "reducto",
   "name": "Reducto",
   "signal": "citation `confidence` label (\"high\" or \"low\")",
   "values": 4026,
   "docs": 90,
   "accuracy": {
    "wrong": 113,
    "pct": 97.1932439145554
   },
   "docs_correct": 57,
   "extra_rows": 8,
   "types": {
    "formatting": 0,
    "extra_text": 8,
    "same_glyph": 1,
    "blank": 1,
    "confusable_id": 20,
    "wrong_id": 26,
    "wrong_value": 5,
    "wrong_text": 9,
    "wrong_number": 43
   },
   "through": {
    "formatting": 0,
    "extra_text": 8,
    "same_glyph": 1,
    "blank": 0,
    "confusable_id": 20,
    "wrong_id": 26,
    "wrong_value": 5,
    "wrong_text": 9,
    "wrong_number": 43
   },
   "through_total": 112,
   "outcomes": {
    "auto_right": 3849,
    "auto_wrong": 112,
    "flag_wrong": 1,
    "flag_wrong_no_score": 1,
    "flag_right": 64
   },
   "automated_pct": 98.38549428713362,
   "review_rule": "Review anything Reducto labels \"low\" confidence",
   "review_source": "docs.reducto.ai, citations: confidence \"high\" or \"low\"; no extraction threshold documented",
   "curve": [
    [
     0.0,
     0.0
    ],
    [
     1.2419,
     0.885
    ],
    [
     3.9742,
     0.885
    ],
    [
     3.999,
     1.7699
    ],
    [
     4.2474,
     1.7699
    ],
    [
     4.3716,
     2.6549
    ],
    [
     5.539,
     2.6549
    ],
    [
     5.5887,
     3.5398
    ],
    [
     6.0109,
     3.5398
    ],
    [
     6.0606,
     4.4248
    ],
    [
     6.3587,
     4.4248
    ],
    [
     6.6567,
     5.3097
    ],
    [
     6.8803,
     6.1947
    ],
    [
     7.228,
     6.1947
    ],
    [
     7.4516,
     7.0796
    ],
    [
     7.9732,
     7.0796
    ],
    [
     8.2712,
     7.9646
    ],
    [
     8.5445,
     8.8496
    ],
    [
     8.6935,
     9.7345
    ],
    [
     9.4635,
     9.7345
    ],
    [
     9.9603,
     10.6195
    ],
    [
     10.2583,
     10.6195
    ],
    [
     10.8544,
     11.5044
    ],
    [
     11.997,
     11.5044
    ],
    [
     12.6677,
     12.3894
    ],
    [
     13.1893,
     13.2743
    ],
    [
     14.158,
     15.0442
    ],
    [
     15.3005,
     15.0442
    ],
    [
     16.1699,
     15.9292
    ],
    [
     17.2876,
     16.8142
    ],
    [
     18.3308,
     16.8142
    ],
    [
     19.7218,
     17.6991
    ],
    [
     21.7089,
     17.6991
    ],
    [
     24.2176,
     21.2389
    ],
    [
     27.8937,
     24.7788
    ],
    [
     33.2837,
     39.823
    ],
    [
     42.1759,
     49.5575
    ],
    [
     58.4948,
     61.0619
    ],
    [
     88.1023,
     85.8407
    ],
    [
     100.0,
     100.0
    ]
   ]
  },
  {
   "id": "unsiloed",
   "name": "Unsiloed",
   "signal": "`score.extraction_score`",
   "values": 4026,
   "docs": 90,
   "accuracy": {
    "wrong": 42,
    "pct": 98.95678092399403
   },
   "docs_correct": 70,
   "extra_rows": 0,
   "types": {
    "formatting": 0,
    "extra_text": 2,
    "same_glyph": 0,
    "blank": 2,
    "confusable_id": 18,
    "wrong_id": 11,
    "wrong_value": 0,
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
    "wrong_value": 0,
    "wrong_text": 0,
    "wrong_number": 4
   },
   "through_total": 13,
   "outcomes": {
    "auto_right": 3533,
    "auto_wrong": 13,
    "flag_wrong": 29,
    "flag_wrong_no_score": 2,
    "flag_right": 451
   },
   "automated_pct": 88.07749627421758,
   "review_rule": "Review anything scored below 0.90",
   "review_source": "unsiloed.ai/docs/api-reference/jobs/results, confidence scores: only 0.9-1.0 is \"very likely correct\"",
   "curve": [
    [
     0.0,
     0.0
    ],
    [
     0.0497,
     4.7619
    ],
    [
     0.6706,
     4.7619
    ],
    [
     0.8693,
     7.1429
    ],
    [
     1.8381,
     7.1429
    ],
    [
     2.1113,
     9.5238
    ],
    [
     2.2851,
     9.5238
    ],
    [
     2.3348,
     11.9048
    ],
    [
     2.4839,
     11.9048
    ],
    [
     2.6329,
     14.2857
    ],
    [
     2.8068,
     19.0476
    ],
    [
     3.2042,
     19.0476
    ],
    [
     3.229,
     21.4286
    ],
    [
     3.378,
     21.4286
    ],
    [
     3.4774,
     23.8095
    ],
    [
     3.85,
     23.8095
    ],
    [
     4.0735,
     26.1905
    ],
    [
     4.0984,
     28.5714
    ],
    [
     4.4461,
     35.7143
    ],
    [
     5.2161,
     42.8571
    ],
    [
     5.2409,
     42.8571
    ],
    [
     5.4645,
     45.2381
    ],
    [
     5.6384,
     45.2381
    ],
    [
     6.0109,
     47.619
    ],
    [
     6.0358,
     47.619
    ],
    [
     6.6071,
     50.0
    ],
    [
     6.7312,
     50.0
    ],
    [
     7.1038,
     52.381
    ],
    [
     7.1783,
     54.7619
    ],
    [
     7.9235,
     57.1429
    ],
    [
     8.2216,
     59.5238
    ],
    [
     8.8177,
     61.9048
    ],
    [
     9.1903,
     64.2857
    ],
    [
     10.1093,
     66.6667
    ],
    [
     11.5002,
     66.6667
    ],
    [
     11.9225,
     69.0476
    ],
    [
     14.2822,
     69.0476
    ],
    [
     14.7789,
     73.8095
    ],
    [
     21.0879,
     73.8095
    ],
    [
     29.0363,
     83.3333
    ],
    [
     36.314,
     85.7143
    ],
    [
     62.2454,
     97.619
    ],
    [
     91.232,
     97.619
    ],
    [
     97.4913,
     100.0
    ],
    [
     100.0,
     100.0
    ]
   ]
  }
 ]
};
