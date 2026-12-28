"""Normalize public labels only. Database keys and historical links stay intact."""
import re

YEAR = re.compile(r'(?<![a-zA-Z0-9])20[0-9]{2}(?:[-_][0-9]{2}(?![0-9-]))?(?![a-zA-Z0-9])')


def without_years(path):
    def clean(segment):
        if not YEAR.search(segment):
            return segment
        # Keep month and day for dated concert performances.
        segment = re.sub(r'(?<![a-zA-Z0-9])20[0-9]{2}-(\d{2}-\d{2})(?!\d)', r'\1', segment)
        return re.sub(r'[-_]{2,}', '-', YEAR.sub('', segment)).strip('-_') or 'edition'
    return '/'.join(clean(part) for part in path.split('/'))


def public_slugs(paths, reserved=()):
    """Reserve undated URLs first, then allocate distinct names in catalogue order."""
    used = set(reserved)
    used.update(paths)
    result = {}
    for path in paths:
        base = without_years(path)
        candidate = base
        if base != path:
            number = 2
            while candidate in used:
                candidate = (f'{base[:-8]}-{number}-tickets' if base.endswith('-tickets')
                             else f'{base}-{number}')
                number += 1
            used.add(candidate)
        result[path] = candidate
    return result


def canonicalize(rows):
    names = public_slugs(dict.fromkeys(row['canonical'][4:] for row in rows.values()), rows)
    for row in rows.values():
        path = names[row['canonical'][4:]]
        row['canonical'] = '/en/' + path
        if 'ticket_slug' in row:
            row['ticket_slug'] = path
    for original, path in names.items():
        if original != path:
            rows[path] = rows[original].copy()
    return rows
