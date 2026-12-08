import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
lands = [('Field of the Dead', 10), ('Plains', 6), ('Island', 6), ('Swamp', 6), ('Mountain', 6), ('Forest', 6), ('Command Tower', 4), ('Evolving Wilds', 4), ('Terramorphic Expanse', 4)]
def zombies(cards, seeds=40):
    return sum(sum(1 for c in peek(cards, 'Tyrox, Saurid Tyrant', 14, s)['creatures'] if 'Zombie' in c[1]) for s in range(seeds)) / seeds
many = zombies(lands)
few = zombies([('Field of the Dead', 10), ('Mountain', 50)])
check('Field of the Dead makes Zombies once seven different lands are out', many > 0.05 and few == 0, (many, few))
print('FAILURES:', fails or 'none')
