window.RESULTS = {
 "built": "2026-12-01",
 "mockup": false,
 "docs": 90,
 "outcomes": [
  {
   "key": "usable",
   "label": "Usable",
   "group": "usable",
   "meaning": "The highlight covers the value and shows at most 10 other words.",
   "example": "examples/usable.png"
  },
  {
   "key": "next_row",
   "label": "Next row",
   "group": "misleading",
   "meaning": "The highlight is on the same field in the row above or below.",
   "example": "examples/next_row.png"
  },
  {
   "key": "same_line_other_column",
   "label": "Same line, other column",
   "group": "misleading",
   "meaning": "The highlight is on other text along the value's line.",
   "example": "examples/same_line_other_column.png"
  },
  {
   "key": "other_copy",
   "label": "Other copy",
   "group": "misleading",
   "meaning": "The highlight is on the same text printed for another field or row.",
   "example": "examples/other_copy.png"
  },
  {
   "key": "elsewhere_on_page",
   "label": "Elsewhere on page",
   "group": "slow",
   "meaning": "The highlight is somewhere else on the value's page.",
   "example": "examples/elsewhere_on_page.png"
  },
  {
   "key": "another_page",
   "label": "Another page",
   "group": "slow",
   "meaning": "Every highlight is on a different page.",
   "example": null
  },
  {
   "key": "no_box",
   "label": "No box",
   "group": "slow",
   "meaning": "The value came back with no highlight.",
   "example": null
  },
  {
   "key": "loose",
   "label": "Loose",
   "group": "slow",
   "meaning": "The highlight covers the value but takes in more than 10 other words.",
   "example": "examples/loose.png"
  },
  {
   "key": "not_returned",
   "label": "Not returned",
   "group": "slow",
   "meaning": "No value came back, so there is nothing to highlight.",
   "example": null
  }
 ],
 "providers": [
  {
   "id": "extend",
   "name": "Extend",
   "boxes": "metadata[path].citations[].polygon, divided by page width/height",
   "docs": 90,
   "incomplete": false,
   "values": 3974,
   "scored": 3974,
   "outcomes": {
    "usable": 3812,
    "next_row": 1,
    "same_line_other_column": 42,
    "other_copy": 58,
    "elsewhere_on_page": 20,
    "another_page": 0,
    "no_box": 28,
    "loose": 7,
    "not_returned": 6
   }
  },
  {
   "id": "landing",
   "name": "LandingAI",
   "boxes": "Ground API: matching atomic_grounding[].box, else the block or table cell grounding.box (page fractions)",
   "docs": 90,
   "incomplete": false,
   "values": 3974,
   "scored": 3974,
   "outcomes": {
    "usable": 3634,
    "next_row": 11,
    "same_line_other_column": 16,
    "other_copy": 5,
    "elsewhere_on_page": 21,
    "another_page": 1,
    "no_box": 6,
    "loose": 266,
    "not_returned": 14
   }
  },
  {
   "id": "llama",
   "name": "LlamaExtract",
   "boxes": "field_metadata citation[].bounding_boxes, divided by page_dimensions",
   "docs": 90,
   "incomplete": false,
   "values": 3974,
   "scored": 3974,
   "outcomes": {
    "usable": 3863,
    "next_row": 1,
    "same_line_other_column": 26,
    "other_copy": 50,
    "elsewhere_on_page": 25,
    "another_page": 4,
    "no_box": 4,
    "loose": 1,
    "not_returned": 0
   }
  },
  {
   "id": "reducto",
   "name": "Reducto",
   "boxes": "citations[].bbox (page fractions)",
   "docs": 90,
   "incomplete": false,
   "values": 3974,
   "scored": 3974,
   "outcomes": {
    "usable": 3718,
    "next_row": 33,
    "same_line_other_column": 38,
    "other_copy": 52,
    "elsewhere_on_page": 124,
    "another_page": 1,
    "no_box": 0,
    "loose": 6,
    "not_returned": 2
   }
  },
  {
   "id": "unsiloed",
   "name": "Unsiloed",
   "boxes": "citation.bbox, divided by citation.page_width/page_height",
   "docs": 90,
   "incomplete": false,
   "values": 3974,
   "scored": 3974,
   "outcomes": {
    "usable": 3954,
    "next_row": 1,
    "same_line_other_column": 0,
    "other_copy": 1,
    "elsewhere_on_page": 14,
    "another_page": 1,
    "no_box": 0,
    "loose": 1,
    "not_returned": 2
   }
  }
 ]
};
