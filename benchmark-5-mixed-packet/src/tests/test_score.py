"""python tests/test_score.py: the scorer gives the right answer on the ground truth itself and on known mistakes."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
import packets  # noqa: E402
from paths import PILOT  # noqa: E402
from score import score  # noqa: E402


def perfect(gt):
    return [{'pages': list(d['pages']), 'type': d['type']} for d in gt['documents']]


def check(name, got, want):
    ok = all(got.get(k) == v for k, v in want.items())
    print(('ok  ' if ok else 'FAIL'), name, {k: got.get(k) for k in want})
    return ok


def main():
    good = True
    gt = packets.load('claim-01')
    docs = gt['documents']
    s = score(gt, perfect(gt))['summary']
    good &= check('ground truth scores perfectly', s, {'pages_wrong_schema': 0, 'not_separated': 0, 'split': 0})
    # two neighbours of the same type in one segment: every page right, counted as not separated only
    i = next(i for i in range(len(docs) - 1) if docs[i]['type'] == docs[i + 1]['type'])
    segs = perfect(gt)
    segs[i:i + 2] = [{'pages': docs[i]['pages'] + docs[i + 1]['pages'], 'type': docs[i]['type']}]
    s = score(gt, segs)['summary']
    good &= check('same-type neighbours merged', s, {'pages_wrong_schema': 0, 'not_separated': 2})
    # neighbours of different types merged: the second document's pages go to the wrong schema
    j = next(j for j in range(len(docs) - 1) if docs[j]['type'] != docs[j + 1]['type'])
    segs = perfect(gt)
    segs[j:j + 2] = [{'pages': docs[j]['pages'] + docs[j + 1]['pages'], 'type': docs[j]['type']}]
    s = score(gt, segs)['summary']
    good &= check('different-type neighbours merged', s, {'pages_wrong_schema': len(docs[j + 1]['pages']),
                                                          'documents_with_a_page_on_the_wrong_schema': 1, 'not_separated': 0})
    # a document split in two, both halves right: no pages wrong, counted as split only
    big = next(i for i, d in enumerate(docs) if len(d['pages']) >= 3)
    segs = perfect(gt)
    p = docs[big]['pages']
    segs[big:big + 1] = [{'pages': p[:1], 'type': docs[big]['type']}, {'pages': p[1:], 'type': docs[big]['type']}]
    s = score(gt, segs)['summary']
    good &= check('split, same type', s, {'pages_wrong_schema': 0, 'split': 1})
    # ...and with the second half labelled as something else
    segs[big + 1] = {**segs[big + 1], 'type': 'crash_report' if docs[big]['type'] != 'crash_report' else 'loss_notice'}
    s = score(gt, segs)['summary']
    good &= check('split, second half wrong type', s, {'pages_wrong_schema': len(p) - 1, 'documents_with_a_page_on_the_wrong_schema': 1})
    # a look-alike type is the wrong schema, even within one team
    k = next(i for i, d in enumerate(docs) if d['type'] == 'medical_bill')
    segs = perfect(gt)
    segs[k] = {**segs[k], 'type': 'hospital_bill'}
    s = score(gt, segs)['summary']
    good &= check('medical bill filed as hospital bill', s, {'pages_wrong_schema': len(docs[k]['pages'])})
    # unknown type, a dropped page, a page in two segments of different types
    segs = perfect(gt)
    segs[0] = {**segs[0], 'type': 'not_a_type'}
    segs[-1] = {**segs[-1], 'pages': []}
    segs.append({'pages': [docs[1]['pages'][0]], 'type': 'other'})
    s = score(gt, segs)['summary']
    good &= check('unknown type, missing page, double-claimed page', s,
                  {'pages_missing': len(docs[-1]['pages']), 'pages_wrong': len(docs[0]['pages']) + 1})
    # blank pages aren't scored, wherever they go
    for g in (packets.load(x) for x in ['loan-01', 'loan-02']):
        blanks = [x['page'] for x in g['page_list'] if x['blank']]
        if blanks:
            segs = perfect(g)
            for sg in segs:
                sg['pages'] = [x for x in sg['pages'] if x not in blanks]
            s = score(g, segs)['summary']
            good &= check(f'blank pages left out ({g["id"]})', s, {'pages_wrong_schema': 0})
            break
    # the breakdown by challenge adds up, and a wrong near-miss page is counted under near_miss
    segs = perfect(gt)
    k = next(i for i, d in enumerate(docs) if d.get('near_miss_of'))
    segs[k] = {**segs[k], 'type': docs[k]['near_miss_of']}
    s = score(gt, segs)['summary']
    bc = s['by_challenge']
    good &= check('near-miss filed as its look-alike', {'near_miss_wrong': bc['near_miss']['wrong_schema'], 'adds_up': sum(v['pages'] for v in bc.values()) == s['pages']},
                  {'near_miss_wrong': len(docs[k]['pages']), 'adds_up': True})
    run_id, pdf, pg = packets.pilot(PILOT)
    s = score(pg, perfect(pg))['summary']
    good &= check(f'pilot {run_id} ({pg["pages"]} pages)', s, {'pages_wrong_schema': 0, 'documents': 1})
    sys.exit(0 if good else 1)


if __name__ == '__main__':
    main()
