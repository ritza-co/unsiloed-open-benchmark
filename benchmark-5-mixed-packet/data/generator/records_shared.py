"""Records for types every packet can contain."""


def fax_cover_sheet(case, rng, spec):
    s, t = spec['sender'], spec['to']
    return {'title': None, 'sender': s, 'to': t, 'pages': spec['pages'], 'date': spec['date'], 'note': spec.get('note', ''),
            'time': f"{rng.randrange(7, 18):02d}:{rng.randrange(0, 60):02d}", 'urgent': rng.random() < 0.3,
            'key': {'from_name': s['name'], 'to_name': t['name'], 'pages': str(spec['pages'])}}


RECORDS = {'fax_cover_sheet': fax_cover_sheet}
