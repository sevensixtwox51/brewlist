import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
def triggers(name):
    return profile_of(name)['draw_trigger']
for name, when in [('Clinquant Skymage', 'each'), ('Psychosis Crawler', 'each'), ('Sheoldred, the Apocalypse', 'each'),
                   ('Knights of Dol Amroth', 'second'), ('Improbable Alliance', 'second'), ('Ro Laren, Double Agent', 'second')]:
    got = triggers(name)
    check(name + ' reads its draw trigger (' + when + ')', len(got) == 1 and got[0]["when"] == when, got)
check('Skymage grows with a counter', triggers('Clinquant Skymage')[0]['counters'], triggers('Clinquant Skymage'))
check('Psychosis Crawler drains', triggers('Psychosis Crawler')[0]['each'] if 'each' in triggers('Psychosis Crawler')[0] else triggers('Psychosis Crawler')[0].get('lose'), triggers('Psychosis Crawler'))
def damage(top, seeds=60):
    return average([(top, 4), ('Gnaw to the Bone', 0)] if False else [(top, 4), ('Divination', 6), ('Island', 20)], None, 8, lambda r: r.get('damage', 0), games=seeds)
with_trigger = damage('Psychosis Crawler')
plain = damage('Grizzly Bears')
check('a drawing deck with a Psychosis Crawler hurts more than one with a plain body', with_trigger > plain, (with_trigger, plain))
def counters(name, seed):
    return max([x[2] for x in peek([(name, 4), ('Divination', 6), ('Island', 20)], None, 8, seed)['perms'] if x[0] == name] or [0])
check('Clinquant Skymage grows every card drawn', counters('Clinquant Skymage', 2) >= 5, counters('Clinquant Skymage', 2))
check('Knights of Dol Amroth grows when a second card is drawn', counters('Knights of Dol Amroth', 2) >= 1, counters('Knights of Dol Amroth', 2))
print('FAILURES:', fails or 'none')
