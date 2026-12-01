window.RESULTS = {
 "built": "2026-12-01",
 "dataset": "mixed-packets-v1",
 "packets": 4,
 "pages": 124,
 "documents": 70,
 "scored_pages": 124,
 "types": {
  "loan": 20,
  "claim": 17
 },
 "challenges": [
  {
   "key": "near_miss",
   "label": "Near-miss",
   "meaning": "A document that matches no type but resembles one, such as a 1099 beside the W-2s. It should go to intake review"
  },
  {
   "key": "inside_page",
   "label": "Inside page",
   "meaning": "A page inside a document that looks like a different document on its own, such as the pay history attached to a verification of employment"
  },
  {
   "key": "weak_title",
   "label": "Weak title",
   "meaning": "A first page whose title is covered by a sticky note or stamp, cut off by the fax, or printed as a plain \"Statement\""
  },
  {
   "key": "cover_sheet",
   "label": "Fax cover sheet",
   "meaning": "A cover sheet that lists the documents that follow it"
  },
  {
   "key": "look_alike",
   "label": "Look-alike",
   "meaning": "A document next to a different type it can be mistaken for, such as a Loan Estimate beside a Closing Disclosure"
  },
  {
   "key": "easy",
   "label": "Plain",
   "meaning": "None of the above"
  }
 ],
 "packet_list": [
  {
   "id": "loan-01",
   "kind": "loan",
   "pages": 33,
   "documents": 16
  },
  {
   "id": "loan-02",
   "kind": "loan",
   "pages": 28,
   "documents": 17
  },
  {
   "id": "claim-01",
   "kind": "claim",
   "pages": 29,
   "documents": 18
  },
  {
   "id": "claim-02",
   "kind": "claim",
   "pages": 34,
   "documents": 19
  }
 ],
 "providers": [
  {
   "id": "extend",
   "name": "Extend",
   "method": "One async split run: split and classify with splitClassifications",
   "method_source": "docs.extend.ai/splitting/overview (\"loan packages, claim files\"); docs.extend.ai/api-reference/endpoints/split/create-split-run",
   "pages": 124,
   "wrong": 0,
   "missing": 0,
   "documents": 70,
   "documents_wrong": 0,
   "not_separated": 0,
   "split": 1,
   "wrong_schema": 0,
   "by_challenge": {
    "near_miss": {
     "pages": 13,
     "wrong": 0
    },
    "inside_page": {
     "pages": 10,
     "wrong": 0
    },
    "weak_title": {
     "pages": 9,
     "wrong": 0
    },
    "cover_sheet": {
     "pages": 6,
     "wrong": 0
    },
    "look_alike": {
     "pages": 61,
     "wrong": 0
    },
    "easy": {
     "pages": 25,
     "wrong": 0
    }
   },
   "by_packet": {
    "loan-01": {
     "pages": 33,
     "wrong": 0
    },
    "loan-02": {
     "pages": 28,
     "wrong": 0
    },
    "claim-01": {
     "pages": 29,
     "wrong": 0
    },
    "claim-02": {
     "pages": 34,
     "wrong": 0
    }
   },
   "errors": []
  },
  {
   "id": "reducto",
   "name": "Reducto",
   "method": "One call: /split_async with Deep Split, one section per type, partition_key per document",
   "method_source": "docs.reducto.ai/split (partition_key for repeating sections, async); docs.reducto.ai/configs/split/deep-split (claim packets, loan files); docs.reducto.ai/classify/overview (\"Split works best when you have multi-document packets\")",
   "pages": 124,
   "wrong": 0,
   "missing": 0,
   "documents": 70,
   "documents_wrong": 0,
   "not_separated": 0,
   "split": 1,
   "wrong_schema": 0,
   "by_challenge": {
    "near_miss": {
     "pages": 13,
     "wrong": 0
    },
    "inside_page": {
     "pages": 10,
     "wrong": 0
    },
    "weak_title": {
     "pages": 9,
     "wrong": 0
    },
    "cover_sheet": {
     "pages": 6,
     "wrong": 0
    },
    "look_alike": {
     "pages": 61,
     "wrong": 0
    },
    "easy": {
     "pages": 25,
     "wrong": 0
    }
   },
   "by_packet": {
    "loan-01": {
     "pages": 33,
     "wrong": 0
    },
    "loan-02": {
     "pages": 28,
     "wrong": 0
    },
    "claim-01": {
     "pages": 29,
     "wrong": 0
    },
    "claim-02": {
     "pages": 34,
     "wrong": 0
    }
   },
   "errors": []
  },
  {
   "id": "llama",
   "name": "LlamaSplit",
   "method": "One call: Split with our categories (agentic parse tier)",
   "method_source": "developers.llamaindex.ai/llamaparse/split/ (overview), /llamaparse/split/response-format/, /reference/python/resources/split/methods/create/, /llamaparse/parse/guides/tiers/ (agentic for scanned pages)",
   "pages": 124,
   "wrong": 4,
   "missing": 0,
   "documents": 70,
   "documents_wrong": 3,
   "not_separated": 0,
   "split": 1,
   "wrong_schema": 4,
   "by_challenge": {
    "near_miss": {
     "pages": 13,
     "wrong": 0
    },
    "inside_page": {
     "pages": 10,
     "wrong": 2
    },
    "weak_title": {
     "pages": 9,
     "wrong": 0
    },
    "cover_sheet": {
     "pages": 6,
     "wrong": 2
    },
    "look_alike": {
     "pages": 61,
     "wrong": 0
    },
    "easy": {
     "pages": 25,
     "wrong": 0
    }
   },
   "by_packet": {
    "loan-01": {
     "pages": 33,
     "wrong": 1
    },
    "loan-02": {
     "pages": 28,
     "wrong": 0
    },
    "claim-01": {
     "pages": 29,
     "wrong": 0
    },
    "claim-02": {
     "pages": 34,
     "wrong": 3
    }
   },
   "errors": [
    {
     "packet": "loan-01",
     "page": 31,
     "what": "Fax cover sheet",
     "filed_as": "Other",
     "should_be": "Fax cover sheet",
     "challenge": "cover_sheet"
    },
    {
     "packet": "claim-02",
     "page": 23,
     "what": "Fax cover sheet",
     "filed_as": "Wage verification",
     "should_be": "Fax cover sheet",
     "challenge": "cover_sheet"
    },
    {
     "packet": "claim-02",
     "page": 33,
     "what": "Demand letter: a page that looks like a medical bill on its own",
     "filed_as": "Medical bill",
     "should_be": "Demand letter",
     "challenge": "inside_page"
    },
    {
     "packet": "claim-02",
     "page": 34,
     "what": "Demand letter: a page that looks like a medical bill on its own",
     "filed_as": "Medical bill",
     "should_be": "Demand letter",
     "challenge": "inside_page"
    }
   ]
  },
  {
   "id": "landing",
   "name": "LandingAI",
   "method": "Two calls: a Parse Job, then Split on its Markdown, one Split Type per type with an identifier",
   "method_source": "docs.landing.ai/dpt3/split (Split Rules, identifiers, 19 Split Types, `uncategorized`); docs.landing.ai/dpt3/overview (\"Use when one file contains several documents\")",
   "pages": 124,
   "wrong": 5,
   "missing": 0,
   "documents": 70,
   "documents_wrong": 3,
   "not_separated": 2,
   "split": 10,
   "wrong_schema": 5,
   "by_challenge": {
    "near_miss": {
     "pages": 13,
     "wrong": 4
    },
    "inside_page": {
     "pages": 10,
     "wrong": 1
    },
    "weak_title": {
     "pages": 9,
     "wrong": 0
    },
    "cover_sheet": {
     "pages": 6,
     "wrong": 0
    },
    "look_alike": {
     "pages": 61,
     "wrong": 0
    },
    "easy": {
     "pages": 25,
     "wrong": 0
    }
   },
   "by_packet": {
    "loan-01": {
     "pages": 33,
     "wrong": 4
    },
    "loan-02": {
     "pages": 28,
     "wrong": 0
    },
    "claim-01": {
     "pages": 29,
     "wrong": 0
    },
    "claim-02": {
     "pages": 34,
     "wrong": 1
    }
   },
   "errors": [
    {
     "packet": "loan-01",
     "page": 12,
     "what": "Classic card statement",
     "filed_as": "Bank statement",
     "should_be": "Other",
     "challenge": "near_miss"
    },
    {
     "packet": "loan-01",
     "page": 13,
     "what": "Classic card statement",
     "filed_as": "Bank statement",
     "should_be": "Other",
     "challenge": "near_miss"
    },
    {
     "packet": "loan-01",
     "page": 32,
     "what": "ALTA buyer's settlement statement",
     "filed_as": "Closing Disclosure",
     "should_be": "Other",
     "challenge": "near_miss"
    },
    {
     "packet": "loan-01",
     "page": 33,
     "what": "ALTA buyer's settlement statement",
     "filed_as": "Closing Disclosure",
     "should_be": "Other",
     "challenge": "near_miss"
    },
    {
     "packet": "claim-02",
     "page": 33,
     "what": "Demand letter: a page that looks like a medical bill on its own",
     "filed_as": "Medical bill",
     "should_be": "Demand letter",
     "challenge": "inside_page"
    }
   ]
  },
  {
   "id": "unsiloed",
   "name": "Unsiloed",
   "method": "One call: /splitter splits and labels each part",
   "method_source": "unsiloed.ai/docs/api-reference/splitting/split-document; unsiloed.ai/docs/document-processing/splitting/quickstart (pages that fit no category go to the closest match)",
   "pages": 124,
   "wrong": 16,
   "missing": 0,
   "documents": 70,
   "documents_wrong": 12,
   "not_separated": 6,
   "split": 0,
   "wrong_schema": 16,
   "by_challenge": {
    "near_miss": {
     "pages": 13,
     "wrong": 7
    },
    "inside_page": {
     "pages": 10,
     "wrong": 4
    },
    "weak_title": {
     "pages": 9,
     "wrong": 1
    },
    "cover_sheet": {
     "pages": 6,
     "wrong": 0
    },
    "look_alike": {
     "pages": 61,
     "wrong": 1
    },
    "easy": {
     "pages": 25,
     "wrong": 3
    }
   },
   "by_packet": {
    "loan-01": {
     "pages": 33,
     "wrong": 5
    },
    "loan-02": {
     "pages": 28,
     "wrong": 1
    },
    "claim-01": {
     "pages": 29,
     "wrong": 3
    },
    "claim-02": {
     "pages": 34,
     "wrong": 7
    }
   },
   "errors": [
    {
     "packet": "loan-01",
     "page": 2,
     "what": "Verification of employment: a page that looks like a pay stub on its own",
     "filed_as": "Pay stub",
     "should_be": "Verification of employment",
     "challenge": "inside_page"
    },
    {
     "packet": "loan-01",
     "page": 12,
     "what": "Classic card statement",
     "filed_as": "Credit report",
     "should_be": "Other",
     "challenge": "near_miss"
    },
    {
     "packet": "loan-01",
     "page": 13,
     "what": "Classic card statement",
     "filed_as": "Credit report",
     "should_be": "Other",
     "challenge": "near_miss"
    },
    {
     "packet": "loan-01",
     "page": 32,
     "what": "ALTA buyer's settlement statement",
     "filed_as": "Closing Disclosure",
     "should_be": "Other",
     "challenge": "near_miss"
    },
    {
     "packet": "loan-01",
     "page": 33,
     "what": "ALTA buyer's settlement statement",
     "filed_as": "Closing Disclosure",
     "should_be": "Other",
     "challenge": "near_miss"
    },
    {
     "packet": "loan-02",
     "page": 11,
     "what": "Verification of employment: a page that looks like a pay stub on its own",
     "filed_as": "Pay stub",
     "should_be": "Verification of employment",
     "challenge": "inside_page"
    },
    {
     "packet": "claim-01",
     "page": 12,
     "what": "Closed rental invoice",
     "filed_as": "Repair estimate",
     "should_be": "Other",
     "challenge": "near_miss"
    },
    {
     "packet": "claim-01",
     "page": 19,
     "what": "Hospital bill",
     "filed_as": "Medical bill",
     "should_be": "Hospital bill",
     "challenge": "easy"
    },
    {
     "packet": "claim-01",
     "page": 22,
     "what": "Explanation of benefits",
     "filed_as": "Medical bill",
     "should_be": "Other",
     "challenge": "near_miss"
    },
    {
     "packet": "claim-02",
     "page": 12,
     "what": "Letter of representation",
     "filed_as": "Fax cover sheet",
     "should_be": "Letter of representation",
     "challenge": "easy"
    },
    {
     "packet": "claim-02",
     "page": 19,
     "what": "Explanation of benefits",
     "filed_as": "Medical bill",
     "should_be": "Other",
     "challenge": "near_miss"
    },
    {
     "packet": "claim-02",
     "page": 20,
     "what": "Medical bill",
     "filed_as": "Hospital bill",
     "should_be": "Medical bill",
     "challenge": "weak_title"
    },
    {
     "packet": "claim-02",
     "page": 22,
     "what": "Hospital bill: fed upside down",
     "filed_as": "Police crash report",
     "should_be": "Hospital bill",
     "challenge": "look_alike"
    },
    {
     "packet": "claim-02",
     "page": 32,
     "what": "Demand letter",
     "filed_as": "Letter of representation",
     "should_be": "Demand letter",
     "challenge": "easy"
    },
    {
     "packet": "claim-02",
     "page": 33,
     "what": "Demand letter: a page that looks like a medical bill on its own",
     "filed_as": "Medical records",
     "should_be": "Demand letter",
     "challenge": "inside_page"
    },
    {
     "packet": "claim-02",
     "page": 34,
     "what": "Demand letter: a page that looks like a medical bill on its own",
     "filed_as": "Medical records",
     "should_be": "Demand letter",
     "challenge": "inside_page"
    }
   ]
  }
 ]
};
