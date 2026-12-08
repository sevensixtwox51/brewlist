import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
W = instrumented(', marks=sum(c["counters"] for c in creatures if (c.get("card") or {}).get("name") == "Mage Tower Referee"), spawns=sum(1 for c in creatures if "Spawn" in c["subtypes"])')
base = [('Swamp', 12), ('Mountain', 12), ('Mage Tower Referee', 4), ('Rakdos Cackler', 8), ('Hill Giant', 4)]
marks = sum(peek(base, 'Tyrox, Saurid Tyrant', 9, s, None, W)['marks'] for s in range(40)) / 40
check('a multicolored spell grows Mage Tower Referee', marks > 0.5, marks)
none = sum(peek([('Swamp', 12), ('Mountain', 12), ('Mage Tower Referee', 4), ('Hill Giant', 12)], 'Tyrox, Saurid Tyrant', 9, s, None, W)['marks'] for s in range(40)) / 40
check('and a mono-colored one does not', none < marks / 3, none)
spawn = sum(peek([('Swamp', 20), ('Glaring Fleshraker', 4), ('Sol Ring', 1), ('Mind Stone', 1), ('Arcane Signet', 1), ('Walking Corpse', 6)], 'Tyrox, Saurid Tyrant', 9, s, None, W)['spawns'] for s in range(40)) / 40
check('a colorless spell makes an Eldrazi Spawn for Glaring Fleshraker', spawn > 0.3, spawn)
print('FAILURES:', fails or 'none')
