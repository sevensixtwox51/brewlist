import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
for name in ('Temur Ascendancy', 'Garruk, Curse Breaker', "Garruk's Uprising"):
    arr = profile_of(name)['creature_arrivals']
    check(name + ' watches for a big creature', bool(arr) and arr[0]['min_power'] == 4, arr and arr[0]['min_power'])
check('a plain creature does not', not profile_of('Grizzly Bears')['creature_arrivals'], '')
def lib(ns):
    return sum(peek([('Temur Ascendancy', 3), ('Juggernaut', 7), ('Mountain', 14), ('Forest', 8), ('Island', 8)], None, 7, s, None, ns)['hand'] for s in range(80)) / 80
off = instrumented(swap=('for _ in range(1 + extra_triggers("etb", kinds)):\n                        apply_effects(t, turn_now, perm["creature"])\n                        if isinstance(t["pump"], int) and t["pump"] and perm["creature"] is not None:  # "~ gets +2/+0 until end of turn"\n                            perm["creature"]["temp"] = perm["creature"].get("temp", 0) + t["pump"]\n                        if t.get("copy_power") and perm["creature"] is not None:  # Arni: +X/+0, X the newcomer\'s power\n                            perm["creature"]["temp"] = perm["creature"].get("temp", 0) + size', 'pass'))
check('drawing on a big creature entering fills the hand', lib(ns) > lib(off), (lib(ns), lib(off)))
print('FAILURES:', fails or 'none')
