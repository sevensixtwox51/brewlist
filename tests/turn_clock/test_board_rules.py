"""Battle cry with attacking tokens that stay (Hero of Bladehold), Chandra's Ignition, Mirror Box and Shifting Woodland's copy."""
import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
from brewlist import mana_sim as ms


def quiet(n=ns):
    """A game with nothing in its way, so damage is exact."""
    n['BLOCKS'] = 0
    return n


def getc(name):
    deck, *_ = prep([(name, 1), ('Plains', 1)])
    return next(x for x in deck if x['name'] == name)


# -- reading
hero = getc('Hero of Bladehold')['profile']
check('Hero of Bladehold: battle cry is read, and its tokens come in attacking', hero['hive'].get('battle_cry') and hero['on_attack'][0]['joining'], hero['hive'])
box = getc('Mirror Box')['profile']
check('Mirror Box: all three lines are read', box['hive'].get('mirror_box') and box['hive'].get('namesake_box') and box['type_anthem'] == (('legendary',), 1),
      (box['hive'], box['type_anthem']))
check("Chandra's Ignition is read", any(a.get('ignition') for a in getc("Chandra's Ignition")['profile']['etb_special']), '')
woods = ms.manland_of("Delirium — {2}{G}{G}: This land becomes a copy of target permanent card in your graveyard until end of turn. Activate only if there are four or more card types among cards in your graveyard.", 'Shifting Woodland')
check('Shifting Woodland: a copy for {2}{G}{G}', woods and woods['mana'] == 4 and woods['pips'] == {'G': 2} and woods['yard'] and woods['delirium'], woods)

# -- Hero of Bladehold: it swings for 3, and two 1/1 Soldiers come in attacking as 2/1s
r = peek([('Plains', 40)], 'Hero of Bladehold', 5, 3, n=quiet())
check('Hero of Bladehold: 7 damage on its first attack (3 + two Soldiers at +1)', r['damage'] == 7, (r['damage'], r['creatures']))
r = peek([('Plains', 40)], 'Hero of Bladehold', 6, 3, n=quiet())
check('the Soldiers stay and attack again beside two new ones: 7 + 11', r['damage'] == 18, (r['damage'], r['creatures']))

# -- Chandra's Ignition: through a 9/3 it does 9 to each opponent, after the attack
lands = [('Swamp', 20), ('Mountain', 20)]
base = peek(lands, 'Yargle, Glutton of Urborg', 6, 3, n=quiet())
burn = peek(lands + [("Chandra's Ignition", 30)], 'Yargle, Glutton of Urborg', 6, 3, n=quiet())
check("Chandra's Ignition adds the source's power to each opponent", burn['damage'] >= base['damage'] + 9, (base['damage'], burn['damage']))
small = peek(lands + [("Chandra's Ignition", 30)], 'Isamaru, Hound of Konda', 7, 3, n=quiet())
plain = peek(lands + [('Lightning Strike', 0)], 'Isamaru, Hound of Konda', 7, 3, n=quiet())
check('and is held when the creature is too small to be worth a card', small['damage'] == plain['damage'], (small['damage'], plain['damage']))

three = [('Swamp', 14), ('Mountain', 14), ('Plains', 14), ('Savannah Lions', 14), ("Chandra's Ignition", 25)]
burned = sum(1 for seed in range(12) if not any(p == 2 for p, *_ in peek(three, 'Yargle, Glutton of Urborg', 8, seed, n=quiet())['creatures']))
kept = sum(1 for seed in range(12) if not any(p == 2 for p, *_ in peek([x for x in three if 'Ignition' not in x[0]], 'Yargle, Glutton of Urborg', 8, seed, n=quiet())['creatures']))
check('it burns your own small creatures too', burned > kept, (burned, kept))

# -- Mirror Box: legends +1/+1, and +1/+1 for each other creature of the same name
with_box = peek(lands + [('Mirror Box', 30)], 'Yargle, Glutton of Urborg', 7, 3, n=quiet())
check('Mirror Box: a legend is one bigger for each Mirror Box', any(p >= 10 for p, *_ in with_box['creatures']), with_box['creatures'])
pack = [('Plains', 30), ('Savannah Lions', 30)]
lions = [p for p, *_ in peek(pack + [('Mirror Box', 30)], 'Isamaru, Hound of Konda', 6, 3, n=quiet())['creatures']]
bare = [p for p, *_ in peek(pack, 'Isamaru, Hound of Konda', 6, 3, n=quiet())['creatures']]
check('same-named nontoken creatures pump each other', max(lions) > 3 and max(bare) == 2, (lions, bare))


# -- Shifting Woodland: with delirium forced on and the library standing in for the graveyard, it attacks as the creature card there
def forced():
    src = inspect.getsource(t._game)
    for old, new in (('if copied is None or (m["delirium"] and not delirious()):', 'if copied is None:'),
                     ('for x in yard if x.get("creature") and x.get("profile") and x["profile"]["power"] > 0',
                      'for x in yard + table.library if x.get("creature") and x.get("profile") and x["profile"]["power"] > 0')):
        assert old in src, old
        src = src.replace(old, new)
    space = dict(vars(t))
    space['PEEK'] = {}
    exec(src.replace('    return {"kill_turn": kill_turn,', '    PEEK.update(damage=damage)\n    return {"kill_turn": kill_turn,'), space)
    exec(inspect.getsource(t._play), space)
    return space


woodland = [('Forest', 25), ('Shifting Woodland', 15), ('Yargle, Glutton of Urborg', 6)]  # nothing here can be cast
copying = peek(woodland, 'Isamaru, Hound of Konda', 7, 5, n=quiet(forced()))
honest = peek(woodland, 'Isamaru, Hound of Konda', 7, 5, n=quiet())
check('Shifting Woodland attacks as the creature card when delirium is on, and not before', copying['damage'] >= 9 and honest['damage'] == 0, (copying['damage'], honest['damage']))

print('FAILURES:', fails if fails else 'none')
