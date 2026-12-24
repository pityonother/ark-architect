"""Explain the original hammer's two skin phases. No game hooks.

The model accepts observed construction order and a target-compatibility test.
It is deliberately independent of file order and of all mesh appearance checks.
It describes the 5.8.3 single Template Skins option for resolved, usable assets.
"""
from collections import Counter
from dataclasses import dataclass


@dataclass(frozen=True)
class Skin:
    path: str
    mod: int
    series: int


def family(row):
    if row['skin'] == 'None':
        return None
    return Skin(row['skin'], row['skinId'], row['skinVariant'])


def predict(rows, order, during, valid, choices=(None,)):
    """None means the *unresolved* Template Skins entry. () skips the menu.

    `order` is the order of already built IDs, not upload order. `during`
    contains those built with the skin switch on. `valid(skin, row)` must
    incorporate the actual Blueprint event for the targeted structure.
    """
    order, slots, during = tuple(order), list(choices), set(during)
    if (len(order) != len(rows) or set(order) != set(rows) or not during.issubset(rows)
            or len(set(slots)) != len(slots) or any(x is not None and not isinstance(x, Skin) for x in slots)):
        raise ValueError('需要完整且唯一的已建顺序和菜单项')
    result = {}
    for i in order:
        e = rows[i]
        original = family(e)
        if original and i in during:
            result[i] = ('build', original, ())
            continue
        result[i] = ('bare', None, ())
        for j, skin in enumerate(slots):
            if skin is None:
                if not original:
                    continue
                slots[j] = skin = original
            if valid(skin, e):
                result[i] = ('menu', skin, tuple(e['skinData']['stringParams']))
                break
    return result, slots


def variant_bound(rows, placements):
    """Optimistic bound for one unresolved option per hammer, zero external edits.

    Assumes correct initial skin classes, no alternate item choices and an
    explicit nonempty VRT on each affected structure. Ignores dependencies,
    valid snap targets, materials and release order. It is not a build plan.
    """
    if type(placements) is not int or placements < 1:
        raise ValueError('落锤次数必须是正整数')
    counts = Counter()
    for e in rows.values():
        if not (skin := family(e)):
            continue
        args = e['skinData']['stringParams']
        if not args or not any(str(v).startswith('VRT^') for v in args):
            raise ValueError('仅对明确保存变体参数的模板推算上界')
        counts[skin] += 1
    cap = sum(v for _, v in counts.most_common(placements))
    return dict(total=sum(counts.values()), families=len(counts), maximum=cap,
                minimumRemaining=sum(counts.values()) - cap)


def order_study(rows, order, available, valid, during=(), detailed=False):
    """Compare optional menu priorities without granting or registering any cosmetics.

    This is a simulation, not an observed run. Compare all non-empty ordered
    selections at the supplied switch settings. Require full skin identity.
    """
    from itertools import permutations

    options = (None, *available)
    if (len(options) > 5 or len(set(options)) != len(options)
            or any(not isinstance(s, Skin) for s in available)):
        raise ValueError('仅支持模板项和至多四个不同的可选系列')
    order, during = tuple(order), set(during)
    desired = {i: (family(e), tuple(e['skinData']['stringParams'])) for i, e in rows.items()}
    tests = []
    for size in range(1, len(options) + 1):
        for candidates in permutations(options, size):
            states, resolved = predict(rows, order, during, valid, candidates)
            chosen = [s.series if s else 'template' for s in candidates]
            errors = sum(desired[i] != (selected, args) for i, (_, selected, args) in states.items())
            item = dict(choices=chosen, errors=errors)
            if detailed:
                counts = Counter()
                for i, (_, selected, args) in states.items():
                    goal, values = desired[i]
                    if goal != selected:
                        why = 'wrong' if selected else 'missing'
                    else:
                        why = 'params' if values != args else 'match'
                    counts[goal.series if goal else 0, why] += 1
                item.update(resolved=[s.series if s else None for s in resolved],
                            counts=sorted([k, why, n] for (k, why), n in counts.items()))
            tests.append(item)
    return tests
