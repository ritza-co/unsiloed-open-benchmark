window.RESULTS = {
 "built": "2026-12-01",
 "extract": {
  "documents": [
   {
    "id": "w2-01",
    "pages": 1,
    "damage": "fax_hard",
    "type": "w2"
   },
   {
    "id": "w2-05",
    "pages": 1,
    "damage": "scan",
    "type": "w2"
   },
   {
    "id": "w2-07",
    "pages": 1,
    "damage": "phone",
    "type": "w2"
   },
   {
    "id": "account-statement-01",
    "pages": 1,
    "damage": "fax_hard",
    "type": "account_statement"
   },
   {
    "id": "account-statement-05",
    "pages": 2,
    "damage": "scan",
    "type": "account_statement"
   },
   {
    "id": "account-statement-07",
    "pages": 2,
    "damage": "phone",
    "type": "account_statement"
   },
   {
    "id": "insurance-certificate-01",
    "pages": 2,
    "damage": "fax_hard",
    "type": "insurance_certificate"
   },
   {
    "id": "insurance-certificate-05",
    "pages": 2,
    "damage": "scan",
    "type": "insurance_certificate"
   },
   {
    "id": "insurance-certificate-07",
    "pages": 3,
    "damage": "phone",
    "type": "insurance_certificate"
   }
  ],
  "providers": [
   {
    "name": "LandingAI",
    "documents": 9,
    "completed": 9,
    "not_run": [],
    "median_s": 33.7,
    "min_s": 20.8,
    "max_s": 40.8,
    "status_check_s": 1,
    "times": {
     "w2-01": 29.5,
     "w2-05": 20.8,
     "w2-07": 25.1,
     "account-statement-01": 38.6,
     "account-statement-05": 40.8,
     "account-statement-07": 35.1,
     "insurance-certificate-01": 33.7,
     "insurance-certificate-05": 30.3,
     "insurance-certificate-07": 35.9
    }
   },
   {
    "name": "Unsiloed",
    "documents": 9,
    "completed": 9,
    "not_run": [],
    "median_s": 34.6,
    "min_s": 22.0,
    "max_s": 70.2,
    "status_check_s": 1,
    "times": {
     "w2-01": 22.0,
     "w2-05": 35.9,
     "w2-07": 25.2,
     "account-statement-01": 45.4,
     "account-statement-05": 58.4,
     "account-statement-07": 70.2,
     "insurance-certificate-01": 33.1,
     "insurance-certificate-05": 34.3,
     "insurance-certificate-07": 34.6
    }
   },
   {
    "name": "Reducto",
    "documents": 9,
    "completed": 9,
    "not_run": [],
    "median_s": 37.9,
    "min_s": 19.2,
    "max_s": 68.9,
    "status_check_s": 1,
    "times": {
     "w2-01": 19.2,
     "w2-05": 19.4,
     "w2-07": 33.2,
     "account-statement-01": 59.8,
     "account-statement-05": 68.9,
     "account-statement-07": 67.4,
     "insurance-certificate-01": 35.2,
     "insurance-certificate-05": 37.9,
     "insurance-certificate-07": 43.2
    }
   },
   {
    "name": "Extend",
    "documents": 9,
    "completed": 9,
    "not_run": [],
    "median_s": 56.6,
    "min_s": 21.4,
    "max_s": 109.7,
    "status_check_s": 1,
    "times": {
     "w2-01": 52.0,
     "w2-05": 23.3,
     "w2-07": 21.4,
     "account-statement-01": 109.7,
     "account-statement-05": 77.2,
     "account-statement-07": 100.9,
     "insurance-certificate-01": 54.6,
     "insurance-certificate-05": 56.6,
     "insurance-certificate-07": 62.2
    }
   },
   {
    "name": "LlamaExtract",
    "documents": 9,
    "completed": 9,
    "not_run": [],
    "median_s": 101.0,
    "min_s": 63.2,
    "max_s": 201.9,
    "status_check_s": 1,
    "times": {
     "w2-01": 164.0,
     "w2-05": 201.9,
     "w2-07": 188.8,
     "account-statement-01": 120.6,
     "account-statement-05": 79.9,
     "account-statement-07": 63.2,
     "insurance-certificate-01": 64.6,
     "insurance-certificate-05": 73.0,
     "insurance-certificate-07": 101.0
    }
   }
  ]
 },
 "parse": {
  "documents": [
   {
    "id": "mp-43-7c",
    "pages": 5,
    "damage": "clean",
    "type": null
   },
   {
    "id": "mp-43-4d",
    "pages": 5,
    "damage": "fax_hard",
    "type": null
   },
   {
    "id": "hb-133-scales",
    "pages": 4,
    "damage": "photo_blur",
    "type": null
   },
   {
    "id": "hb-133-moisture",
    "pages": 3,
    "damage": "fax",
    "type": null
   },
   {
    "id": "nbs-121-copper",
    "pages": 3,
    "damage": "scan",
    "type": null
   },
   {
    "id": "nbs-121-thermocouple",
    "pages": 3,
    "damage": "phone",
    "type": null
   },
   {
    "id": "naca-r1290-subsonic",
    "pages": 3,
    "damage": "fax",
    "type": null
   },
   {
    "id": "naca-r1292-shock",
    "pages": 3,
    "damage": "faded",
    "type": null
   },
   {
    "id": "doe-1012-turbines",
    "pages": 3,
    "damage": "fax_hard",
    "type": null
   },
   {
    "id": "doe-1012-conduction",
    "pages": 3,
    "damage": "copy3",
    "type": null
   }
  ],
  "providers": [
   {
    "name": "Reducto",
    "documents": 10,
    "completed": 10,
    "not_run": [],
    "median_s": 3.3,
    "min_s": 3.3,
    "max_s": 6.7,
    "status_check_s": 1,
    "times": {
     "mp-43-7c": 3.6,
     "mp-43-4d": 6.7,
     "hb-133-scales": 3.3,
     "hb-133-moisture": 3.4,
     "nbs-121-copper": 3.4,
     "nbs-121-thermocouple": 3.3,
     "naca-r1290-subsonic": 3.3,
     "naca-r1292-shock": 3.3,
     "doe-1012-turbines": 3.3,
     "doe-1012-conduction": 3.3
    }
   },
   {
    "name": "LandingAI",
    "documents": 10,
    "completed": 10,
    "not_run": [],
    "median_s": 12.6,
    "min_s": 9.7,
    "max_s": 24.9,
    "status_check_s": 1,
    "times": {
     "mp-43-7c": 13.9,
     "mp-43-4d": 12.6,
     "hb-133-scales": 24.9,
     "hb-133-moisture": 9.7,
     "nbs-121-copper": 12.6,
     "nbs-121-thermocouple": 11.4,
     "naca-r1290-subsonic": 11.7,
     "naca-r1292-shock": 13.5,
     "doe-1012-turbines": 9.8,
     "doe-1012-conduction": 13.2
    }
   },
   {
    "name": "Extend",
    "documents": 10,
    "completed": 10,
    "not_run": [],
    "median_s": 17.5,
    "min_s": 10.5,
    "max_s": 63.9,
    "status_check_s": 1,
    "times": {
     "mp-43-7c": 12.1,
     "mp-43-4d": 37.3,
     "hb-133-scales": 10.5,
     "hb-133-moisture": 12.0,
     "nbs-121-copper": 44.2,
     "nbs-121-thermocouple": 20.9,
     "naca-r1290-subsonic": 63.9,
     "naca-r1292-shock": 15.5,
     "doe-1012-turbines": 19.5,
     "doe-1012-conduction": 14.4
    }
   },
   {
    "name": "Unsiloed",
    "documents": 10,
    "completed": 10,
    "not_run": [],
    "median_s": 30.650000000000002,
    "min_s": 13.4,
    "max_s": 43.9,
    "status_check_s": 1,
    "times": {
     "mp-43-7c": 29.1,
     "mp-43-4d": 16.8,
     "hb-133-scales": 21.1,
     "hb-133-moisture": 13.4,
     "nbs-121-copper": 43.8,
     "nbs-121-thermocouple": 32.2,
     "naca-r1290-subsonic": 43.9,
     "naca-r1292-shock": 43.0,
     "doe-1012-turbines": 17.9,
     "doe-1012-conduction": 43.8
    }
   },
   {
    "name": "LlamaParse",
    "documents": 5,
    "completed": 5,
    "not_run": [
     "nbs-121-thermocouple",
     "naca-r1290-subsonic",
     "naca-r1292-shock",
     "doe-1012-turbines",
     "doe-1012-conduction"
    ],
    "median_s": 43.9,
    "min_s": 42.1,
    "max_s": 77.4,
    "status_check_s": 1,
    "times": {
     "mp-43-7c": 42.1,
     "mp-43-4d": 77.4,
     "hb-133-scales": 43.9,
     "hb-133-moisture": 43.5,
     "nbs-121-copper": 72.8,
     "nbs-121-thermocouple": null,
     "naca-r1290-subsonic": null,
     "naca-r1292-shock": null,
     "doe-1012-turbines": null,
     "doe-1012-conduction": null
    }
   }
  ]
 }
};
