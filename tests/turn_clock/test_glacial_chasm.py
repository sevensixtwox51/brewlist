"""Glacial Chasm: a land that costs a land, taps for nothing, stops your attacks and prevents all damage to you."""
import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
from brewlist import coverage as cov

TEVAL, CHASM, ISAMARU = 'Teval, the Balanced Scale', 'Glacial Chasm', 'Isamaru, Hound of Konda'
BASE = [('Swamp', 20), ('Forest', 20), ('Island', 10), (CHASM, 1), (TEVAL, 1), ('Icetill Explorer', 1)]

reader = cov.Reader(t.ensure_card_stats([]))
got = {x['text'][:40]: x['mark'] for x in cov.audit_card(reader, CHASM, gp[c.normalize_name(CHASM)])['lines']}
check('every line of Glacial Chasm is read', all(m == 'read' for m in got.values()), got)

deck, *_ = prep([(CHASM, 1), ('Plains', 1)])
chasm = next(x for x in deck if x['name'] == CHASM)
check('it is a haven, not a mana land: 2 life of upkeep, and it shields you',
      chasm['kind'] == 'haven' and chasm['amount'] == 0 and chasm['haven'] == {'life': 2, 'shield': True}, chasm)


def on_battlefield(g, name=CHASM):
    g['table'].battlefield.append(g['table'].land_entry(take(g, name), 1, False))


def lands(g):
    return sorted(e['card']['name'] for e in g['table'].battlefield if e.get('card'))


def bury(g, *names):
    g['yard'].extend(take(g, n) for n in names)


def zombies(g):
    return sum(1 for x in g['creatures'] if 'Zombie' in x['subtypes'])


def teval_returns(g):
    """Teval's attack trigger without its mill, so the graveyard holds only what the check put there."""
    body = g['creatures'][0]
    rule = next(p for p in g['permanents'] if p['card']['name'] == TEVAL)['profile']['on_attack'][0]
    g['apply_effects']({**rule, 'attack_mill': 0}, g['turn'], body)


seen = {}


def upkeep(g):
    on_battlefield(g)
    g['haven_upkeep'](g['turn'])
    seen['upkeep'] = (lands(g), [x['name'] for x in g['yard']])


scene(BASE, upkeep, ISAMARU)
check('with nobody attacking you, the upkeep is not paid and it goes to the graveyard',
      CHASM not in seen['upkeep'][0] and CHASM in seen['upkeep'][1], seen['upkeep'])


def alone(g):
    g['table'].battlefield.clear()
    on_battlefield(g, 'Swamp')
    enter(g, TEVAL)
    g['yard'].clear()
    bury(g, CHASM)
    before = zombies(g)
    teval_returns(g)
    seen['alone'] = (lands(g), [x['name'] for x in g['yard']], zombies(g) - before)


scene(BASE, alone, ISAMARU)
check('Teval returns it for a Zombie, and it is the land it sacrifices', seen['alone'] == (['Swamp'], [CHASM], 1), seen['alone'])


def choice(g):
    g['table'].battlefield.clear()
    enter(g, TEVAL)
    g['yard'].clear()
    bury(g, CHASM, 'Forest')
    teval_returns(g)
    seen['choice'] = (lands(g), [x['name'] for x in g['yard']])


scene(BASE, choice, ISAMARU)
check('a land that makes mana is returned first', seen['choice'] == (['Forest'], [CHASM]), seen['choice'])


def all_back(g):
    g['table'].battlefield.clear()
    g['yard'].clear()
    bury(g, CHASM, 'Forest', 'Swamp')
    g['return_lands'](g['turn'])
    seen['all'] = (lands(g), [x['name'] for x in g['yard']])


scene(BASE, all_back, ISAMARU)
check('"return all land cards" brings it too, and it pays with itself', seen['all'] == (['Forest', 'Swamp'], [CHASM]), seen['all'])


def after_combat(g, teval):
    g['table'].battlefield.clear()
    on_battlefield(g, 'Swamp')
    if teval:
        enter(g, TEVAL)
    g['table'].hand.append(take(g, CHASM))
    g['table'].land_drops, g['table'].drops_used = 1, 0
    g['yard'].clear()
    g['haven_after_combat'](g['turn'])
    seen['after', teval] = (lands(g), [x['name'] for x in g['yard']])


scene(BASE, lambda g: after_combat(g, True), ISAMARU)
check('a spare land drop puts it in the graveyard for Teval to use', seen['after', True] == (['Swamp'], [CHASM]), seen['after', True])
scene(BASE, lambda g: after_combat(g, False), ISAMARU)
check('with no way to get it back, it is kept in hand for when it is needed', seen['after', False] == (['Swamp'], []), seen['after', False])

def kept(g):
    g['table'].battlefield.clear()
    on_battlefield(g, 'Cabal Coffers')
    on_battlefield(g)
    g['table'].battlefield.append({'makes': set('WUBRG'), 'amount': 0, 'ready_turn': 1, 'land': False, 'once': True, 'treasure': True})
    g['table'].settle(g['turn'], 0, 0)
    seen['kept'] = (lands(g), sum(1 for e in g['table'].battlefield if e.get('treasure')))


scene(BASE + [('Cabal Coffers', 1)], kept, ISAMARU)
check('a land making no mana this turn stays on the battlefield; a spent Treasure goes', seen['kept'] == (['Cabal Coffers', CHASM], 0), seen['kept'])

# whole games: with nobody fighting back it never stops an attack; against opponents who attack, it saves you
ns['BLOCKS'] = t.BLOCKS = True
ATTACKERS = [('Swamp', 20), ('Forest', 16), ('Grizzly Bears', 24), ('Icetill Explorer', 1)]


def games(cards, mode, n=300, turns=12, shield=True):
    ns['MAX_TURN'] = turns
    deck, cmd, colors, combos, _ = prep(cards, TEVAL)
    for x in deck:
        if x.get('haven') and not shield:
            x['haven'] = {**x['haven'], 'shield': False}
    return [ns['_play'](deck, cmd, colors, combos, random.Random(s), mode) for s in range(n)]


damage = lambda runs: sum(r['damage'] for r in runs)
with_chasm, without = games(ATTACKERS + [(CHASM, 8)], None), games(ATTACKERS + [('Sword of the Ages', 8)], None)
check('goldfishing with it does not cost attacks', damage(with_chasm) > 0.9 * damage(without), (damage(with_chasm), damage(without)))
deaths = lambda runs: sum(r['died'] for r in runs)
shielded = games(ATTACKERS + [(CHASM, 8)], 'fight', turns=14)
bare = games(ATTACKERS + [(CHASM, 8)], 'fight', turns=14, shield=False)
check('against attackers it keeps you alive', deaths(shielded) < 0.6 * deaths(bare), (deaths(shielded), deaths(bare)))
print('FAILURES:', fails if fails else 'none')
