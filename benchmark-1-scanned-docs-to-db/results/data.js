window.RESULTS = {
 "dataset": "business-documents-v1",
 "built": "2026-11-30",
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
    "flag_wrong_no_score": 4,
    "flag_right": 9
   },
   "automated_pct": 99.35435808294015,
   "review_rule": "Review any review-agent score of 4 or below",
   "review_source": "docs.extend.ai, Review Agent: \"Score <= 4: Consider reviewing if you are extremely sensitive to accuracy\"",
   "curve": [
    [
     0.0,
     0.0
    ],
    [
     0.0993,
     5.6338
    ],
    [
     0.596,
     23.9437
    ],
    [
     0.6456,
     23.9437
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
    "flag_wrong_no_score": 0,
    "flag_right": 13
   },
   "automated_pct": 99.67717904147008,
   "review_rule": "Review anything scored below 0.80",
   "review_source": "developers.llamaindex.ai, Extract extensions, confidence scores: worked example \"With a review threshold of 0.8\"; the docs leave the threshold to the application",
   "curve": [
    [
     0.0,
     0.0
    ],
    [
     0.4966,
     0.0
    ],
    [
     0.5215,
     1.3699
    ],
    [
     1.2665,
     1.3699
    ],
    [
     1.2913,
     2.7397
    ],
    [
     1.3658,
     2.7397
    ],
    [
     1.3906,
     4.1096
    ],
    [
     2.0611,
     4.1096
    ],
    [
     2.0859,
     5.4795
    ],
    [
     2.8309,
     5.4795
    ],
    [
     2.8557,
     6.8493
    ],
    [
     2.9551,
     6.8493
    ],
    [
     2.9799,
     8.2192
    ],
    [
     3.0792,
     8.2192
    ],
    [
     3.104,
     9.589
    ],
    [
     3.1289,
     9.589
    ],
    [
     3.1537,
     10.9589
    ],
    [
     4.445,
     10.9589
    ],
    [
     4.4698,
     12.3288
    ],
    [
     4.9416,
     12.3288
    ],
    [
     4.9665,
     13.6986
    ],
    [
     5.6866,
     13.6986
    ],
    [
     5.7114,
     15.0685
    ],
    [
     6.1336,
     15.0685
    ],
    [
     6.1584,
     16.4384
    ],
    [
     7.1269,
     16.4384
    ],
    [
     7.1517,
     17.8082
    ],
    [
     7.7725,
     17.8082
    ],
    [
     7.7974,
     19.1781
    ],
    [
     8.1699,
     19.1781
    ],
    [
     8.1947,
     20.5479
    ],
    [
     8.5175,
     20.5479
    ],
    [
     8.5423,
     21.9178
    ],
    [
     8.9645,
     21.9178
    ],
    [
     8.9893,
     23.2877
    ],
    [
     9.635,
     23.2877
    ],
    [
     9.6598,
     24.6575
    ],
    [
     10.0074,
     24.6575
    ],
    [
     10.0323,
     26.0274
    ],
    [
     12.3914,
     26.0274
    ],
    [
     12.4162,
     27.3973
    ],
    [
     14.3035,
     27.3973
    ],
    [
     14.3283,
     28.7671
    ],
    [
     15.0981,
     28.7671
    ],
    [
     15.1229,
     30.137
    ],
    [
     15.3712,
     30.137
    ],
    [
     15.3961,
     31.5068
    ],
    [
     16.2652,
     31.5068
    ],
    [
     16.29,
     32.8767
    ],
    [
     17.6807,
     32.8767
    ],
    [
     17.7055,
     34.2466
    ],
    [
     18.8974,
     34.2466
    ],
    [
     18.9223,
     35.6164
    ],
    [
     20.9585,
     35.6164
    ],
    [
     20.9834,
     36.9863
    ],
    [
     23.3176,
     36.9863
    ],
    [
     23.3424,
     38.3562
    ],
    [
     24.2364,
     38.3562
    ],
    [
     24.2612,
     39.726
    ],
    [
     28.9794,
     39.726
    ],
    [
     29.0042,
     41.0959
    ],
    [
     29.625,
     41.0959
    ],
    [
     29.6499,
     42.4658
    ],
    [
     31.3136,
     42.4658
    ],
    [
     31.3385,
     43.8356
    ],
    [
     32.0089,
     43.8356
    ],
    [
     32.0338,
     45.2055
    ],
    [
     33.9707,
     45.2055
    ],
    [
     33.9955,
     46.5753
    ],
    [
     34.0949,
     46.5753
    ],
    [
     34.1197,
     47.9452
    ],
    [
     34.4425,
     47.9452
    ],
    [
     34.4673,
     49.3151
    ],
    [
     34.8398,
     49.3151
    ],
    [
     34.8647,
     50.6849
    ],
    [
     36.5781,
     50.6849
    ],
    [
     36.6029,
     52.0548
    ],
    [
     37.0499,
     52.0548
    ],
    [
     37.0747,
     53.4247
    ],
    [
     37.8197,
     53.4247
    ],
    [
     37.8445,
     54.7945
    ],
    [
     41.0231,
     54.7945
    ],
    [
     41.0479,
     56.1644
    ],
    [
     42.0164,
     56.1644
    ],
    [
     42.0412,
     57.5342
    ],
    [
     44.4996,
     57.5342
    ],
    [
     44.5245,
     58.9041
    ],
    [
     47.6285,
     58.9041
    ],
    [
     47.6533,
     60.274
    ],
    [
     48.001,
     60.274
    ],
    [
     48.0258,
     61.6438
    ],
    [
     50.7326,
     61.6438
    ],
    [
     50.7574,
     63.0137
    ],
    [
     52.6943,
     63.0137
    ],
    [
     52.7191,
     64.3836
    ],
    [
     53.2655,
     64.3836
    ],
    [
     53.2903,
     65.7534
    ],
    [
     53.9111,
     65.7534
    ],
    [
     53.9359,
     67.1233
    ],
    [
     54.8299,
     67.1233
    ],
    [
     54.8547,
     68.4932
    ],
    [
     55.997,
     68.4932
    ],
    [
     56.0219,
     69.863
    ],
    [
     58.4306,
     69.863
    ],
    [
     58.4554,
     71.2329
    ],
    [
     58.7037,
     71.2329
    ],
    [
     58.7286,
     72.6027
    ],
    [
     59.8709,
     72.6027
    ],
    [
     59.8957,
     73.9726
    ],
    [
     59.9454,
     73.9726
    ],
    [
     59.9702,
     75.3425
    ],
    [
     61.6588,
     75.3425
    ],
    [
     61.6836,
     76.7123
    ],
    [
     62.2299,
     76.7123
    ],
    [
     62.2548,
     78.0822
    ],
    [
     63.1736,
     78.0822
    ],
    [
     63.1984,
     79.4521
    ],
    [
     64.1917,
     79.4521
    ],
    [
     64.2165,
     80.8219
    ],
    [
     64.9367,
     80.8219
    ],
    [
     64.9615,
     82.1918
    ],
    [
     70.524,
     82.1918
    ],
    [
     70.5488,
     83.5616
    ],
    [
     74.522,
     83.5616
    ],
    [
     74.5468,
     84.9315
    ],
    [
     75.3414,
     84.9315
    ],
    [
     75.3663,
     86.3014
    ],
    [
     75.5649,
     86.3014
    ],
    [
     75.5898,
     87.6712
    ],
    [
     76.5334,
     87.6712
    ],
    [
     76.5582,
     89.0411
    ],
    [
     76.5831,
     90.411
    ],
    [
     78.1227,
     90.411
    ],
    [
     78.1475,
     91.7808
    ],
    [
     84.3308,
     91.7808
    ],
    [
     84.3556,
     93.1507
    ],
    [
     84.8771,
     93.1507
    ],
    [
     84.9019,
     94.5205
    ],
    [
     86.5905,
     94.5205
    ],
    [
     86.6153,
     95.8904
    ],
    [
     89.7442,
     95.8904
    ],
    [
     89.7691,
     97.2603
    ],
    [
     94.363,
     97.2603
    ],
    [
     94.3879,
     98.6301
    ],
    [
     97.7403,
     98.6301
    ],
    [
     97.7651,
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
    "flag_wrong_no_score": 1,
    "flag_right": 64
   },
   "automated_pct": 98.38589520735039,
   "review_rule": "Review anything Reducto labels \"low\" confidence",
   "review_source": "docs.reducto.ai, citations: confidence \"high\" or \"low\"; no extraction threshold documented",
   "curve": [
    [
     0.0,
     0.0
    ],
    [
     1.2416,
     0.8403
    ],
    [
     2.4832,
     0.8403
    ],
    [
     2.5081,
     1.6807
    ],
    [
     3.9732,
     1.6807
    ],
    [
     3.998,
     2.521
    ],
    [
     4.2463,
     2.521
    ],
    [
     4.3705,
     3.3613
    ],
    [
     5.5376,
     3.3613
    ],
    [
     5.5873,
     4.2017
    ],
    [
     5.6866,
     4.2017
    ],
    [
     5.8108,
     5.042
    ],
    [
     6.0343,
     5.042
    ],
    [
     6.0839,
     5.8824
    ],
    [
     6.3819,
     5.8824
    ],
    [
     6.6799,
     6.7227
    ],
    [
     6.9034,
     7.563
    ],
    [
     7.2511,
     7.563
    ],
    [
     7.4745,
     8.4034
    ],
    [
     7.996,
     8.4034
    ],
    [
     8.294,
     9.2437
    ],
    [
     8.5672,
     10.084
    ],
    [
     8.7162,
     10.9244
    ],
    [
     9.486,
     10.9244
    ],
    [
     9.9826,
     11.7647
    ],
    [
     10.2806,
     11.7647
    ],
    [
     10.8766,
     12.605
    ],
    [
     12.0189,
     12.605
    ],
    [
     12.6893,
     13.4454
    ],
    [
     13.2108,
     14.2857
    ],
    [
     14.1793,
     15.9664
    ],
    [
     15.3216,
     15.9664
    ],
    [
     16.1907,
     16.8067
    ],
    [
     17.3082,
     17.6471
    ],
    [
     18.3511,
     17.6471
    ],
    [
     19.7417,
     18.4874
    ],
    [
     21.7283,
     18.4874
    ],
    [
     24.2364,
     21.8487
    ],
    [
     27.9116,
     25.2101
    ],
    [
     33.3002,
     40.3361
    ],
    [
     42.1902,
     50.4202
    ],
    [
     58.5051,
     62.1849
    ],
    [
     88.1053,
     86.5546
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
    "flag_wrong_no_score": 2,
    "flag_right": 446
   },
   "automated_pct": 88.08045691581823,
   "review_rule": "Review anything scored below 0.90",
   "review_source": "unsiloed.ai/docs/api-reference/jobs/results, confidence scores: only 0.9-1.0 is \"very likely correct\"",
   "curve": [
    [
     0.0,
     0.0
    ],
    [
     0.0497,
     4.1667
    ],
    [
     0.6705,
     4.1667
    ],
    [
     0.8691,
     6.25
    ],
    [
     1.0181,
     6.25
    ],
    [
     1.5396,
     8.3333
    ],
    [
     1.8376,
     8.3333
    ],
    [
     2.1108,
     10.4167
    ],
    [
     2.2846,
     10.4167
    ],
    [
     2.3342,
     12.5
    ],
    [
     2.4832,
     12.5
    ],
    [
     2.6322,
     14.5833
    ],
    [
     2.8061,
     18.75
    ],
    [
     2.9799,
     20.8333
    ],
    [
     3.2034,
     20.8333
    ],
    [
     3.2282,
     22.9167
    ],
    [
     3.3772,
     22.9167
    ],
    [
     3.4765,
     25.0
    ],
    [
     3.849,
     25.0
    ],
    [
     4.0725,
     27.0833
    ],
    [
     4.0973,
     29.1667
    ],
    [
     4.445,
     35.4167
    ],
    [
     5.2148,
     43.75
    ],
    [
     5.2396,
     43.75
    ],
    [
     5.4631,
     45.8333
    ],
    [
     5.637,
     45.8333
    ],
    [
     6.0094,
     47.9167
    ],
    [
     6.0343,
     47.9167
    ],
    [
     6.6054,
     52.0833
    ],
    [
     6.7296,
     52.0833
    ],
    [
     7.1021,
     54.1667
    ],
    [
     7.1766,
     56.25
    ],
    [
     7.9215,
     58.3333
    ],
    [
     8.2195,
     62.5
    ],
    [
     8.8155,
     64.5833
    ],
    [
     9.188,
     66.6667
    ],
    [
     10.1068,
     68.75
    ],
    [
     11.4974,
     68.75
    ],
    [
     11.9195,
     70.8333
    ],
    [
     14.3035,
     72.9167
    ],
    [
     14.8001,
     77.0833
    ],
    [
     21.1075,
     77.0833
    ],
    [
     29.0539,
     85.4167
    ],
    [
     36.3298,
     87.5
    ],
    [
     62.2548,
     97.9167
    ],
    [
     91.2342,
     97.9167
    ],
    [
     97.4919,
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
