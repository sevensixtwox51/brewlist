"""Turn Clock: a goldfish of how fast a Commander deck can kill ONE opponent who does nothing --
no blockers, no removal, no life gain -- starting from 40 life. It shuffles and plays the deck over
and over on top of the mana goldfish (mana_sim.Table: land drops, ramp, mulligans), casts the
creatures and damage effects it can afford each turn, attacks with everything, and records the turn
the opponent's life runs out.

It reads rules text with a set of patterns, not a full rules engine, so it is a ruler for comparing
builds, not a prediction of a real table. What it understands:
  - creatures: printed power (Scryfall), summoning sickness, haste, double strike, and the tokens a
    creature or spell makes when it enters or at a beginning-of-turn trigger
  - equipment (equip costs, +N/+N, base power, haste, double strike, extra combats, living weapon; moved when its wearer
    can't attack, and kept on the commander in a deck with 6 or more Equipment and Auras) and auras (+N/+N, haste)
  - static team boosts ("creatures you control get +1/+1", "each other Vampire you control gets +1/+1")
    and one-turn team pumps cast on the attack
  - direct damage and life loss to each opponent (ETB, spells, beginning-of-turn triggers), including
    ones that scale with the board (devotion, number of creatures, greatest or total power) and
    pingers (Hellrider's "whenever a creature you control attacks", Impact Tremors)
  - extra combat phases, one-shot and repeatable ("{3}{R}{R}: untap all creatures... additional combat")
  - a commander's own attack trigger: "whenever ~ attacks, create a token" and the "put a creature card
    from your hand onto the battlefield attacking" cheat (Kaalia)
  - combos the deck has already assembled (Commander Spellbook's "included" list) that win the game --
    infinite damage or life loss, an outright win, infinite combat -- once every piece is castable
  - card draw: spells cast with the mana the damage plays leave, engines drawing every turn, ETB draws on creatures
  - the whole table: three opponents at 40, attackers hit one at a time, each-opponent effects hit all three
  - commander damage: 21 from the commander alone ends one opponent, counted for each of the three separately
  - tutors: cast for their mana, fetching the one missing piece of the nearest combo, else the best damage card
Resilience (simulate_resilience) reruns the clock with a board wipe on turn 6 (survived if a protection spell is in hand,
reversed by reanimation), with spot removal taking the best creature 40% of turns, both together, and with the commander removed each
time it is cast, twice.
  - planeswalkers: cast, then one loyalty ability a turn (tokens, drain, damage, draw, an emblem), with their printed
    loyalty from Scryfall; they survive a creature wipe. Emblems stay for good and are read by emblems.py
  - spells that burn a player ("deals 3 damage to any target" goes to the face)
  - damage, tokens and draw from casting spells ("whenever you cast a noncreature / instant or sorcery spell") and from
    land drops (landfall)
  - a damage floor ("if a red source you control would deal less noncombat damage than ~'s power ... deals ~'s power"):
    Ojer Axonil, applied to every red ping, trigger and burn spell while it is on the battlefield
  - attack triggers (tokens, damage, drain, draw, self-mill), including "damage equal to" a graveyard or board count
  - your graveyard: spells cast, creatures that died and self-mill go there, for reanimation, counts that read it, and
    recasting from it (Muldrotha: one permanent of each type a turn, and a land)
  - creatures dying: death triggers (including a creature's own), decayed tokens, "you may sacrifice a Zombie. If you do,
    draw" at your end step, and sacrifice outlets, fed after combat only when the death pays more than the creature's
    attacks would, or finishes the opponent
  - creatures that grow with your graveyard, and playing a land and a spell from what was milled that turn (Coram)
  - two-faced cards that turn over by counters from big noncreature spells or by paying mana (the back face is fetched
    from Scryfall)
  - trigger doublers: "triggers an additional time" for creatures attacking (Isshin) or dying (Teysa Karlov), permanents
    entering, lands included (Yarok, Panharmonicon), and instant or sorcery casts
  - opponents drawing cards: their draw steps, extra draws (Nekusar, Howling Mine) and wheels, against anything that deals
    damage or takes life for each card (Nekusar, Underworld Dreams, Sheoldred). Without such a card in the deck, wheels
    are left as ordinary card draw
  - +1/+1 counters, kept apart from anthems: on enter, attack, cast (including "a black spell"), each-turn and
    creature-enters triggers, amass, proliferate (planeswalker loyalty too), counter and token doublers, and "whenever you
    put counters on" payoffs
  - mana and costs: a commander's own mana (Vivi's by its power, the Emperor's for noncreature spells only), cost reducers
    ("Goblin spells you cast cost {1} less", eminence from the command zone), K'rrik paying life for black mana, Phyrexian
    commander costs, and cast triggers on one kind of spell (Edgar's Vampires)
  - cheating cards into play from the top of the library (Jace, Polymorph effects) in place of a small creature or token,
    and The Borg Queen's assimilate (counted as a typical 3-power creature)
  - repeatable abilities that cost only mana and {T}: token makers, pingers, firebreathing, card draw -- spending the mana the
    plays leave over, and tapping a creature only when that is worth more than its attack
  - single commanders' rules: tokens equal to a spell's mana value (Ovika), copies of arriving Dragons (Miirym), creatures
    returning at the next end step (Avacyn), turning into a land or going back to hand on death (Ojer, The Scarab God),
    raising a creature card as a token (The Scarab God), picking up an Equipment and drawing per equipped attacker (Cloud),
    proliferating once per planeswalker type (Tam)
  - life, where something in the deck cares: lifelink, "you gain N life" on entering, triggers and each turn, gain and
    pay-life lands; "whenever you gain life" payoffs (Vito, Sanguine Bond, counters, Kwia's Lotus), Betor's end step, and
    damage on the opponents' own turns (upkeep pingers, their draws) for Valgavoth
  - more commanders: sacrificing on entering or attacking and turning over on the fourth death (Sephiroth), Heartwood tokens
    and the pump that counts artifacts (Aerid), discard-and-draw and drawing for life lost (Kefka), milling and casting on a
    Sphinx attack (The Ur-Sphinx, your own cards only), amassing when opponents cast and the Ring's discard-and-draw-four
    (Sauron), and "cascade, cascade" on big colorless spells (Zhulodok)
  - prepare cards: the spell a prepared creature offers, cast with spare mana, what prepares it again, and Codie copying it;
    Temple of Power turning back into Ojer
  - Treasure tokens (from spells, triggers, upkeeps and combat damage), kept until the mana is needed; cascade printed on a
    card and discover; and the Ring tempting you: the ring-bearer's draw-and-discard, the 3 life at four temptings, and
    "whenever the Ring tempts you" payoffs
  - prowess, exalted, mobilize, extort and storm; flashback and escape cast again from the graveyard; extra turns
    (as another untap, card and attack); the monarch's extra card; infect, toxic and poison counters (10 kills);
    investigate (Clues cracked with spare mana), connive and explore
  - damage on attacking (Raid Bombardment, Ingris), on becoming tapped (Hawkeye's Bow), creatures hitting a player with
    their own power (Terror of the Peaks, Pain for All as it lands, Hellhole Flailer to finish), and Whiplash's drain
  - damage reflected from your own creature (Pain for All): burn that may hit a creature is aimed there when that does
    more, damage that only hits creatures is used for it, and a sweeper like Blasphemous Act is cast when what comes
    back is 8 or more or finishes someone
  - boosts only for the creatures named (colorless, legendary, one color or type; "other" leaves the source out)
  - Sagas a chapter a turn, tokens that attack once and leave, and damage an opponent takes to remove a creature
    (Vexing Devil)
  - one-shot mana (Dark Ritual, Pyretic Ritual, Culling the Weak, Jeska's Will with the opponent assumed to hold four
    cards): spent when it lets something else be cast, or for the cast trigger. Mana that depends on the opponents'
    lands or artifacts (Mana Geyser, Dragon's Desire) or may only be spent on some spells isn't counted
What it ignores: abilities with other costs (discard, exile, removing counters), choices and targeting, and combos
that need a card the deck can't find on its own. A deck that wins in a way it can't read shows a slow or
missing clock -- the panel says so when most games never kill.
"""
from __future__ import annotations

import json
import os
import random
from collections import Counter
import copy
import functools
import re
import urllib.error
import urllib.request
from dataclasses import replace
from types import SimpleNamespace

from .brewlist_core import PROJECT_DIR, CardEntry, categorize, gameplay_data_in_index, normalize_name
from .deck_builder import _card_tag_index, _color_pips, real_tutor_labels
from .brewlist_core import budget_alt_data_in_index
from . import emblems
from .mana_sim import (_FETCH_LINE_RE, LIFE_PIPS_PER_SPELL, SEED, PainMana, RestrictedMana, UpgradedMana, Table, _classify, source_of, _opening_hand, castable_cost, is_artifact_card,  # noqa: F401 -- _opening_hand re-exported for tests
                       own_mana, _draw_info)

CARD_STATS_PATH = os.path.join(PROJECT_DIR, "data", "card_stats.json")

GAMES_DEFAULT = 2000
MAX_TURN = 12
TRACE = False  # coverage.py's play check: have _game also report the board it ended with
LIFE = 40
OPPONENTS = 3
COMMANDER_DAMAGE = 21
# Opponents block. Their creatures are not read from any deck: the player being attacked (the one with the fewest) has a few plain creatures by
# the middle of the game, they block the attackers that matter most, and they are replaced each turn. Set BREWLIST_BLOCKS=0 (or BLOCKS = False)
# for the older behaviour in which every attacker connects.
BLOCKS = os.environ.get("BREWLIST_BLOCKS", "1") != "0"
BLOCKERS_MAX = 4


def _blockers_at(turn: int) -> tuple[int, int, int]:
    """(ground blockers, blockers that can also stop flyers, their power and toughness) the player being attacked has on this turn."""
    # the opponent with the fewest is the one attacked: none before turn 4, one on 4, two on 6, three on 8, four from 10
    count = min(BLOCKERS_MAX, max(0, (turn - 2) // 2))
    return count - count // 3, count // 3, 2 + (turn - 1) // 4
VOLTRON_PIECES = 6   # Equipment and Auras in a deck before it is played as one that suits up its commander
WIPE_TURN = 6
SPOT_CHANCE = 0.4

# a creature that stays tapped untaps for a price: "Sacrifice another creature: Untap ~ ..." (Grimgrin), or Islands at upkeep (Leviathan)
_UNTAP_SAC_RE = re.compile(r"^sacrifice (?:another|a) creature: untap ~(?: and put (?:a|one|\d+) \+1/\+1 counters? on it)?\.?$")
_UNTAP_LANDS_RE = re.compile(r"^at the beginning of your upkeep, you may sacrifice (\w+) (\w+?)s?\. if you do, untap ~\.?$")
_ATTACK_LANDS_RE = re.compile(r"^~ can't attack unless you sacrifice (\w+) (\w+?)s?\.?$")
_ATTACK_COUNTER_RE = re.compile(r"^whenever ~ attacks, (?!if )[^.]*?(?:then )?put (?:a|one) \+1/\+1 counter on (?:~|it)\.?$")
_STAYS_TAPPED_RE = re.compile(r"^(?:this creature|~) doesn't untap during your untap step(?: if you control a reflection)?\.?(?: \(|$)")
_NUMBER_WORDS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
_COUNT = r"(a|an|one|two|three|four|five|six|seven|eight|\d+)"
_TOKEN_RE = re.compile(_COUNT + r" (?:tapped )?(?:and attacking )?(\d+)/(\d+) ([^.\n]*?)creature tokens?", re.I)
_DRAIN_RE = re.compile(r"each (?:opponent|player) loses (\d+) life|deals (\d+) damage to each (?:opponent|player)\b|deals (\d+) damage to each of your opponents", re.I)
_ANTHEM_RE = re.compile(r"creatures you control(?: with flying)? get \+(\d+)/\+(\d+)", re.I)
_TOKEN_ANTHEM_RE = re.compile(r"^creature tokens you control get \+(\d+)/\+(\d+)", re.I)  # Gideon's Memorial: only the tokens
_TRIBE_ANTHEM_RE = re.compile(r"(?:each )?other ([a-z]+?)s? you control gets? \+(\d+)/\+(\d+)", re.I)
_CHEAT_RE = re.compile(r"put (?:an? )?([a-z, ]+?) (?:creature )?cards? from your hand onto the battlefield tapped and attacking", re.I)
_KEYWORDS = {"flying", "first strike", "double strike", "haste", "trample", "vigilance", "menace", "lifelink", "deathtouch",
             "reach", "indestructible", "hexproof", "flash", "defender", "infect", "wither", "prowess", "skulk", "fear", "intimidate"}
_OPPONENT_TOKEN_RE = re.compile(r"(?:its|that|their) controller creates|(?:target|that) (?:player|opponent) creates|each (?:opponent|other player) creates|defending player creates|enchanted [a-z]+'s controller", re.I)
# keywords that matter once there is a board on the other side
_COMBAT_KEYWORDS = ("flying", "reach", "first strike", "double strike", "trample", "vigilance", "menace", "lifelink", "deathtouch",
                    "indestructible", "hexproof", "shroud", "defender", "prowess", "infect", "toxic", "exalted")
_TEAM_KEYWORDS_RE = re.compile(r"^(?:other )?creatures you control (?:get [+0-9/x]+ and )?have ([^.\"]+?)(?:\.|$)")
_ABILITY_WORD_RE = re.compile(r"^[a-z' -]{3,24} — ")
_EQUIP_RE = re.compile(r"^equip(?: [a-z ]+?)? ((?:\{[^}]+\})+)")
_EQUIP_BASE_RE = re.compile(r"equipped creature has base power and toughness (\d+)/(\d+)")
_EQUIP_BONUS_RE = re.compile(r"(?:equipped|enchanted) creature gets \+(\d+)/\+(\d+)")
_SCALING_RES = (
    re.compile(r"(?:each opponent|target opponent|target player) loses x life[^.]*?where x is ([^.]*)"),
    re.compile(r"(?:each opponent|target opponent) loses life equal to ([^.]*)"),
    re.compile(r"deals x damage to (?:each opponent|target opponent|target player|any target)[^.]*?where x is ([^.]*)"),
    re.compile(r"deals damage equal to ([^.]*?) to (?:each opponent|target opponent|target player|any target)"),
)
_COLOR_WORDS = {"white": "W", "blue": "U", "black": "B", "red": "R", "green": "G"}
# "creatures you control [get +1/+1 and] have haste" -- which creatures is read from the words in front (_which_creatures)
_TEAM_HAS_RE = re.compile(r"creatures you control (?:get [+0-9/x-]+ and )?(?:have|gain) ([^.\"]*)")
# a token that comes in attacking and doesn't stay (Kavaron Harrier)
_PASSING_RE = re.compile(r"\b(?:sacrifice|exile) (?:it|them|that token|those tokens|the tokens?)\b[^.]*\bat (?:the )?(?:end of combat|beginning of the next end step)")
# a creature that comes in tapped, and for how many untap steps it then stays that way: stun counters, or for good
_ENTERS_TAPPED_RE = re.compile(r"^(?:this creature|~) enters (?:the battlefield )?tapped(?: with (\w+) stun counters? on it| and doesn't untap during your untap step)?\.?(?: \(|$)")
_LEVEL_RE = re.compile(r"^(?:\{[^}]+\})+: level \d")
_PUNISHER_RE = re.compile(r"^when ~ enters, any opponent may have it deal (\d+) damage to them\. if a player does, sacrifice ~")
_COUNT_BITE_RE = re.compile(r"^whenever (?:~ or another|a) (\w+) you control enters, (?:it|~) deals x damage to (?:any target|target (?:player|opponent)), "
                            r"where x is the number of \1s you control")
_CHAPTER_RE = re.compile(r"^((?:[IVX]+)(?:, [IVX]+)*) \u2014 (.*)")
_ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6}
_HOARD_SAGA_RE = re.compile(r" ?Then if you control (\w+) or more Treasures, sacrifice (?:this Saga|it)\. If you do, (create [^.]*)\.", re.I)


def _which_creatures(before: str) -> tuple[tuple | None, bool]:
    """Which creatures "... creatures you control get/have" means, from the words in front of it: (None for all of
    them, or a filter; whether the card itself is left out). "Attacking" counts as all: they are when it matters."""
    before = re.sub(r"^.*\bgets? [+-]\d+/[+-]\d+(?: and)? ", "", before)
    words = [w for w in re.split(r'[.,:;"\u2014\u2022|]', before)[-1].split() if w not in ("all", "each", "and")]
    other = "other" in words
    words = [w for w in words if w not in ("other", "attacking")]
    if not words:
        return None, other
    word = words[0]
    if word in _COLOR_WORDS:
        return ("color", _COLOR_WORDS[word]), other
    if word.startswith("non") and word[3:].lstrip("-") in _COLOR_WORDS:
        return ("not_color", _COLOR_WORDS[word[3:].lstrip("-")]), other
    if word.startswith("non-"):
        return ("not_subtype", word[4:].capitalize()), other
    if word in ("colorless", "multicolored", "nontoken", "equipped", "commander", "legendary", "nonlegendary"):
        return (word,), other
    if word in ("untapped", "tapped", "blocking", "enchanted", "face-down", "land", "enchantment", "snow", "spacecraft"):
        return ("never",), other
    return ("subtype", frozenset(w.capitalize() for w in words)), other
_ADDITIONAL_COMBAT_RE = re.compile(r"additional combat phase")
_PING_RE = re.compile(r"^whenever a creature you control attacks, ~ deals (\d+) damage to (?:the player|defending player|that player)")
_ETB_PING_RE = re.compile(r"^whenever (?:a|another) (?:other )?(?:creature or artifact|creature|artifact) (?:you control )?enters(?: the battlefield)?(?: under your control)?, ~ (?:deals (\d+) damage to each opponent|causes each opponent to lose (\d+) life)")
_TUTOR_LABELS = {"tutor-to-hand", "tutor-card", "tutor-creature", "tutor-artifact", "tutor-mv", "tutor-to-top"}
_LOYALTY_RE = re.compile(r"^\[?([+\u2212\-]?\d+|[+\u2212\-]x)\]?: (.+)")
_TOKEN_DRAW_RE = re.compile(r"whenever one or more (?:creature )?tokens you control enter, (?:you may )?draw a card\.?$")
_ART_GROW_RE = re.compile(r"whenever (?:another|an) artifact you control enters, put a \+1/\+1 counter on (?:~|it|this creature)\.?$")
_DRAW_PER_RE = re.compile(r"\bdraw a card for each (?:other )?((?:multicolored |colorless )?[a-z]+) you control")
_DRAW_N_RE = re.compile(r"\bdraw (a|an|one|two|three|four|\d+) cards?")
# a planeswalker that charges itself: Ajani Resolute (life), Tezzeret, Cruel Captain (artifacts)
_LOYALTY_GAIN_RE = re.compile(r"^whenever (you gain life|an artifact you control enters), put a loyalty counter on ~\.")
_PUMP_ONE_RE = re.compile(r"^(?:untap target creature\. it|target creature(?: you control)?|up to one target creature(?: you control)?) gets? \+(\d+)/[+-]\d+(?: and gains? [a-z, ]+?)? until end of turn(?: and gains? [a-z, ]+)?(?:\.? if .*)?\.?$")
_PUMP_SELF_RE = re.compile(r"~ gets? \+(\d+)/[+-]\d+(?: and (?:gains?|has) [a-z, ]+?)? until end of turn")
_WIN_FEATURES = ("win the game", "loses the game", "infinite damage", "infinite lifeloss", "infinite combat")
_CAST_TRIGGER_RE = re.compile(r"^whenever you cast (?:or copy )?(a noncreature spell|an instant or sorcery spell|a spell|a (?:white|blue|black|red|green) spell|your second spell each turn|your first noncreature spell each turn"
                              r"|a spell that targets a creature you control|an equipment spell or a spell that targets a creature you control|a spell with mana value \d+ or greater|a creature spell(?=, [^.]*where x is (?:that spell's mana value|the amount of mana spent))), (.*)")
_NONCREATURE_MV_RE = re.compile(r"^whenever you cast a noncreature spell with mana value (\d+) or greater, ")  # Y'shtola
_MV_X_RE = re.compile(r"where x is (?:that spell's mana value|the amount of mana spent to cast that spell)")
_MV_COUNTERS_RE = re.compile(r"^put x \+1/\+1 counters on (~|target creature you control)")
_MV_SHARK_RE = re.compile(r"^create an? x/x ([a-z ]*?)creature token(?: with ([a-z, ]+?))?,")
_MV_AMASS_RE = re.compile(r"^amass ([a-z]+?)s? x,")
_MV_PUMP_RE = re.compile(r"^~ gets \+x/\+0 until end of turn")
_BIG_SPELL_RE = re.compile(r"^if at least (\w+) mana was spent to cast it, (.*)")
_TEAM_TEMP_RE = re.compile(r"(?:other )?creatures you control get \+(\d+)/\+\d+(?: and gain [a-z, ]+?)? until end of turn")
# Field of the Dead: "Whenever ~ or another land you control enters, if you control seven or more lands with different names, create a 2/2 black Zombie creature token"
_DISTINCT_LANDS_RE = re.compile(r"^whenever ~ or another land you control enters, if you control (\w+) or more lands with different names, (.*)")
_LANDFALL_RE = re.compile(r"^whenever a land (?:you control )?enters(?: the battlefield)?(?: under your control)?, (.*)")
_BURN_RE = re.compile(r"\bdeals (\d+) damage (?:to (?:any target|any other target|target (?:player|opponent))|divided as you choose among [^.]*?\btargets)")
_FLOOR_RE = re.compile(r"if a red source you control would deal an amount of noncombat damage less than ~'s power to an opponent")
_NOT_TOKEN_TYPES = {"white", "blue", "black", "red", "green", "colorless", "and", "legendary", "tapped"}
# "whenever a creature you control [with power 2 or less] attacks" (Raid Bombardment, Ingris Stingerquill, HYDRA Infiltration)
_ATTACKER_HIT_RE = re.compile(
    r"^whenever a creature you control(?: with power (\d+) or (less|greater))? attacks( alone)?, "
    r"(?:(?:that creature|it|~) deals (\d+) damage to (each opponent|the player|defending player|that player)"
    r"|(target opponent|defending player|each opponent) loses (\d+) life)")
# Hawkeye's Bow, and creatures with "whenever ~ becomes tapped": attacking taps them unless they have vigilance
_TAP_HIT_RE = re.compile(r"^whenever (?:equipped creature|~) becomes tapped, (?:it|~) deals (\d+) damage to (each opponent|target player|any target|target opponent)")
_TAP_PAID_HIT_RE = re.compile(r"whenever ~ becomes tapped, you may pay \{1\}[\s\S]*?~ deals (\d+) damage to target player")
# creatures biting a player with their own power: Terror of the Peaks, Warstorm Surge, Be'lakor; Pain for All as it lands
_ENTER_BITE_RE = re.compile(r"whenever (a|another) (?:other )?(creature|demon|dragon|elemental|goblin)(?: you control)? enters[^,]*, "
                            r"(?:it|~|this \w+) deals damage equal to (?:its|that creature's) power to (?:any target|target (?:player|opponent))")
_AURA_BITE_RE = re.compile(r"^when ~ enters, enchanted creature deals damage equal to its power to (?:any (?:other )?target|target (?:player|opponent))")
# damage to your own creature that comes back at the opponents (Pain for All), and the things of yours that can cause it
_REFLECT_RE = re.compile(r"^whenever (?:enchanted creature|~) is dealt damage, (?:it|~) deals that much damage to (each opponent|target opponent|any target|target player)")
_CREATURE_BURN_RE = re.compile(r"~ deals (\d+) damage to target creature(?: or planeswalker)?\.")
_SWEEP_RE = re.compile(r"(?:~|it) deals (\d+) damage to each (?:non-([a-z]+) )?creature( without flying)?(?: and planeswalker)?\.")
_FLING_RE = re.compile(r"^((?:\{[^}]+\})+), sacrifice ~: (?:it|~) deals damage equal to its power to (?:any target|target (?:player|opponent))")
_GEAR_DRAIN_RE = re.compile(r"^whenever ~ attacks, if [^,]*equipped, each opponent loses x life[^.]*where x is the number of equipment attached")
_PER_CREATURE_LESS = "~ costs {1} less to cast for each creature on the battlefield"
# one-shot mana: a whole line (or mode) of an instant or sorcery that just adds mana
_RITUAL_RE = re.compile(r"^(?:• )?add ((?:\{[wubrgc]\})+)\.$")
_HAND_RITUAL_RE = re.compile(r"^(?:• )?add \{([wubrg])\} for each card in target opponent's hand\.$")
RITUAL_OPPONENT_HAND = 4  # Jeska's Will: how many cards an opponent is assumed to be holding
_MILL_RE = re.compile(r"(?:^|, |\. |: |and |then |each player |you |you may )mills? (a|one|two|three|four|five|six|seven|\d+) cards?")
_POLYMORPH_RE = re.compile(r"(?:exile|put|destroy)s? [^.]*creature[^.]*\. [^\n]*?until (?:you|they) reveals? a (creature or planeswalker|creature) card[^\n]*onto the battlefield")
_MASS_POLYMORPH_RE = re.compile(r"exile all creatures you control[^\n]*until you reveal that many creature cards")
_RECAST_RE = re.compile(r"cast a permanent spell of each permanent type from your graveyard")
# whose deaths: "you control" your own; "an opponent controls" theirs; neither, anyone's (only a duel has the other side)
_DEATH_RE = re.compile(r"^whenever (~ or )?(?:a|an|another) (nontoken )?([a-z]+(?:(?:, (?:or )?| or )[a-z]+)*)( creatures?)?"
                       r"( you control| an opponent controls| your opponents control| you don't control)?"
                       r"(?: with (a \+1/\+1 counter on it|flash or haste))? dies([^,]*), (.*)")
# "when ~ dies, if its power was 3 or greater, ..." and "...it deals damage equal to its power to any target" (Infernal Phantom)
_POWER_WAS_RE = re.compile(r"^if its power was (\d+) or greater, (.*)")
_HIT_POWER_RE = re.compile(r"\b(?:it )?deals damage equal to its power to (?:any target|target (?:player|opponent))")
_PACT_RE = re.compile(r"^each (?:opponent|other player) sacrifices a creature(?: of their choice)?\.$")  # Grave Pact
_THAT_PLAYER_LOSES_RE = re.compile(r"^that player loses (\d+) life\.$")  # Massacre Wurm: whose creature it was
# "when ~ dies, create X 1/1 white Vampire tokens with lifelink, where X is ~'s power" (Elenda), "an X/X Hydra token, where X is the number of +1/+1 counters on ~"
# (Grakmaw), "a 1/1 Thopter token with flying for each +1/+1 counter on ~" (Hangarback Walker), "where X is the number of creature cards in your graveyard" (Hallowed Spiritkeeper)
_DEATH_SCALED_RE = re.compile(r"^create (?:(?P<n>x|an?|\d+) )?(?P<pt>x/x|\d+/\d+) (?P<kind>[^.,]*?)creature tokens?(?: with (?P<kw>[a-z, ]+?))?"
                              r"(?:,? (?:where x is|for each) (?P<what>the number of \+1/\+1 counters on ~|\+1/\+1 counter on ~|~'s power|its power|the number of creature cards in your graveyard))\.?$")
_OWN_DEATH_RE = re.compile(r"^when(?:ever)? ~ (?:dies|leaves the battlefield|is put into a graveyard from the battlefield)(?: or is (?:put into exile|exiled)[^,]*)?, (.*)")
# a repeatable sacrifice outlet: "Sacrifice a creature: ...", "{1}{B}, Sacrifice a creature: ...", "Pay 1 life, Sacrifice another creature: ..."
_OUTLET_COST_RE = re.compile(r"sacrifice (?:an?|another) (?:artifact or |enchantment or )?([a-z]+)(?: or [a-z]+)?$")
OUTLET_ATTACKS = 3  # attacks a creature is assumed to still have in it when deciding whether to sacrifice it
_NOT_VICTIMS = {"land", "artifact", "enchantment", "planeswalker", "treasure", "food", "clue", "blood", "token", "plains", "island",
                "swamp", "mountain", "forest"}  # an outlet that eats these never takes a creature
_SACRIFICE_RE = re.compile(r"you may sacrifice an? ([a-z]+)\. if you do, (.*)")
_COUNTER_FLIP_RE = re.compile(r"whenever you cast a noncreature spell, if at least (\w+) mana was spent to cast it, put a \+1/\+1 counter on ~\. "
                              r"then if it has (\w+) or more \+1/\+1 counters on it, transform")
_MANA_FLIP_RE = re.compile(r"^((?:\{[^}]+\})+): .*\btransform ~")
_GRAVE_GREATEST_RE = re.compile(r"~ gets \+x/\+(?:0|x), where x is the greatest power among creature cards in (?:all graveyards|your graveyard)")
_NUMBER_WORD_N = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8}
_BOOST_CDA_RE = re.compile(r"^~'s power(?P<both> and toughness are each| is) equal to the number of (.+?)\.?$")  # Crusader of Odric, Pack Rat, Bronze Guardian
_BOOST_EACH_RE = re.compile(r"^~ gets ([+-]\d+)/([+-]\d+) for each (.+?)\.?$")
_BOOST_WHEN_RE = re.compile(r"^as long as (.+?), ~ gets (?:an additional )?([+-]\d+)/([+-]\d+)(?: and (?:has|is|can't) [a-z' ]+)?\.?$")
_BOOST_TAIL_RE = re.compile(r"^~ gets ([+-]\d+)/([+-]\d+)(?: and (?:has|is) [a-z ]+?)? as long as (.+?)\.?$")
_BOOST_TERM_RE = re.compile(r"^(other )?((?:basic |snow |legendary |nonbasic )*)([a-z]+(?: (?:or|and) [a-z]+)?)( cards?)?( in (?:your|all) graveyards?)?$")
_BOOST_NOT_A_THING = {"opponent", "player", "spell", "counter", "color", "colors", "card", "cards", "turn", "life", "mana", "creatures"}


def _boost_term(text: str) -> dict | None:
    """One thing to count in "for each ..." or "as long as you control ...": {words, other, basic, snow, legend, yard}."""
    text = re.sub(r" you control$", "", text.strip())
    if re.fullmatch(r"card types among cards in (?:your|all) graveyards?", text):  # Tarmogoyf, Barrowgoyf
        return {"words": ["__types__"], "other": False, "basic": False, "snow": False, "legend": False, "yard": True}
    if text in ("aura and equipment attached to it", "equipment attached to it"):
        return {"words": ["attached"], "other": False, "basic": False, "snow": False, "legend": False, "yard": False}
    match = _BOOST_TERM_RE.match(text)
    if not match:
        return None
    other, adjectives, noun, _, yard = match.groups()
    words = []
    for word in re.split(r" or | and ", noun):
        word = word[:-3] + "f" if word.endswith("ves") else word.rstrip("s") if word.endswith("s") and not word.endswith("ss") else word
        words.append(word)
    if not words or set(words) & _BOOST_NOT_A_THING or "nonbasic" in adjectives:
        return None
    return {"words": words, "other": bool(other), "basic": "basic" in adjectives, "snow": "snow" in adjectives,
            "legend": "legendary" in adjectives, "yard": bool(yard)}


def _boost_condition(text: str) -> dict | None:
    """The "as long as ..." part: a count of what you control, your life total, or the spells cast this turn."""
    life = re.match(r"you have (\d+) or more life$", text)
    if life:
        return {"kind": "life", "n": int(life.group(1))}
    spells = re.match(r"you've cast (\w+) or more spells this turn$", text)
    if spells and spells.group(1) in _NUMBER_WORD_N:
        return {"kind": "spells", "n": _NUMBER_WORD_N[spells.group(1)]}
    if text == "you control a creature with a counter on it":
        return {"kind": "counter"}
    pile = re.match(r"there are (\w+) or more cards in your graveyard$", text)  # Threshold: seven cards of any kind
    if pile and pile.group(1) in _NUMBER_WORD_N:
        return {"kind": "yard", "n": _NUMBER_WORD_N[pile.group(1)]}
    cards = re.match(r"there are (\w+) or more ([a-z/ ]+?) cards? in your graveyard$", text)  # Killmonger, Undercover Skrull, Ghitu Lavarunner
    if cards and cards.group(1) in _NUMBER_WORD_N:
        term = _boost_term(cards.group(2).replace("and/or", "or") + " card in your graveyard")
        if term:
            return {"kind": "count", "n": _NUMBER_WORD_N[cards.group(1)], "term": term}
    count = re.match(r"you control (a|an|\w+) (?:or more )?(.+)$", text)
    if count and count.group(1) in _NUMBER_WORD_N:
        n = _NUMBER_WORD_N[count.group(1)]
        term = _boost_term(count.group(2))
        if term:
            return {"kind": "count", "n": n, "term": term}
    return None


# "Whenever ~ attacks, it gets +1/+1 until end of turn for each other creature you control" / "..., where X is the number of legendary creatures you control" /
# "Whenever ~ attacks while you control a creature with power 4 or greater, ~ gets +2/+2 until end of turn": its size while it swings
_ATTACK_BOOST_RE = re.compile(r"^whenever ~ attacks(?: while you control a creature with power (\d+) or greater)?, (?:it|~) gets ([+-]\d+|\+x)/([+-]\d+|\+x)(?: and gains? [a-z, ]+?)? until end of turn"
                              r"(?: and gains? [a-z, ]+?)?(?:,? where x is the number of (.+?)| for each (.+?))?\.?$")


_SWARM_BOOST_RE = re.compile(r"^whenever you attack with (\w+) or more creatures, ~ gets \+(\d+)/\+(\d+) until end of turn\.?$")  # Seasoned Consultant


def _attack_boosts(lines: list[str]) -> list[dict]:
    rules = []
    for line in lines:
        swarm = _SWARM_BOOST_RE.match(line)
        if swarm and swarm.group(1) in _NUMBER_WORD_N:
            rules.append({"a": int(swarm.group(2)), "b": int(swarm.group(3)), "cond": {"kind": "swarm", "n": _NUMBER_WORD_N[swarm.group(1)]}, "attack": True})
            continue
        if re.match(r"^whenever ~ attacks, (?:it|~) gets \+x/\+0 until end of turn, where x is the greatest power among creatures you control\.?$", line):
            rules.append({"a": 1, "b": 0, "cond": {"kind": "greatest"}, "attack": True})  # Orcish Siegemaster
            continue
        found = _ATTACK_BOOST_RE.match(line)
        if not found:
            continue
        floor, a, b, where, each = found.groups()
        count = where or each
        if count:
            term = _boost_term(count)
            if term:
                rules.append({"a": 1 if "x" in a else int(a), "b": 1 if "x" in b else int(b), "each": [term], "attack": True})
        elif "x" not in a + b:
            rules.append({"a": int(a), "b": int(b), "cond": {"kind": "big", "n": int(floor)} if floor else {"kind": "always"}, "attack": True})
    return rules


def _self_boosts(lines: list[str]) -> list[dict]:
    """"~ gets +1/+0 for each Mountain you control" and "as long as you control seven or more lands, ~ gets +2/+2":
    the creature's own size, re-read from the table each time it is asked for."""
    rules = []
    for line in lines:
        line = re.sub(r"^(?:threshold|delirium|metalcraft|hellbent|ferocious|formidable|descend \d+) \u2014 ", "", line)  # an ability word names the condition
        if re.match(r"^as long as your life total is greater than your starting life total, ~ gets \+1/\+1 and has menace\. ~ gets an additional \+5/\+5 as long as your life total is at least 10 greater than your starting life total\.?$", line):  # Elenda, Saint of Dusk
            rules.append({"a": 1, "b": 1, "cond": {"kind": "life", "n": 1}})
            rules.append({"a": 5, "b": 5, "cond": {"kind": "life", "n": 10}})
            continue
        if re.match(r"^~ gets \+2/\+0 for each graveyard with seven or more cards in it\.?$", line):  # Master's Councillors: only yours is ever that full
            rules.append({"a": 2, "b": 0, "cond": {"kind": "yard", "n": 7}})
            continue
        if re.match(r"^~ gets \+x/\+0, where x is the greatest mana value among other artifacts you control\.?$", line):  # Emissary Escort
            rules.append({"a": 1, "b": 0, "cond": {"kind": "artifact_mv"}})
            continue
        if _GRAVE_COUNT_RE.match(line):
            continue  # "+1/+1 for each creature card in your graveyard" is the profile's self_scaling: counting it here too would double it (Jarad)
        line = line.replace(" and its toughness is equal to that number plus 1", " and toughness are each")  # Tarmogoyf's wording
        both_sizes = " and toughness are each" in line
        line = line.replace(" and toughness are each", "") if both_sizes and "power is equal to" in line else line
        cda = _BOOST_CDA_RE.match(line)
        if cda:
            term = _boost_term(cda.group(2))
            if term and (term["words"] != ["land"] or term["yard"]):  # the lands count has its own key (cda "lands")
                rules.append({"a": 1, "b": 1 if ("toughness" in cda.group("both") or both_sizes) else 0, "each": [term]})
            continue
        each = _BOOST_EACH_RE.match(line)
        if each:
            terms = [_boost_term(part) for part in re.split(r" and each ", each.group(3))]
            if terms and all(terms):
                rules.append({"a": int(each.group(1)), "b": int(each.group(2)), "each": terms})
            continue
        when = _BOOST_WHEN_RE.match(line)
        tail = _BOOST_TAIL_RE.match(line)
        if when or tail:
            cond = _boost_condition((when.group(1) if when else tail.group(3)))
            if cond:
                a, b = (when.group(2), when.group(3)) if when else (tail.group(1), tail.group(2))
                rules.append({"a": int(a), "b": int(b), "cond": cond})
    return rules


_DRAW_TRIGGER_RE = re.compile(r"^(?:[a-z' ]+ \u2014 )?whenever (?:you draw|a player draws(?= their second)) (a card|(?:your|their) second card each turn), (.*)")  # Clinquant Skymage, Psychosis Crawler, Sheoldred
_COMBAT_PUMP_RE = re.compile(r"^at the beginning of combat on your turn, (another )?(?:up to (one|two) )?target creatures? you control (?:each )?gets? "
                             r"\+(\d+|x)/\+(\d+|x)(?: and gains? [a-z, ]+?)? until end of turn(?:, where x is ~'s power)?\.?$")
_COMBAT_COUNTERS_RE = re.compile(r"^at the beginning of combat on your turn, put x \+1/\+1 counters on another target creature you control, where x is ~'s power\.(?P<haste> that creature gains haste until end of turn\.)?$")
_GRAVE_COUNT_RE = re.compile(r"~ gets \+1/\+[01] for each creature card in (?:all graveyards|your graveyard)")
_CAST_MILLED_RE = re.compile(r"play a land and cast a spell from among cards in graveyards that were put there from libraries this turn")
# Panharmonicon, Yarok, Isshin, Teysa Karlov: "If a ... causes a triggered ability ... to trigger, ... an additional time"
_DOUBLE_RE = re.compile(r"^if (?:a|an|one or more) (permanent|creature|artifact|artifact or creature|creature or artifact)s?(?: you control)? "
                        r"(attacking|dying|entering)\b.*?causes .*?triggered abilit.*additional time")
# Elesh Norn, Mother of Machines (opponents' permanents) and Torpor Orb (creatures, for everyone): entering causes no triggers
_STIFLE_RE = re.compile(r"^(permanents|creatures)(?: entering(?: the battlefield)?)? don't cause (?:abilities of permanents your opponents control|abilities) to trigger\.?$")
_CAST_DOUBLE_RE = re.compile(r"^if you casting or copying an instant or sorcery spell causes .*additional time")
# Nekusar, Underworld Dreams, Sheoldred: damage or life loss for each card an opponent draws
_DRAW_PUNISH_RE = re.compile(r"(?:^|\band )whenever (?:an opponent|a player) draws a card(?P<extra> except the first one they draw in each of their draw steps)?, "
                             r".*?(?:deals? (\d+) damage to (?:that player|them|any target)|(?:they|that player) loses? (\d+) life)")
_THEIR_DRAW_STEP_RE = re.compile(r"^at the beginning of each opponent's draw step, you draw (a|one|two) cards?\.?$")  # The Theorist, Jace Beleren
_EXTRA_DRAW_RE = re.compile(r"^at the beginning of each (?:player's|opponent's) draw step, (?:if [^,]*, )?that player draws (an|one|two|three|\d+) additional cards?")
# wheels and group draw: "each player discards their hand, then draws seven cards", "each player draws a card"
_GROUP_DRAW_RE = re.compile(r"\beach (?:player|opponent) (?:(?P<lose>discards (?:their|his or her) hand|shuffles [^.]*?),? then )?"
                            r"draws (?P<n>a|one|two|three|four|five|six|seven|\d+|that many|cards equal to [^.]*?) ?(?:cards?)?(?=[.,]|$| and| for)")
WHEEL_HAND = 5  # cards "that many" or "the greatest number discarded" is assumed to come to
# +1/+1 counters, proliferate and amass (counters stay on the creature; an anthem leaves with its source)
_N = r"(a|an|one|two|three|four|five|six|seven|\d+)"
_COUNTER_SELF_RE = re.compile(r"\bputs? " + _N + r" (?:additional )?\+1/\+1 counters? on (?:~|him|her)(?![a-z])")
_COUNTER_EACH_RE = re.compile(r"\bput " + _N + r" \+1/\+1 counters? on each (other )?([a-z]+)(?: creature)?(?: token)? you control")
_COUNTER_TARGET_RE = re.compile(r"\b(?:put " + _N + r" \+1/\+1 counters? on (?:each of )?(?:up to (?:one|two|three) )?(?:other )?(?:another )?"
                                r"target (?:other )?(?:attacking )?(?:[a-z]+ )?creature(?! an opponent| you don't)"
                                r"|put " + _N + r" \+1/\+1 counters? on (?:another )?target (?!land|artifact|permanent|planeswalker|creature|player|opponent|spell)[a-z]+ you control"
                                r"|put " + _N + r" \+1/\+1 counters? on enchanted creature"
                                r"|distribute " + _N + r" \+1/\+1 counters among (?:one|up to \w+)(?:, \w+,)?(?: or \w+)? target creatures you control)")
_PROLIFERATE_RE = re.compile(r"(?<![a-z])proliferate(?P<twice> twice)?(?! x)(?![a-z])")
_AMASS_RE = re.compile(r"\bamass (?:([a-z]+) )?(\d+|one|two|three|four|five)\b")
# conditions on an activated ability that a goldfish can't check: leave the whole ability alone
_HAS_WHILE_RE = re.compile(r'^as long as you control [^,]*, ~ has "')
_UNMET_RE = re.compile(r"activate only if|\bif (?:you discarded|it's|you win|that card|you control)")
# Ball Lightning is sacrificed at the end step, Fleeting Effigy goes back to hand
_FLEETING_RE = re.compile(r"^at the beginning of (?:the|your) end step, (sacrifice|return) (?:~|this creature)(?: to its owner's hand)?\.")
_ENTERS_SHRUNK_RE = re.compile(r"^(?:~|this creature) enters(?: the battlefield)? with " + _N + r" -1/-1 counters? on it")
# "~ enters with a +1/+1 counter on it for each color of mana spent to cast it" (Converge) / "... for each other creature and/or artifact you control": counted as it arrives
_ENTERS_SCALED_RE = re.compile(r"^(?:converge \u2014 )?~ enters(?: the battlefield)? with " + _N + r" \+1/\+1 counters? on (?:it|him|her) for each (color of mana spent to cast it|other [^.]+? you control)\.?$")
_ENTERS_COUNTERS_RE = re.compile(r"^~ enters(?: the battlefield)? with " + _N + r" (?:additional )?\+1/\+1 counters? on (?:it|him|her)")
# Doubling Season, Hardened Scales, Vorinclex / Anointed Procession, Parallel Lives
_COUNTER_BOOST_RE = re.compile(r"^if (?:an effect would put |you would put )?one or more (?:\+1/\+1 )?counters(?: would be put)? on [^.]*?"
                               r"(that many plus one|twice that many)")
_TOKEN_BOOST_RE = re.compile(r"^if (?:an effect would create |you would create )?one or more (?:[a-z]+ )?tokens(?: would be created)?[^.]*?twice that many")
_ON_COUNTERS_RE = re.compile(r"^whenever (?:you put )?one or more (?:\+1/\+1 )?counters (?:on|are put on) (?:a|an) ([a-z, ]+?) you control[^,]*, (.*)")
_ENTERS_PUT_RE = re.compile(r"^whenever (?:a|another) (?:other )?creature (?:you control )?enters(?: the battlefield)?(?: under your control)?, "
                            r"(put [^.]*\+1/\+1 counters?[^.]*)")
# cost reducers ("Goblin spells you cast cost {1} less", the Ur-Sphinx from the command zone), paying life for mana
# (K'rrik), and cast triggers on one kind of spell (Edgar's Vampires)
_DISCOUNT_RE = re.compile(r"^(?:as long as ~ is (?:in the command zone|on the battlefield)[^,]*, )?(other )?([a-z, ]*?) ?spells(?: you cast)? "
                          r"cost \{(\d+)\} less(?: to cast)?\.?$")
_LIFE_PIPS_RE = re.compile(r"^for each \{([wubrg])\} in a cost, you may pay 2 life")
_KIND_CAST_RE = re.compile(r"^whenever you cast (?:a|an|another) ((?!kicked\b|nonland\b)[a-z]+(?:, (?:or )?[a-z]+)*(?: or [a-z]+)?) spell, (if ~ is in the command zone or on the battlefield, )?(.*)")
CITADEL_LIFE = 20  # life Bolas's Citadel is paid over a game for the cards it plays off the top
NECRO_LIFE = 30  # life Necropotence is paid over a game before it settles for a card a turn
LIFE_PIPS_BUDGET = 20  # life you are assumed willing to pay for mana over a game, besides casting K'rrik
# a commander's own rules, each a single known wording
_MV_TOKENS_RE = re.compile(r"^create x (\d+)/(\d+) ([^.]*?)creature tokens, where x is the mana value of that spell(?P<haste>\. they gain haste)?")
# cards that go straight back: "draw a card, then discard a card", "discard a card. If you do, draw a card"
_LOOT_AWAY_RE = re.compile(r"draws? (?:a|one|two|three|four) cards?(?:, then|\.\s*then|\.\s*if you do,) discards? (?P<a>a|one|two|three) cards?"
                           r"|discards? (?P<b>a|one|two) cards?(?:\. then|, then|\. if you do,) (?:you )?draws? ")
_IMPULSE_RE = re.compile(r"exile the top card of your library\. (?:until [^,]*, )?you may (?:play|cast) (?:it|that card)")
_DIES_TO_LAND_RE = re.compile(r"^when ~ dies, return (?:it|~) to the battlefield tapped and transformed")
_DIES_TO_HAND_RE = re.compile(r"^when ~ dies, return it to its owner's hand")
# a creature that comes back by itself when it dies: "when ~ dies, [if it had no counters on it,] return it to the battlefield [tapped] ... [with a +1/+1 counter]"
_OWN_RETURN_RE = re.compile(r"^when ~ dies, (?:if it had no counters on it, )?return (?:it|her|him) to the battlefield(?P<tapped> tapped)?"
                            r"(?: under (?:its|her|his) owner's control)?(?: with (?P<c>a \+1/\+1|two stun) counters? on (?:it|her|him))?")
_NINE_LIVES_RE = re.compile(r"^when ~ dies, if it had a revival counter on it, return it to the battlefield with one fewer revival counter on it at the beginning of the next end step")
_RETURNS_DEAD_RE = re.compile(r"^whenever ~ or another nontoken creature you control dies, return that card to the battlefield")
_COPY_ENTERS_RE = re.compile(r"^whenever another nontoken ([a-z]+) you control enters, create a token that's a copy of it")
_ATTACH_ENTER_RE = re.compile(r"^when ~ enters, attach (?:up to one )?(?:target )?equipment you control to it")
_EQUIPPED_DRAW_RE = re.compile(r"draw a card for each equipped attacking creature you control")
_POWER_TREASURE_RE = re.compile(r"if ~ has power (\d+) or greater, create (a|one|two|three) treasure tokens?")
_WALKER_PROLIFERATE_RE = re.compile(r"proliferate x times, where x is the number of planeswalker types")
_RAISE_RE = re.compile(r"^exile target creature card from a graveyard\. create a token that's a copy of it, except it's a (\d+)/\d+ [a-z]+ ([a-z]+)")
# life: gaining it, losing it, and losing it on the opponents' turns
_CREATURE_GAIN_RE = re.compile(r"^whenever (?:~ or )?(?:a|an|another) (?:other )?creature(?: or (?:artifact|planeswalker))?(?: you control)? enters[^,]*, (?:you may )?(?:you )?gain (\d+) life")
_ON_GAIN_RE = re.compile(r"^whenever you gain life(?: for the first time (?:each|during each of your) turns?)?, (.*)")
_LOTUS_RE = re.compile(r"create a [^.]*token named lotus")
_END_STEP_LIFE_RE = re.compile(r"^at the beginning of your end step, put a number of \+1/\+1 counters on up to one other target creature you control "
                               r"equal to the amount of life you gained this turn\. return up to one target creature card with mana value less than or equal to the amount of life you lost this turn from your graveyard to the battlefield\.?$")
_OPP_UPKEEP_RE = re.compile(r"^at the beginning of each (?:opponent's|player's|other player's) upkeep, (?:~ deals (\d+) damage to that player|that player loses (\d+) life)\.")
_OPP_LOST_RE = re.compile(r"^whenever an opponent loses life for the first time during each of their turns, (.*)")
LOTUS_MANA = 3
_ENTER_OR_ATTACK_SAC_RE = re.compile(r"^whenever ~ enters or attacks, you may sacrifice another creature\. if you do, draw a card")
_ATTACK_SAC_ALL_RE = re.compile(r"^whenever ~ attacks, you may sacrifice any number of other creatures\. if you do, draw that many cards")
_DEATHS_FLIP_RE = re.compile(r"if this is the (fourth|third) time this ability has resolved this turn, transform ~")
_ENTERS_OR_DIES_RE = re.compile(r"^when ~ enters or dies, (.*)")
_PUMP_PER_ARTIFACT_RE = re.compile(r"~ gets \+x/\+0 until end of turn, where x is the number of artifacts you control")
_RUMMAGE_ALL_RE = re.compile(r"^whenever ~ enters or attacks, each player discards a card\. then you draw a card for each card type among cards discarded this way")
_DRAW_ON_LOSS_RE = re.compile(r"^whenever an opponent loses life during your turn, you draw that many cards")
_TRIBE_CAST_MILLED_RE = re.compile(r"^whenever one or more ([a-z]+?)(?:es|s) you control attack, each player mills that many cards\. for each player, you may cast")
_OPP_CAST_RE = re.compile(r"^whenever an opponent casts a spell, (amass .*)")
_ARMY_TEMPTS_RE = re.compile(r"^whenever an army you control deals combat damage to a player, the ring tempts you")
_TEMPT_WHEEL_RE = re.compile(r"^whenever the ring tempts you, you may discard your hand\. if you do, draw (four) cards")
_CASCADE_RE = re.compile(r'^colorless spells you cast from your hand with mana value (\d+) or greater have "cascade, cascade')
KEFKA_DRAWS = 2  # card types among four random discards, one of them ours
_COPY_PREPARED_RE = re.compile(r"^whenever you cast a prepared spell, copy it")
_PREPARE_WHEN = (("enters", re.compile(r"enters prepared")),
                 ("upkeep", re.compile(r"at the beginning of your upkeep, if ~ isn't prepared, it becomes prepared")),
                 ("landfall", re.compile(r"whenever a land you control enters, ~ becomes prepared")),
                 ("life", re.compile(r"if you gained \d+ or more life this turn, ~ becomes prepared")),
                 ("deaths", re.compile(r"at the beginning of your end step, if two or more creatures died this turn, ~ becomes prepared")),
                 ("deaths3", re.compile(r"at the beginning of each end step, if three or more creatures died this turn, ~ becomes prepared")))
_THEY_DRAW_RE = re.compile(r"(?:^|\. |, |then )(?:you |target player )?draws? (a|one|two|three|four|five) (?:additional )?cards?")
_TEMPLE_BACK_RE = re.compile(r"\{2\}\{r\}, \{t\}: transform (?:~|this land)\. activate only if red sources you controlled dealt (\d+) or more noncombat damage")
# mechanics any card may have
# Eldrazi Spawn: a 0/1 that is given up for one colorless mana
_SPAWN_RE = re.compile(r"\bcreates? (a|an|one|two|three|four|five|\d+) (?:0/1 )?(?:colorless )?eldrazi spawn", re.I)
# Morbid Opportunist: one trigger for however many die, and only one each turn
_MANY_DIE_RE = re.compile(r"^whenever one or more (other )?creatures( you control| your opponents control)? die, (.*?)( this ability triggers only once each turn\.?)?$")
# Skullclamp: what the creature wearing it does when it dies
_WEARER_DIES_RE = re.compile(r"^whenever equipped creature dies, (.*)")
_SHRINKS_RE = re.compile(r"equipped creature gets \+\d+/-(\d+)")
_NUM_W = {"a": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7}
_DIG_RE = re.compile(r"(?:look at the top (\w+) cards? of your library\. you may reveal (?:a|an) ([a-z' ]+?) card from among them and put (?:it|that card) into your hand"
                     r"|mill (\w+) cards?\. (?:you may )?put (?:a|an|up to one) ([a-z' ]+?) cards? (?:from among (?:them|the milled cards|those cards)|milled this way) into your hand)")
_TUTOR_HAND_RE = re.compile(r"search your library for (?:a|an) (?!basic |land |snow )(?:([a-z' ]+?) )?card(?: with mana value (\d+)(?: or (greater|less))?)?, (?:reveal (?:it|that card), )?(?:and )?put (?:it|that card) into your hand")
# basic lands to the hand (Sultai Monument, Seek the Horizon, Yavimaya Elder): a land drop or two a turn ahead
_REVEAL_TOP_RE = re.compile(r"reveal the top card of your library\. if it's a land card, put it onto the battlefield\. otherwise, put that card into your hand\.?")  # Coiling Oracle
_LAND_HAND_RE = re.compile(r"search your library for (?:up to (one|two|three) |an? )(?:basic )?(?:land|plains|island|swamp|mountain|forest)(?:(?:, | or |, or )(?:plains|island|swamp|mountain|forest))* cards?, "
                           r"(?:reveal (?:it|them|that card), )?put (?:it|them|that card) into your hand")
_LAND_FETCH_RE = re.compile(r"search your library for (?:a|an) (basic )?(?:land|plains|island|swamp|mountain|forest) card(?: or [^,]*)?, (?:reveal it, )?put (?:it|that card) onto the battlefield( tapped)?")
_JUNK_RE = re.compile(r"\bcreates? (a|an|one|two|three|four|five) (?:tapped )?(?:food|blood|lander|shard|vibranium|gold|map) tokens?")
_TREASURE_RE = re.compile(r"(?<!they )(?<!player )(?<!opponent )(?<!controller )\bcreates? (a|an|one|two|three|four|five|\d+) (?:tapped )?treasure tokens?")
_TEMPT_RE = re.compile(r"(?<!when )(?<!whenever )the ring tempts you")
_ON_TEMPT_RE = re.compile(r"^whenever the ring tempts you, (.*)")
_DISCOVER_RE = re.compile(r"(?<!whenever you )\bdiscover (\d+)\b")
_CONNECT_TREASURE_RE = re.compile(r"^whenever (?:~|one or more creatures you control) deals? combat damage to (?:a player|an opponent)(?: or planeswalker)?, "
                                  r"(?:you )?create (a|an|one|two|three) treasure tokens?")
RING_LIFE = 3  # what each opponent loses when a four-times-tempted ring-bearer connects
RECRUIT_TOKEN = [1, 1, ["Human", "Soldier"], False, 1, []]
# Call of the Ring: a card for 2 life each time you choose a Ring-bearer, which takes a creature
_RING_DRAW_RE = re.compile(r"^whenever you choose a creature as your ring-bearer, you may pay (\d+) life\. if you do, draw a card")
# a creature that draws when it connects (Gateway Sneak; Illvoi Infiltrator), with a discard after it if it loots
_TARGET_PUMP_RE = re.compile(r"^(?:until end of turn, )?(?:when ~ enters, )?(?:untap target creature you control\. it gets?|(?:another )?target creature(?: you control)? gets?|another target (?!creature)[a-z]+ you control gets?|up to (two|three) target creatures(?: you control)? each gets?) "
                             r"\+(\d+)/\+\d+(?: and gains? [a-z, ]+?)?(?: and (?:gains? )?\"[^\"]*\")?(?:, gains? [a-z]+, and becomes [^.]*)?(?: until end of turn)?(?: and must be blocked this turn if able)?"
                             r"(?:\.? (?:untap it|it must be blocked this turn if able|when it dies this turn, [^.]*|put a flying counter on it|scry \d|if it's a dwarf, you may attach an equipment you control to it))*\.?$")  # Gladiolus Amicitia, Rampart Hunter, Karfell Kennel-Master
_ON_SELF_COUNTERS_RE = re.compile(r"^whenever one or more \+1/\+1 counters are put on ~, (?:you may )?(.*)")  # Basking Broodscale
_FILL_HAND_RE = re.compile(r"if you have fewer than (\w+) cards in hand, draw cards equal to the difference")  # Kozilek, the Great Distortion
_SELF_CAST_RE = re.compile(r"^when you cast ~, (.*)")
_HALVE_RE = re.compile(r"\b(?:they|that player|target opponent) loses? half (?:their|his or her) life, rounded (?:up|down)")  # Unstoppable Slasher
_D20_TREASURE_RE = re.compile(r"^roll a d20\. you create a number of treasure tokens equal to the result")  # Ancient Copper Dragon: 10.5 on average
_REGROW_HIT_RE = re.compile(r"\breturn (?:up to one )?(?:another )?(?:target |an? (?=creature or land card))(creature or land|artifact or enchantment|land|creature|artifact|enchantment|permanent|nonland permanent|instant or sorcery)? ?card(?: with mana value (\d+) or less)? from your graveyard to your hand")
_SELF_HIT_RE = re.compile(r"^whenever ~ deals combat damage to (?:a player|an opponent), (.*)")
# "Whenever a creature you control [with a counter on it] deals combat damage to a player, you may draw a card" (Bident of Thassa, Phlox): a card for each one that connects;
# "whenever one or more creatures you control with +1/+1 counters on them deal combat damage to a player, draw a card" (Haliya): one card
_TEAM_HIT_DRAW_RE = re.compile(r"^whenever (?:(a) creature|one or more creatures) you control(?: (with a counter on it|with \+1/\+1 counters on them))? deals? combat damage to a player, (?:you may )?draw a card\.?$")
_TEAM_HITS_RE = re.compile(r"^whenever (?:(a|another) |one or more )(nontoken )?([a-z]+(?: or [a-z]+)*)(?: creatures?)? you control(?: with (deathtouch|flying|trample|menace|haste|lifelink|first strike))? "
                           r"(attacks?|deals? (?:combat )?damage to (?:a player|an opponent|that player))(?: a player| an opponent)?, (?:you may )?(.*)")


def _types_in(words: str) -> frozenset | None:
    """"Ninja or Rogue" / "Heroes" / "creature" as the subtypes a trigger names (None: any creature)."""
    out = set()
    for w in re.findall(r"[a-z]+", words):
        if w in ("or", "creature", "creatures"):
            continue
        out.add((w[:-2] if w.endswith("oes") else w[:-1] if w.endswith("s") and not w.endswith("ss") else w).capitalize())
    return frozenset(out) or None
# "Whenever one or more [creature] cards leave your graveyard [during your turn], ..." (Attuned Hunter, Spirit Mascot, Owlin Historian, Fang, Teval, Soul Enervation)
_YARD_LEAVE_RE = re.compile(r"^whenever (?:one or more (creature )?cards leave|a card leaves) your graveyard( during your turn)?, (.*?)( this ability triggers only once each turn\.?)?$")
_HIT_DRAW_RE = re.compile(r"^whenever ~ deals combat damage to (?:a player|an opponent), (?:you may )?draw (a|two|three) cards?(, then discard (a|two) cards?)?\.?$")
# Fblthp: the first combat damage to an opponent draws, and the card goes back into the library
_CONNECT_DRAW_RE = re.compile(r"^when one or more of your opponents are dealt combat damage during your turn, draw (a|two|three) cards?")
_EXTRA_TURN_RE = re.compile(r"(?:^|\. |you )take an extra turn after this one|^target player takes an extra turn after this one")
_MONARCH_RE = re.compile(r"(?<!whenever )(?<!when )you become the monarch")
_POISON_RE = re.compile(r"each opponent gets (a|an|one|two|three|\d+) poison counters?")
_POISON_ONE_RE = re.compile(r"that player gets (a|an|one|two|three|\d+) poison counters?")  # Fynn: the one that was hit
_INVESTIGATE_RE = re.compile(r"(?<!whenever you )\binvestigate\b(?P<twice> twice)?(?!d)")
_CONNIVE_RE = re.compile(r"(?<!whenever it )\bconnives?\b")
_SCRY_RE = re.compile(r"(?<!target player )(?<!opponent )\b(scry|surveil) (\d+)\b")
_EXPLORE_RE = re.compile(r"(?<!whenever it )(?<!you control )\bexplores?\b")
_FLASHBACK_RE = re.compile(r"^(?:flashback|harmonize)(?: |—)((?:\{[^}]+\})+)", re.M)
_ESCAPE_RE = re.compile(r"^escape[—-]((?:\{[^}]+\})+), exile (\w+) other cards from your graveyard", re.M)
POISON_KILL = 10
ASSIMILATED_POWER = 3  # an opponent's creature we know nothing about (it also gets a +1/+1 counter)
_EACH_TURN_RE = re.compile(r"^at the beginning of (?:(?:your|each) (?:upkeep|end step|combat|precombat main phase|postcombat main phase)|each player's upkeep, you |combat on your turn)", re.I)


def _tokens_in(ln: str) -> tuple[int, int, frozenset, bool, int, frozenset] | None:
    """(count, power, creature types, decayed, toughness, keywords) of the creature tokens a line makes for ITS controller, or None."""
    if _OPPONENT_TOKEN_RE.search(ln):
        return None
    if re.search(r"\bmanifest dread\b", ln) and not re.search(r"\bmanifest dread\b.*\bmanifest dread\b", ln):
        return (1, 2, frozenset({"Manifest"}), False, 2, frozenset())  # a face-down 2/2 (the other card of the top two goes to the graveyard)
    ln = re.sub(r"\bcreates? (?!an? |one |two |three |four |five |six |x )[a-z'\u2019 ]+, an? (?:legendary )?(?=\d+/\d+)", "create a ", ln)  # Mowu, Darkstar: a named token is still a token
    tok = _TOKEN_RE.search(ln)
    if tok and int(tok.group(2)) <= 0:  # a 0/0 token that gets its counters at once is a creature of that size (Additive Evolution's Fractal)
        grown = re.match(r"[^.]*?(?:\. )?(?:put|with) " + _N + r" \+1/\+1 counters? on (?:it|that token)", ln[tok.end():].lstrip(" ,"))
        if grown and re.match(r"(?:and )?(?:put|with)", ln[tok.end():].lstrip(" ,.")) and _num(grown.group(1)) > 0:
            size = _num(grown.group(1))
            types = frozenset(w.capitalize() for w in re.findall(r"[a-z]+", tok.group(4).lower()) if w not in _NOT_TOKEN_TYPES)
            return (_num(tok.group(1)), size, types, False, size, frozenset())
    if tok and int(tok.group(2)) <= 0 and re.search(r"gets \+1/\+1 for each artifact you control", ln[tok.end():]):  # Urza, Chief Artificer's Construct
        types = frozenset(w.capitalize() for w in re.findall(r"[a-z]+", tok.group(4).lower()) if w not in _NOT_TOKEN_TYPES)
        return (_num(tok.group(1)), 0, types, False, 0, frozenset({"cda:artifacts"}))
    if tok and int(tok.group(2)) == 0 and int(tok.group(0).split("/")[1].split()[0]) >= 1 and "eldrazi spawn" not in ln[:tok.end()]:  # (a Spawn is its own mana)  # a 0/1 Kobold, Plant or Wall: it can't hurt, but it is a creature (fodder, a body for counters)
        types = frozenset(w.capitalize() for w in re.findall(r"[a-z]+", tok.group(4).lower()) if w not in _NOT_TOKEN_TYPES)
        return (_num(tok.group(1)), 0, types, False, int(tok.group(0).split("/")[1].split()[0]), frozenset())
    if not tok or int(tok.group(2)) <= 0:  # a 0/0 token (amass, counters) isn't a real attacker here
        return None
    types = frozenset(w.capitalize() for w in re.findall(r"[a-z]+", tok.group(4).lower()) if w not in _NOT_TOKEN_TYPES)
    tail = ln[tok.end():tok.end() + 60].split(".")[0]
    toughness = int(tok.group(0).split("/")[1].split()[0])
    after = ln[tok.end():tok.end() + 120]
    hasty = re.search(r"\. (?:it|they) gains? (?:[a-z]+ and )?haste until end of turn", after)  # "It gains lifelink and haste until end of turn."
    return (_num(tok.group(1)), int(tok.group(2)), types, "decayed" in tail[:40], toughness,
            frozenset(k for k in _COMBAT_KEYWORDS if tail.lstrip().startswith("with ") and k in tail) | (frozenset({"haste"}) if hasty else frozenset()))


# "{T}: Create X 1/1 red Goblin creature tokens, where X is the number of Goblins you control" (Krenko, Mob Boss; Horn of Gondor; Squirrel Girl)
# The One Ring: "{T}: Put a burden counter on ~, then draw a card for each burden counter on ~" and its upkeep life loss
_BURDEN_DRAW_RE = re.compile(r"^put a burden counter on ~, then draw a card for each burden counter on ~\.?$")
_BURDEN_LOSE_RE = re.compile(r"^at the beginning of your upkeep, you lose 1 life for each burden counter on ~\.?$")
# Rogue's Passage, Elvenking's Harper: "Target creature can't be blocked this turn" (one attacker walks past the blockers)
_EVADE_RE = re.compile(r"^(?:another )?target creature(?: you control)?(?: with power (\d+) or less)? can't be blocked this turn\.?$")
_SCALED_TOKENS_RE = re.compile(r"create x (\d+)/(\d+) ([^.]*?)creature tokens?,? where x is the number of ([a-z]+) you control")
_TOKENS_FOR_EACH_RE = re.compile(r"create (?:a|an|one) (?:tapped )?(\d+)/(\d+) ([^.]*?)creature tokens?[^.]*? for each (?:other )?((?:multicolored |colorless )?[a-z]+) you control")
_X_TOKEN_RE = re.compile(r"create x (?:tapped )?(\d+)/(\d+) ([^.\n]*?)creature tokens?")


def _x_use_of(low: str, mana_cost: str) -> dict | None:
    """What a spell with {X} in its cost does with X: "damage" ("any" target, or "one" player), "drain" (each opponent loses X), "gain"
    (you gain X), "tokens" ((power, toughness, types) made X times) and "counters" (it enters with X +1/+1 counters). "per" is how many
    mana each X costs. None for a spell that doesn't use X in a way the clock follows."""
    cost = (mana_cost or "").lower()
    if "{x}" not in cost:
        return None
    text = re.sub(r"\([^)]*\)", "", low)
    use: dict = {}
    hit = re.search(r"(?:deals|deal) x damage to (any target|target (?:opponent|player)|each opponent)", text)
    if hit:
        use["damage"] = "any" if hit.group(1) == "any target" else "one"
    if "each opponent loses x life" in text:
        use["drain"] = True
    if re.search(r"you gain x life|gain life equal to the life lost this way", text):
        use["gain"] = True
    tok = _X_TOKEN_RE.search(text)
    if tok and int(tok.group(1)) > 0:
        types = frozenset(w.capitalize() for w in re.findall(r"[a-z]+", tok.group(3)) if w not in _NOT_TOKEN_TYPES)
        use["tokens"] = (int(tok.group(1)), int(tok.group(2)), types)
    twice = re.search(r"create twice x (\d+)/(\d+) ([^.\n]*?)creature tokens", text)  # Pest Infestation
    if twice:
        use["tokens"], use["times"] = (int(twice.group(1)), int(twice.group(2)), frozenset(w.capitalize() for w in re.findall(r"[a-z]+", twice.group(3)) if w not in _NOT_TOKEN_TYPES)), 2
    if re.search(r"enters with x (?:additional )?\+1/\+1 counters", text):
        use["counters"] = True
    grown = re.search(r"create a 0/0 ([^.\n]*?)creature token\.? (?:and )?put x \+1/\+1 counters on it", text)  # Wild Hypothesis: one Fractal as big as X
    if grown:
        use["grown_token"] = frozenset(w.capitalize() for w in re.findall(r"[a-z]+", grown.group(1)) if w not in _NOT_TOKEN_TYPES)
    if "put up to x land cards from your hand and/or graveyard onto the battlefield tapped" in text:  # Worldsoul's Rage
        use["lands"] = True
    if "search your library for up to x basic land cards with different names" in text:  # Fblthp
        use["basics"] = True
    if re.search(r"enters with x charge counters", text):  # Astral Cornucopia
        use["charges"] = True
    if not use:
        return None
    use["per"] = cost.count("{x}")
    return use


def _with_x(profile: dict, x: int) -> dict:
    """The profile of an X spell cast with X = x: the damage, drain, life, tokens and counters filled in."""
    use = profile["x_use"]
    out = dict(profile)
    if use.get("damage"):
        out["burn"], out["burn_any"], out["burn_red"] = x, use["damage"] == "any", profile["red"]
    if use.get("drain"):
        out["drain"], out["drain_red"] = x, profile["red"]
    if use.get("gain"):
        out["gain"] = x
    if use.get("tokens"):
        power, tough, types = use["tokens"]
        out["tokens"] = list(profile["tokens"]) + [(x * use.get("times", 1), power, types, False, tough, frozenset())]
    if use.get("lands") and x > 0:
        out["etb_special"] = [*out["etb_special"], {**_boosted(_effects_in(""), profile["red"]), "x_lands": x}]
    if use.get("counters"):
        out["enters_counters"] = x
    if use.get("basics") and x > 0:
        out["etb_special"] = [*out["etb_special"], {**_boosted(_effects_in(""), profile["red"]), "x_basics": x}]
    if use.get("charges"):
        out["hive"] = {**profile["hive"], "enter_charge": x}
    if use.get("grown_token") and x > 0:
        out["tokens"] = list(out["tokens"]) + [(1, x, use["grown_token"], False, x, frozenset())]
    return out


def _num(word: str) -> int:
    return int(word) if word.isdigit() else _NUMBER_WORDS.get(word.lower(), 1)


# -- creature power from Scryfall (MTGJSON-backed gameplay index has none) -------------------------------------------

def _read_stats() -> dict:
    try:
        with open(CARD_STATS_PATH, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def ensure_card_stats(names: list[str], need_loyalty: set[str] | frozenset = frozenset(),
                      need_back: set[str] | frozenset = frozenset()) -> dict[str, dict]:
    """{normalized name: {"p", "t"}} for creatures, fetched once from Scryfall's collection endpoint and
    cached in data/card_stats.json (a card's printed power never changes). Network failures leave a
    name out; callers estimate a power for it."""
    cache = _read_stats()
    need = [n for n in dict.fromkeys(names)
            if normalize_name(n) not in cache or (n in need_loyalty and "l" not in cache[normalize_name(n)])
            or (n in need_back and ("b" not in cache[normalize_name(n)]
                                    or (cache[normalize_name(n)]["b"] and "m" not in cache[normalize_name(n)]["b"])))]
    changed = False
    for i in range(0, len(need), 75):
        chunk = need[i:i + 75]
        try:
            req = urllib.request.Request(
                "https://api.scryfall.com/cards/collection",
                data=json.dumps({"identifiers": [{"name": n.split(" // ")[0]} for n in chunk]}).encode(),
                headers={"User-Agent": "brewlist/1.0 (personal use)", "Accept": "application/json", "Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=20) as resp:
                found = json.loads(resp.read().decode("utf-8")).get("data") or []
        except (urllib.error.URLError, TimeoutError, OSError, ValueError):
            break
        for card in found:
            face = card
            if card.get("power") is None and card.get("card_faces"):
                face = card["card_faces"][0]
            stat = {"p": face.get("power"), "t": face.get("toughness"), "l": card.get("loyalty") or face.get("loyalty")}
            faces = card.get("card_faces") or []
            back = faces[1] if len(faces) > 1 else None  # the other side of a two-faced card (the card index lacks its text)
            stat["b"] = ({"n": back.get("name"), "tl": back.get("type_line"), "x": back.get("oracle_text"), "p": back.get("power"),
                          "m": back.get("mana_cost")}
                         if back else None)
            cache[normalize_name(card.get("name", ""))] = stat
            cache[normalize_name((card.get("name") or "").split(" // ")[0])] = stat
        for n in chunk:
            cache.setdefault(normalize_name(n), {"p": None, "t": None, "l": None})
        changed = True
    if changed:
        try:
            os.makedirs(os.path.dirname(CARD_STATS_PATH), exist_ok=True)
            tmp = f"{CARD_STATS_PATH}.{os.getpid()}.tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(cache, f)
            os.replace(tmp, CARD_STATS_PATH)
        except OSError:
            pass
    return cache


def _power(raw, mv: int) -> tuple[int, bool]:
    """(power, estimated): printed power, or a guess for */variable power and for stats we couldn't fetch."""
    if raw is not None and str(raw).lstrip("-").isdigit():
        return int(raw), False
    return max(1, round(mv * 0.8)), True


# -- reading a card's damage plan from its text ----------------------------------------------------------------------

def _counted_only(after: str) -> tuple | None:
    """Which creatures "each creature you control ..." is limited to, from what follows: ("kw", keywords),
    ("types", creature types), ("countered",), ("none",) for a limit the clock can't check, or None for no limit."""
    limit = re.match(r"\s*(with|that|who|whose|named|other than)\b([^.]*)", after)
    if not limit or limit.group(1) == "other than":
        return None
    word, rest = limit.group(1), limit.group(2).strip()
    if word == "with" or word == "that" and rest.startswith("has "):
        if "+1/+1 counter" in rest or rest.startswith("a counter"):
            return ("countered",)
        keywords = frozenset(k for k in ("flash", "haste", *_COMBAT_KEYWORDS) if re.search(rf"\b{k}\b", rest))
        return ("kw", keywords) if keywords else ("none",)
    kinds = re.match(r"'s an? ([a-z]+)(?: or (?:an? )?([a-z]+))?", rest) if word == "that" else None
    if kinds:
        return ("types", frozenset(k.capitalize() for k in kinds.groups() if k))
    return ("none",)


def _counters_in(effect: str) -> dict | None:
    """The +1/+1 counters an effect hands out: to itself, to each creature of a kind, to one target, by amass, or proliferate."""
    effect = re.sub(r"\([^)]*\)", "", effect)  # reminder text repeats the words
    if re.search(r"put x \+1/\+1 counters on each creature you control, where x is the number of cards in your hand", effect):  # The Theorist, Jace Beleren
        return {"self": 0, "each": (-1, "creature", False, None), "target": 0, "proliferate": 0, "amass": None}
    own, each, target = _COUNTER_SELF_RE.search(effect), _COUNTER_EACH_RE.search(effect), _COUNTER_TARGET_RE.search(effect)
    proliferate, amass = _PROLIFERATE_RE.search(effect), _AMASS_RE.search(effect)
    found = [m for m in (own, each, target, proliferate, amass) if m]
    if not found or "phases out" in effect:
        return None
    # only counters handed out for free: nothing behind a condition or a price the game doesn't pay
    if re.search(r"\bif |\bunless |you may (?:sacrifice|discard|pay|exile|remove|tap)\b", effect[:min(m.start() for m in found)]):
        return None
    kind = (amass.group(1) or "") if amass else ""
    kind = {"zombies": "Zombie", "orcs": "Orc", "goblins": "Goblin"}.get(kind, kind.capitalize() or "Zombie")
    return {"self": _num(own.group(1)) if own else 0,
            "each": (_num(each.group(1)), "creature" if each.group(3) in ("creature", "creatures") else each.group(3).rstrip("s").capitalize(),
                     bool(each.group(2)), _counted_only(effect[each.end():])) if each else None,
            "target": _num(next(g for g in target.groups() if g)) if target else 0,
            "proliferate": (2 if proliferate.group("twice") else 1) if proliferate else 0,
            "amass": (_num(amass.group(2)), kind) if amass else None}


def _effects_in(effect: str, condition_checked: bool = False) -> dict:
    """What one ability's effect text does for the clock: tokens made, damage or life loss to opponents (each of them, or
    one), cards drawn or milled, a power pump on itself, an emblem it hands out, a creature cheated in from
    the library, or one assimilated. `condition_checked`: the game tests the ability's "if" itself."""
    given, effect = emblems.split(effect)  # an emblem's own words don't happen as it is made
    effect = re.sub(r"^target player (gains? \d+ life)", r"you \1", effect)  # Restorative Technique: aimed at oneself in a goldfish game
    out = {"tokens": [], "each": 0, "one": 0, "draw": 0, "draw_per": None, "pump": 0, "emblem": _emblem_of(*given) if given else None, "each_damage": False, "one_damage": False,
           "mill": 0, "polymorph": None, "assimilate": 0, "group_draw": None, "counters": _counters_in(effect),
           "heartwood": 1 if "create a heartwood token" in effect else 0,
           "treasure": 0, "junk": 0, "blood_made": 0, "art_deathtouch": 0, "hand_pump": False, "no_block": 0, "fire": False, "art_discount": False, "siege": False, "villain_loot": False, "add_red": 0, "drain_yard": False, "swarm": False, "land_fetch": 0, "tutor_hand": None, "spawn": 0, "tempt": 0, "discover": 0, "gain": 0, "lose": 0,
           "monarch": False, "extra_turn": False, "poison": 0, "hit_poison": 0, "investigate": 0, "connive": 0, "connive_type": None, "explore": 0, "scry": 0, "surveil": 0,
           "discard": 0, "until": None, "token_scale": None, "recruit": 0, "halve": False, "regrow": None, "fill_hand": 0, "land_hand": 0, "land_top": 0, "yard_top": 0, "blink": 0, "dig": None, "sac_draw": 0, "mirror": 0, "entomb_one": 0, "team_temp": 0, "reveal_top": False, "discard_random": 0, "target_pump": 0, "target_pump_n": 1, "double_counters": False}
    plain = re.sub(r"\([^)]*\)", "", effect)  # reminder text ("if you discarded...") is not a condition
    if re.search(r"(?:put|and) a plan counter on ~", plain):
        out["plan"] = 1
    if re.search(r"\brecruits?\b", plain):  # draw, discard, and a Soldier only if a nonland card went: not from the reminder
        effect = plain
        out["counters"] = _counters_in(effect)
        out["recruit"] = 0 if re.search(r"\bif |\bunless ", plain) else 1
    out["connive"] = 1 if _CONNIVE_RE.search(plain) and not re.search(r"\bif |\bunless ", plain) else 0
    aimed = re.search(r"\btarget ((?!creature\b)[a-z]+) you control connives", plain)
    out["connive_type"] = aimed.group(1).capitalize() if out["connive"] and aimed else None  # Villainous Hideout: only a Villain can connive
    for word, amount in _SCRY_RE.findall(plain) if not re.search(r"\bif |\bunless |\bwhenever |\bthat many\b", plain) else ():
        out[word] += int(amount)
    if re.search(r"^look at the top three cards of your library, then put them back in any order\.(?: you may shuffle\.)?$", plain.strip()):  # Ponder
        out["scry"] += 3
    out["explore"] = 1 if _EXPLORE_RE.search(plain) and not re.search(r"\bif |\bunless ", plain) else 0
    looked = _INVESTIGATE_RE.search(plain)
    out["investigate"] = (2 if looked.group("twice") else 1) if looked and not re.search(r"\bif |\bunless ", plain) else 0
    aimed = _TARGET_PUMP_RE.match(effect)
    out["target_pump"] = int(aimed.group(2)) if aimed else 0
    out["target_pump_n"] = {None: 1, "two": 2, "three": 3}[aimed.group(1)] if aimed else 1
    landed = None if _FETCH_LINE_RE.search(effect) else _LAND_HAND_RE.search(effect)  # the table already fetches a plain "land card" itself
    out["land_hand"] = (_NUMBER_WORDS.get(landed.group(1), 1) if landed.group(1) else 1) if landed else 0
    if re.search(r"creatures you control (?:gain trample and )?get \+x/\+0 until end of turn, where x is the number of artifacts you control", effect):  # Craterclaw Colossus
        out["team_temp"] = "artifacts"
    if re.search(r"search your library for a basic land card, reveal (?:it|that card), then shuffle and put that card on top", effect):  # Old Thrush
        out["land_top"] = 1
    if re.search(r"\bexile (?:up to one )?(?:another |other )?(?:target )?(?:non-\w+ |nonland )?(?:other )?(?:target )?(?:permanent|creature) you control, then return (?:that card|it|that creature)", effect):  # Displacer Kitten, Restoration Angel
        out["blink"] = 1
    if re.search(r"^(?:as ~ enters, )?you may have it become a copy of any creature on the battlefield until end of turn, except it has haste\.?$", effect.strip()):
        out["mirror"] = 1  # Cursed Mirror
    if re.search(r"sacrifice any number of other permanents, then draw that many cards", effect):  # God-Eternal Bontu
        out["sac_draw"] = 1
    dug = _DIG_RE.search(effect)  # Pulsar Squadron Ace, Rosecot Knight (look at N); Terra, Ainok Wayfarer (mill N)
    if dug:
        milling = dug.group(3) is not None
        out["dig"] = (_NUM_W.get(dug.group(3) or dug.group(1), 0), (dug.group(4) or dug.group(2)).strip(), milling,
                      bool(re.search(r"if you (?:didn't|don't)[^.]*, put a \+1/\+1 counter on ~", effect)))  # Rosecot Knight, Ainok Wayfarer: or it grows
    if re.search(r"put target creature card from your graveyard on top of your library", effect):  # Witch's Cottage
        out["yard_top"] = 1
    if re.search(r"you may search your library for a creature card, put that card into your graveyard, then shuffle", effect):  # Corpse Connoisseur
        out["entomb_one"] = 1
    out["reveal_top"] = bool(_REVEAL_TOP_RE.search(effect))
    out["discard_random"] = 1 if "then discard a card at random" in effect else 0
    out["double_counters"] = bool(re.search(r"^double the number of \+1/\+1 counters on ~", effect))
    filled = _FILL_HAND_RE.search(effect)  # its own condition: the hand is short
    out["fill_hand"] = _NUMBER_WORDS.get(filled.group(1), 0) if filled else 0
    # nothing behind a condition, and nothing that needs a target of the opponents' we don't have
    if not re.search(r"\bif |\bunless |opponent controls|counter target", effect):
        hoard = _TREASURE_RE.search(effect)
        out["treasure"] = _num(hoard.group(1)) if hoard else 0
        if _D20_TREASURE_RE.match(effect):
            out["treasure"] = 10
        out["halve"] = bool(_HALVE_RE.search(effect))

        regrown = _REGROW_HIT_RE.search(effect)
        out["regrow"] = ((regrown.group(1) or "card").replace("nonland permanent", "nonland") + (f"<={regrown.group(2)}" if regrown.group(2) else "")) if regrown else None
        ramp = _LAND_FETCH_RE.search(effect.replace("searches their library", "search your library").replace(", puts it onto", ", put it onto")) if " or " not in effect.split(",")[0] else None  # Spider-Man: a land onto the battlefield; Restorative Technique: the target player searches
        out["land_fetch"] = 1 if ramp else 0
        junk = _JUNK_RE.search(effect)  # Food, Blood, Lander: artifacts with nothing the goldfish cashes in, but they are artifacts
        out["junk"] = _num(junk.group(1)) if junk else 0
        out["art_deathtouch"] = (1 + ("put a +1/+1 counter on each of them" in effect)) if "artifact creatures you control gain deathtouch until end of turn" in effect else 0
        out["hand_pump"] = "target creature you control gets +1/+1 until end of turn for each card in your hand and can't be blocked this turn" in effect
        out["no_block"] = (2 if re.search(r"deals 3 damage to each of up to two target creatures", effect) else
                           3 if "up to three target creatures can't block this turn" in effect else 0)
        out["fire"] = "discard a card, then draw two cards. when you discard a card this way" in effect
        out["art_discount"] = "artifact spells you cast this turn cost {1} less to cast" in effect
        out["siege"] = "deals 2 damage to each non-villain creature and each opponent" in effect
        out["villain_loot"] = "create a treasure token for each villain you control" in effect
        out["add_red"] = 1 if re.match(r"^add \{r\}\.?$", effect.strip()) else 0
        out["drain_yard"] = "each opponent loses life equal to the number of creature cards in your graveyard" in effect
        out["swarm"] = False  # set with the loyalty ability it belongs to (Grist)
        if out["villain_loot"]:
            out["treasure"] = 0
        out["blood_made"] = out["junk"] if junk and "blood token" in junk.group(0) else 0
        spawned = _SPAWN_RE.search(effect)
        out["spawn"] = _num(spawned.group(1)) if spawned else 0
        out["tempt"] = len(_TEMPT_RE.findall(effect))
        found = _DISCOVER_RE.search(effect)
        out["discover"] = int(found.group(1)) if found else 0
        out["monarch"] = bool(_MONARCH_RE.search(effect))
        out["extra_turn"] = bool(_EXTRA_TURN_RE.search(effect))
        poisoned = _POISON_RE.search(effect)
        out["poison"] = _num(poisoned.group(1)) if poisoned else 0
        scaled_tokens = _SCALED_TOKENS_RE.search(effect)
        if scaled_tokens:
            out["token_scale"] = {"power": int(scaled_tokens.group(1)), "tough": int(scaled_tokens.group(2)), "count": next(iter(_types_in(scaled_tokens.group(4)) or ()), None),
                                  "types": frozenset(w.capitalize() for w in re.findall(r"[a-z]+", scaled_tokens.group(3).lower()) if w not in _NOT_TOKEN_TYPES)}
        each_token = None if scaled_tokens else _TOKENS_FOR_EACH_RE.search(effect)
        if each_token:  # Infinite Guideline Station: a Robot for each multicolored permanent
            out["token_scale"] = {"power": int(each_token.group(1)), "tough": int(each_token.group(2)), "count": "perm:" + each_token.group(4),
                                  "types": frozenset(w.capitalize() for w in re.findall(r"[a-z]+", each_token.group(3).lower()) if w not in _NOT_TOKEN_TYPES)}
        evading = _EVADE_RE.match(effect.strip())
        if evading:
            out["evade"] = int(evading.group(1)) if evading.group(1) else 99
        poisoned_one = _POISON_ONE_RE.search(effect)
        out["hit_poison"] = _num(poisoned_one.group(1)) if poisoned_one else 0
    # life gained or lost by you: never reason enough to use an ability, but it sets off triggers
    for key, verb in (("gain", "gain"), ("lose", "lose")):
        life = re.search(r"\b(?:you (?:draw (?:a|an|one|two|three|\d+) cards? and )?|target player draws (?:a|an|one|two|three|\d+) cards? and )" + verb + r"s? (\d+) life", effect)
        if life:
            out[key] = int(life.group(1))
    hurts_you = re.search(r"(?:^|, )~ deals (\d+) damage to you\.?$", effect.strip())  # Ravenous Giant: a price paid in life every upkeep
    if hurts_you:
        out["lose"] = int(hurts_you.group(1))
    group = _GROUP_DRAW_RE.search(effect)
    if re.search(r"exile all the cards from your hand, then draw that many cards\. until the end of your next turn, you may play cards exiled this way", effect):
        out["group_draw"] = {"cards": -1, "lose": False}  # Hex Magic: the hand comes back as new cards, the old ones stay playable for a turn
    elif group:
        n = group.group("n")
        out["group_draw"] = {"cards": WHEEL_HAND if n.startswith(("that", "cards")) else _num(n), "lose": bool(group.group("lose"))}
    tok = _tokens_in(effect)
    if tok:
        out["tokens"].append(tok)
    each = re.search(r"each (?:opponent|player) loses (\d+) life|deals (\d+) damage to each (?:opponent|player)\b", effect)  # "each player" includes them: Cast Away Doubt
    if each:
        out["each"] = int(next(g for g in each.groups() if g))
        out["each_damage"] = "damage" in each.group(0)
    one = re.search(r"deals (\d+) damage (?:to (?:any target|target (?:player|opponent)(?: or planeswalker)?)|divided as you choose among [^.]*?\btargets)"
                    r"|(?:target (?:player|opponent)|defending player) (?:loses (\d+) life|sacrifices [^.]*? and loses (\d+) life)", effect)
    if one:
        out["one"] = int(next(g for g in one.groups() if g))
        out["one_damage"] = "damage" in one.group(0)
        out["one_any"] = "any target" in one.group(0) or "divided" in one.group(0)
    draw = _DRAW_N_RE.search(effect)
    yours = re.search(r"\byou draw (?:a|an|one|two|three|four|\d+) cards?", effect)
    if draw and not condition_checked:  # "draw a card if it was attacking": the condition isn't checked, so no card
        said = effect[effect.rfind(".", 0, draw.start()) + 1:].split(".")[0]
        if re.search(r"\bif (?!you do|you cast it)|\bunless (?![^.]*mana was spent)", said):
            draw = None
    if draw and "each player" not in effect and (yours or ("target player" not in effect and "target opponent" not in effect)):
        out["draw"] = _num(draw.group(1))
        if re.search(r"then put a card from your hand on the (?:top|bottom)", effect):
            out["draw"] = max(0, out["draw"] - 1)
    per = _DRAW_PER_RE.search(effect)
    if per and out["draw"] == 1:  # Memnarch: a card for each artifact you control
        word = per.group(1)
        out["draw"], out["draw_per"] = 0, ({"artifact": "artifacts", "creature": "creatures", "land": "lands"}.get(word, "perm"), 0 if word in ("artifact", "creature", "land") else word)
    if not out["draw"] and _IMPULSE_RE.search(effect):  # exiled to play: a card, for as long as it says
        out["draw"] = 1
        if "next turn" in effect or "next end step" in effect:
            out["until"] = 1
        elif "this turn" in effect or "until end of turn" in effect:
            out["until"] = 0
    looted = _LOOT_AWAY_RE.search(effect)
    if out["draw"] and looted:
        out["discard"] = _num(looted.group("a") or looted.group("b"))
    mill = _MILL_RE.search(effect)
    if mill:
        out["mill"] = _num(mill.group(1))
    poly = _POLYMORPH_RE.search(effect)
    if poly and "opponent" not in effect:
        out["polymorph"] = poly.group(1)
    if re.search(r"untap target artifact or creature\. if it's an artifact creature, put a \+1/\+1 counter on it", effect):  # Tezzeret, Cruel Captain
        out["art_counter"] = True
    if ("assimilate" in effect and "opponent exiles cards" in effect) or "assimilate target creature card from an opponent's graveyard" in effect:
        out["assimilate"] = 1
    if "assimilate target creature card from a graveyard" in effect:  # Death Is Irrelevant: yours or theirs
        out["assimilate"], out["assimilate_own"] = 1, True
    pump = _PUMP_SELF_RE.search(effect)
    if pump:
        out["pump"] = int(pump.group(1))
    jace = _EMPOWER_RE.search(effect)
    if jace and "x" not in effect:  # Plan for All Outcomes: "empower Jace 1" on the first noncreature spell each turn
        out["empower_jace"] = int(jace.group(1))
    elif re.search(r"\bempower ~ x, where x is the number of islands you control", effect):  # Jace, Reality Sculptor
        out["empower_jace"] = "islands"
    return out


def _emblem_of(theirs: bool, quoted: list[str]) -> dict | None:
    """An emblem as the game holds it: {"theirs", "rules": what only emblems say, "profile": the rest, read like a
    permanent that nothing can remove}. None when none of it reaches the clock."""
    rules, lines = emblems.read(theirs, quoted)
    face = SimpleNamespace(name="Emblem Zz", type_line="Enchantment", cmc=0, mana_cost="")  # emblems have no color
    profile = _profile(face, {"oracle_text": "\n".join(lines)}, {}, keep=True)
    for key in ("end_tokens", "each_end_tokens"):
        if key in rules:
            made = _tokens_in(rules.pop(key))
            if made:
                rules[key] = made
    for key in ("combat_counters", "draw_step"):
        if key in rules:
            rules[key] = _num(rules[key])
    watching = []  # cast triggers the ordinary reader doesn't know
    nothing = _boosted(_effects_in(""), False) if rules else {}
    if "cast_poison" in rules:
        watching.append({**nothing, "spell": "a creature or planeswalker spell", "poison_one": _num(rules.pop("cast_poison"))})
    if "cast_mana_damage" in rules:
        watching.append({**nothing, "spell": "a red spell", "mana_damage": rules.pop("cast_mana_damage")})
    if "cast_fetch" in rules:
        watching.append({**nothing, "spell": "a creature spell", "fetch": rules.pop("cast_fetch")})
    profile["on_cast"] = profile["on_cast"] + watching
    if profile["outlet"] and not _has_effect(profile["outlet"]) and not profile["outlet"].get("drain_power"):
        profile["outlet"] = None  # a sacrifice for X cards, which the clock can't count: nothing to feed it for
    if not (rules or _useful(profile) or profile["team_kw"]):
        return None
    return {"theirs": theirs, "rules": rules, "profile": profile}


def _emblem_value(emblem: dict | None, duel: bool = False) -> float:
    """Rough worth of getting an emblem, in the same units as the rest of an effect: a lot. Making opponents sacrifice
    (Sorin) is worth nothing to a goldfish, which has nobody with creatures."""
    if not emblem or (not duel and set(emblem["rules"]) == {"edict"}):
        return 0.0
    anthem = emblem["profile"]["anthem"]
    return 8.0 * anthem if anthem and not emblem["rules"] else 16.0


_PLAN_NEED_RE = re.compile(r"^when the (third|fourth|fifth|seventh) plan counter is put on ~, sacrifice it\b(.*)")


def _plan_of(line: str) -> dict | None:
    """The "Plan" enchantments' payoff line: how many counters it takes, and what a goldfish game gets for them."""
    found = _PLAN_NEED_RE.match(line)
    if not found:
        return None
    rest = found.group(2)
    hit = re.search(r"it deals (\d+) damage divided", rest)
    armor = "put an indestructible counter on target creature you control" in rest
    made = _tokens_in(rest.replace(" and create", ". create")) if "create" in rest else None
    return {"need": {"third": 3, "fourth": 4, "fifth": 5, "seventh": 7}[found.group(1)], "damage": int(hit.group(1)) if hit else 0, "armor": armor,
            "tokens": [made] if made else []}


# upkeep, combat and end-step lines that each need their own few moves: (pattern, when it happens, name)
_STEP_SPECIALS = (
    (r"^at the beginning of your end step, each opponent may sacrifice a nontoken creature of their choice\. each opponent who doesn't loses 2 life for each instant and sorcery card in your graveyard\.?$", "end", "fandaniel"),
    (r"^at the beginning of your upkeep, take turns growing and drawing\.$", "upkeep", "grow_or_draw"),
    (r"^at the beginning of combat on your turn, muster the program\.$", "combat", "program"),
    (r"^at the beginning of combat on your turn, ~ becomes a copy of up to one other target creature you control, except .*? she has this ability\. then put a \+1/\+1 counter on her\.$", "combat", "irma"),
    (r"^at the beginning of your end step, take a raccoon with something big, else a counter\.$", "end", "raccoon"),
    (r"^at the beginning of your upkeep, put a filibuster counter on ~\. then if ~ has five or more filibuster counters on it, you win the game\.?$", "upkeep", "filibuster"),
    (r"^at the beginning of your upkeep, look at the top card of your library\. you may reveal that card\. if an instant or sorcery card is revealed this way, transform ~\.?$", "upkeep", "reveal_flip"),
    (r"^at the beginning of your upkeep, mill a card\. if an instant or sorcery card was milled this way, transform ~\.?$", "upkeep", "mill_flip"),
    (r"^at the beginning of your upkeep, surveil 1\. then if there are seven or more cards in your graveyard, sacrifice ~, it deals 2 damage to each opponent, and you gain 2 life\.?$", "upkeep", "eye"),
    (r"^at the beginning of each player's upkeep, that player discards a card\.?$", "upkeep", "discard_one"),
    (r"^at the beginning of your end step, if ~ didn't enter the battlefield this turn, return it to its owner's hand\.?$", "end", "go_home"),
    (r"^at the beginning of your end step, return a land you control to its owner's hand\.?$", "end", "land_home"),
    (r"^at the beginning of your end step, you may pay \{1\}\. if you do, create a 1/1 colorless spirit creature token for each shrine you control\.?$", "end", "shrine_spirits"),
    (r"^at the beginning of your end step, if you control two or more tapped creatures, you may discard your hand\. if you do, draw two cards\.?$", "end", "fresh_hand"),
    (r"^at the beginning of your second main phase, you draw x cards and lose x life, where x is the number of your opponents who were dealt combat damage by ~ or a dragon this turn\.?$", "end", "hit_draw"),
    (r"^at the beginning of each end step, if you put a counter on ~ this turn, create a 0/0 green and blue fractal creature token and put three \+1/\+1 counters on it\.?$", "end", "fed_fractal"),
    (r"^at the beginning of combat on your turn, you may remove a \+1/\+1 counter from ~\. if you do, put a \+1/\+1 counter on each other creature you control\.?$", "combat", "share_counter"),
    (r"^at the beginning of combat on your turn, put a number of \+1/\+1 counters equal to ~'s power on up to one other target creature\.", "combat", "power_gift"),
    (r"^at the beginning of combat on your turn, create a token that's a copy of equipped creature, except the token isn't legendary\. that token gains haste\.?$", "combat", "helm"),
)


def _board_reading(effects: dict, line: str) -> None:
    """What an attack trigger counts or trades on the board, written into its effects."""
    traded = re.search(r"you may sacrifice (an artifact|another creature or artifact|another creature)\. if you do, draw a card", line)
    if traded:  # Benthic Criminologists, Swarm Culler, Vampire Gourmand
        effects["trade"], effects["draw"] = "artifact" if traded.group(1) == "an artifact" else "creature" if traded.group(1) == "another creature" else "either", 0
    counted = re.search(r"you gain 1 life for each (other creature|attacking elf) you control", line)
    if counted:  # Aragorn and Arwen, Dwynen
        effects["gain"], effects["gain_per"] = 0, "others" if counted.group(1) == "other creature" else "elves"
    if re.search(r"deals damage equal to the number of equipped creatures you control to defending player", line):  # Barret Wallace
        effects["equipped_hit"] = True
    if re.search(r"if you don't control a creature named (\w+), create \1,", line):  # Rufus Shinra
        named = re.search(r"create \w+, a legendary (\d+)/(\d+) [a-z ]*?(\w+) creature token", line)
        if named:
            effects["tokens"], effects["only_without"] = [(1, int(named.group(1)), frozenset({named.group(3).capitalize()}), False, int(named.group(2)), frozenset())], named.group(3).capitalize()
    if re.search(r"empower jace x, where x is the number of creatures you control", line):  # Repurposed Enforcer
        effects["empower_jace"] = "creatures"


def _has_effect(e: dict) -> bool:
    return bool(e.get("art_counter") or e["tokens"] or e["each"] or e["one"] or e["draw"] or e["pump"] or e["emblem"] or e["mill"] or e["polymorph"] or e["assimilate"]
                or e["group_draw"] or e["counters"] or e["heartwood"] or e.get("raise") or e.get("prepare_all") or e.get("prepare_one") or e.get("empower_jace")
                or e["treasure"] or e.get("junk") or e.get("land_fetch") or e.get("tutor_hand") or e.get("hand_pump") or e.get("no_block") or e.get("fire") or e.get("art_discount") or e.get("siege") or e.get("villain_loot") or e.get("add_red") or e.get("drain_yard") or e.get("swarm") or e.get("halve") or e.get("regrow") or e.get("fill_hand") or e.get("land_hand") or e.get("team_temp") or e.get("land_top") or e.get("yard_top") or e.get("blink") or e.get("dig") or e.get("sac_draw") or e.get("mirror") or e.get("entomb_one") or e.get("reveal_top") or e.get("target_pump") or e.get("double_counters") or e["spawn"] or e["tempt"] or e["discover"] or e["monarch"] or e["extra_turn"] or e["poison"] or e.get("hit_poison") or e.get("token_scale") or e.get("burden") or e.get("evade")
                or e["investigate"] or e["connive"] or e["explore"] or e["recruit"]
                or e["scry"] or e["surveil"] or e["gain"] or e.get("draw_per") or e.get("put_land")
                or e.get("trade") or e.get("gain_per") or e.get("equipped_hit") or e.get("empower_jace") or e.get("plan"))


def _scaling(descriptor: str):
    """What a "where X is ..." clause counts, as ("devotion", colors) | ("creatures", 0) | ("greatest_power", 0)
    | ("total_power", 0), or None when it isn't a board count we can read."""
    descriptor = descriptor.strip()
    devotion = re.search(r"devotion to ([a-z]+)(?: and ([a-z]+))?", descriptor)
    if devotion:
        return ("devotion", [_COLOR_WORDS[w] for w in devotion.groups() if w in _COLOR_WORDS])
    if "number of other creatures you control" in descriptor:
        return ("creatures", -1)
    if "number of creatures you control" in descriptor:
        return ("creatures", 0)
    if "greatest power among creatures you control" in descriptor:
        return ("greatest_power", 0)
    if "total power of creatures you control" in descriptor:
        return ("total_power", 0)
    if "number of treasures you control" in descriptor:
        return ("treasures", 0)
    if "noncreature, nonland cards in your graveyard" in descriptor:
        return ("yard", "noncreature")
    if "instant and sorcery cards in your graveyard" in descriptor:
        return ("yard", "instant")
    kind = re.search(r"number of ([a-z]+?)s? you control", descriptor)
    if kind and kind.group(1) not in ("land", "artifact", "enchantment", "permanent", "card", "creature"):
        return ("type", kind.group(1).capitalize())
    return None


def _attack_needs(ln: str) -> tuple | None:
    """What has to be true for an attack trigger to happen, or None when it always does."""
    if "and at least two other creatures attack" in ln:  # battalion
        return ("attackers", 3)
    big = re.search(r"while you control a creature with power (\d+) or greater", ln)
    if big:
        return ("big", int(big.group(1)))
    own = re.search(r"if (?:~'s|its|his|her) power is (\d+) or greater", ln)
    if own and "then if" not in ln:
        return ("own_power", int(own.group(1)))
    gate = re.search(r"attacks, if ([^,]*),", ln)
    if gate and "first combat phase" not in gate.group(1):
        pack = re.match(r"you attacked with creatures with total power (\d+) or greater this combat$", gate.group(1))
        if pack:  # pack tactics
            return ("pack", int(pack.group(1)))
        if re.match(r"an artifact entered the battlefield under your control this turn$", gate.group(1)):
            return ("artifact",)  # approximated by an artifact spell cast this turn
        return ("counter",) if "creature with a counter on it" in gate.group(1) else ("never",)
    return None


def _one_target(clause: str) -> bool:
    return "each opponent" not in clause


def _find_scaling(ln: str, red: bool) -> dict | None:
    for rx in _SCALING_RES:
        scaled = rx.search(ln)
        if scaled and _scaling(scaled.group(1)):
            return {"kind": _scaling(scaled.group(1)), "red": red and "damage" in scaled.group(0), "one": _one_target(scaled.group(0))}
    return None


def _boosted(effects: dict, red: bool) -> dict:
    """The effects marked with which of their numbers are damage from a red source (what a damage floor raises)."""
    return {**effects, "each_red": red and effects["each_damage"], "one_red": red and effects["one_damage"]}


_REMINDER_RE = re.compile(r" ?\([^()]*\)")
_REMINDER_IS_EFFECT_RE = re.compile(r"\b(?:fabricate|job select|for mirrodin|endures?|recruits?)\b")
_MANA_COST_RE = re.compile(r"(?:\{[^}]+\})+")
# -- defenders, and creatures that hit with their toughness ----------------------------------------------------------
_PAST_DEFENDER_RE = re.compile(r"can attack(?: this turn)? as though (?:it|they) (?:didn't|doesn't) have defender|\bloses defender\b")
_TOUGHNESS_HIT_RE = re.compile(r"assigns? combat damage equal to (?:its|their) toughness rather than (?:its|their) power")
# who a lasting "can attack as though ... defender" names
_PAST_DEFENDER_WHO = (("each creature you control with defender", "all"), ("creatures you control", "all"),
                      ("wall creatures", "wall"), ("modified creatures you control", "modified"))
_ALONE_RE = re.compile(r"^whenever a creature you control attacks(?: a player)? alone, (.*)")  # Yuriko, Squall, Agents of S.H.I.E.L.D.
# Eerie, and every "enchantress" ("whenever an enchantment you control enters"): a room unlocking is not modelled, the enchantment arriving is
_REPARTEE_RE = re.compile(r"^(?:repartee \u2014 )?whenever you cast an instant or sorcery spell that targets a creature, (?:you may )?(.*)")
_TARGETS_CREATURE_RE = re.compile(r"target (?:attacking |blocking |nonland |tapped |untapped )?creature(?! an opponent controls| you don't control| your opponents control| or planeswalker an opponent)")
_ART_ARRIVAL_RE = re.compile(r"^whenever another artifact you control enters(?: the battlefield)?, (?:you may )?(.*?)(?: this ability triggers only once each turn\.?)?$")
_ON_SCRY_RE = re.compile(r"^whenever you scry(?: or surveil)?, (?:you may )?(.*?)(?: this ability triggers only once each turn\.?)?$")
_ENCHANT_ARRIVAL_RE = re.compile(r"^(?:eerie \u2014 )?whenever an enchantment you control enters(?: the battlefield)?(?: under your control)?(?: and whenever you fully unlock a room)?, (?:you may )?(.*)")
_ARRIVAL_RE = re.compile(r"^whenever (?:~ or )?(another|a) (nontoken )?(legendary )?(?:(creature)(?: you control)?|(?!artifact|land|permanent|nonland|colorless|plains|island|swamp|mountain|forest|gate|town|desert|cave|treasure|food|clue|blood)([a-z]+) you control)(?: with power (\d+) or (greater|less))? enters(?: the battlefield)?(?: under your control)?, (?:you may )?(.*)")
_ALWAYS_RE = re.compile(r"^at the beginning of (?:your |each )?(end step|upkeep|second main phase|combat)(?: on your turn)?, (?!if )(?:you may )?(.*)")
_SAFE_BREAK_RE = re.compile(r"\bthen\b|\bif\b|\bsacrifice\b|\bpay\b")
_POST_COND_RE = re.compile(r"^(at the beginning of [^,]+), (.+?) if ((?:you've|you) (?:gained|drawn|cast)[^,.]*this turn)\.?$")


def _front_condition(ln: str) -> str:
    """"At the beginning of your end step, draw a card if you've gained 3 or more life this turn" as "..., if you've gained 3 or more life this turn, draw a card"."""
    m = _POST_COND_RE.match(ln)
    return f"{m.group(1)}, if {m.group(3)}, {m.group(2)}" if m else ln
_END_IF_RE = re.compile(r"^(?:[a-z' ]+ \u2014 )?at the beginning of (?:your |each )?(end step|upkeep|second main phase|combat)(?: on your turn)?, if (.+?), (?:you may )?(.*)")


def _turn_cond(text: str) -> tuple | None:
    """The "if ..." of an end-step or upkeep trigger, as (kind, number): gained, drew, lost, quiet, tapped, lands, died."""
    n = lambda word: _NUMBER_WORDS.get(word, int(word) if str(word).isdigit() else 1)
    if m := re.fullmatch(r"you(?:'ve)? gained (?:(\w+) or more )?life this turn", text):
        return "gained", n(m.group(1) or "one")
    if m := re.fullmatch(r"you've drawn (\w+) or more cards this turn", text):
        return "drew", n(m.group(1))
    if m := re.fullmatch(r"(?:an opponent|a player) lost (?:(\w+) or more )?life this turn", text):
        return "lost", n(m.group(1) or "one")
    if text == "you didn't cast a spell this turn":
        return "quiet", 0
    if m := re.fullmatch(r"you control (\w+) or more tapped creatures", text):
        return "tapped", n(m.group(1))
    if m := re.fullmatch(r"you control (\w+) or more lands", text):
        return "lands", n(m.group(1))
    if m := re.fullmatch(r"(?:a creature died under your control this turn|(?:a|(\w+) or more) creatures? died this turn)", text):
        return "died", n(m.group(1) or "one")
    if m := re.fullmatch(r"you control a creature with power (\w+) or greater", text):
        return "big", n(m.group(1))
    if m := re.fullmatch(r"creatures you control have total power (\w+) or greater", text):
        return "total", n(m.group(1))
    if m := re.fullmatch(r"you've cast (\w+) or more spells this turn", text):
        return "spells", n(m.group(1))
    if text == "you've cast both a creature spell and a noncreature spell this turn":
        return "both_kinds", 0
    if text == "~ is tapped":
        return "self_tapped", 0  # Survival
    if text == "you attacked this turn":
        return "attacked", 1  # Raid
    if m := re.fullmatch(r"you control no (\w+?)s?(?: other than ~)?", text):
        return "none_of", m.group(1).capitalize()  # Ophiomancer: no Snakes, Thopter Assembly: no other Thopters
    return None
_YOU_ATTACK_RE = re.compile(r"^whenever you attack, (.*)")
_ONE_PUMP_RE = re.compile(r"^target (?:attacking )?creature gets \+(\d+|x)/\+(?:\d+|x)(?: and gains [a-z, ]+?)? until end of turn(?:, where x is the number of attacking creatures)?\.?$")
_WALL_ENTERS_RE = re.compile(r"^whenever (another|a) creature you control with defender enters(?: the battlefield)?, (.*)")
# conditions the game can check on a creature that lets only itself attack; any other condition: it stays home
_OWN_PASS = (
    (r"control a creature with power 4 or greater", "big_friend"), (r"~'s power is 5 or greater", "big_self"),
    (r"~ has (?:a|a \+1/\+1) counter on it", "countered"), (r"~ has three or more \+1/\+1 counters on it", "three_counters"),
    (r"~ is enchanted or equipped", "geared"), (r"control three or more artifacts", "artifacts"),
    (r"have no cards in hand", "no_hand"), (r"cast a noncreature spell this turn", "noncreature"),
    (r"instant or sorcery spell", "instant"), (r"whenever a land you control enters", "landfall"),
)


def _wall_rules(low: str) -> dict:
    """What a card says about defender and toughness as combat damage, from its lowercased text (`~` for its own name):
    "walls_attack" (which creatures may attack although they have defender), "own_attack" (the condition under which
    this one may), "unwall" (mana that lets them for a turn), "toughness_hits" (who deals combat damage equal to
    toughness), and "gear_walls" / "gear_toughness" for what an Equipment or Aura gives its wearer."""
    out = {"walls_attack": None, "own_attack": None, "unwall": None, "toughness_hits": None, "gear_walls": False,
           "gear_toughness": None}
    for ln in _QUOTED_OR_REMINDER_RE.sub("", low).split("\n"):
        ln = ln.strip()
        passes, hits = _PAST_DEFENDER_RE.search(ln), _TOUGHNESS_HIT_RE.search(ln)
        if not passes and not hits:
            continue
        triggered = bool(re.match(r"(?:[a-z' ]{3,24} \u2014 )?(?:when|whenever|at the beginning)", ln))
        if ":" in ln and not triggered:  # an ability you pay for, this turn only
            cost, effect = ln.split(":", 1)
            parts = [c.strip() for c in cost.split("\u2014")[-1].split(",")]
            if (not passes or "{x}" in cost or "{e}" in cost or "exile it" in effect
                    or not all(_MANA_COST_RE.fullmatch(c) for c in parts)):
                continue
            symbols = re.findall(r"\{([^}]+)\}", cost)
            pump = re.search(r"gets \+(\d+)/", effect)
            total = re.search(r"total power (\d+) or greater", effect)
            out["unwall"] = {
                "who": "all" if "creatures you control with defender" in effect else "one" if "target creature" in effect else "self",
                "mana": sum(int(x) if x.isdigit() else 1 for x in symbols if x not in ("t", "q")),
                "pips": {col.upper(): symbols.count(col) for col in "wubrg" if col in symbols},
                "pump": int(pump.group(1)) if pump else 0, "total": int(total.group(1)) if total else 0,
                "toughness": bool(hits), "haste": "gains haste" in effect}
            continue
        if passes:
            who = next((rule for start, rule in _PAST_DEFENDER_WHO if ln.startswith(start)), None)
            if who and not triggered and "as long as" not in ln:
                out["walls_attack"] = who
            elif "equipped creature has defender, it can attack" in ln:
                out["gear_walls"] = True
            elif "~" in ln:
                out["own_attack"] = next((cond for rx, cond in _OWN_PASS if re.search(rx, ln)), out["own_attack"])
        if hits and not triggered and "until end of turn" not in ln and "this turn" not in ln:
            head = ln[:hits.start()]
            if "creature you control with toughness greater than its power" in head:
                out["toughness_hits"] = "bigger"
            elif "creature you control with defender" in head:
                out["toughness_hits"] = "defender"
            elif re.search(r"(?:^|, )each creature(?: you control)? $", head):
                out["toughness_hits"] = "all"
            elif head.strip() == "~":
                out["toughness_hits"] = "self"
            elif "equipped creature's toughness is greater than its power" in head:
                out["gear_toughness"] = "bigger"
            elif re.match(r"enchanted creature gets \+\d+/\+\d+ and $", head):
                out["gear_toughness"] = "all"
    return out


_DEVOTION_GATE_RE = re.compile(r"as long as your devotion to (\w+)(?: and (\w+))? is less than (\w+), ~ isn't a creature")
_QUOTED_OR_REMINDER_RE = re.compile(r'"[^"]*"|\([^)]*\)')


_GRANT_WALKERS_RE = re.compile(r"^(?:other )?planeswalkers you control have (.*)")
_GRANTED_ABILITY_RE = re.compile(r'"\[([+\u2212\-]?\d+)\]: ([^"]+)"')
_EMPOWER_RE = re.compile(r"\bempower jace (\d+)")


def _jace_token() -> dict:
    """The planeswalker "empower Jace" makes: surveil 1 (not followed) and [-3]: draw a card."""
    face = SimpleNamespace(name="Jace token", type_line="Token Planeswalker \u2014 Jace", cmc=0, mana_cost="")
    return {"name": face.name, "type_line": face.type_line, "devo": {}, "pips": {}, "mv": 0, "creature": False, "permanent": True,
            "kind": "spell", "is_token": True, "profile": _profile(face, {"oracle_text": "[\u22123]: Draw a card."}, {})}


def _extra_combat(ln: str, activated: bool, triggered: bool, is_permanent: bool) -> dict | None:
    """An additional combat phase, when its condition is one a goldfish can meet. `when`: "paid" (activated, as often as
    the mana allows), "now" (a spell or enters trigger: that turn only), "attack" (every turn you attack), "self" (every
    turn this creature attacks; nobody blocks, so connecting is the same thing). Conditions that need blockers, damage
    taken, deaths, certain board states or an opponent attacking give nothing."""
    ln = _QUOTED_OR_REMINDER_RE.sub("", ln) if not ln.startswith("[") else ln
    if not _ADDITIONAL_COMBAT_RE.search(ln) and "additional combat phases" not in ln:
        return None
    count = 2 if "two additional combat phases" in ln else 1
    pay = re.search(r"you may pay ((?:\{[^}]+\})+)", ln)
    cost = sum(int(x) if x.isdigit() else 1 for x in re.findall(r"\{([^}]+)\}", pay.group(1))) if pay else 0
    if activated:  # "{3}{R}{R}: untap all creatures you control. After this phase, there is an additional combat phase"
        cost = sum(int(x) if x.isdigit() else 1 for x in re.findall(r"\{([^}]+)\}", ln.split(":")[0]))
        return {"cost": cost, "repeat": True, "when": "paid", "count": count, "solo": False}
    if "prevent all combat damage" in ln or "remove all attacking creatures" in ln or "only land creatures" in ln:
        return None
    if not is_permanent or re.match(r"when(?:ever)? ~ enters,", ln):
        when = "now"
    elif re.match(r"whenever you attack, if it's the first combat phase", ln):
        when = "attack"
    elif re.match(r"whenever ~ (?:attacks(?: for the first time each turn)?,|deals combat damage to a player)", ln):
        if " if " in ln.split(",", 1)[1].split(".")[0] and not re.search(r"first combat phase|most life|you may pay|if you do", ln):
            return None
        when = "self"
    else:
        return None
    solo = when == "self" and bool(re.search(r"untap (?:it|him|her|~)\b|untap one or two", ln))
    return {"cost": cost, "repeat": False, "when": when, "count": count, "solo": solo}


_MODE_HEADER_RE = re.compile(r"choose (one or both|one or more|any number|up to (?:one|two|three)|one|two|three)\b[^.\u2022]*\u2014\s*$")


def _mode_score(text: str) -> float:
    """How much a mode of a "choose one" card is worth to the clock: damage to opponents first, then bodies, cards, mana and counters."""
    body = re.sub(r"^[a-z' ]{2,24} \u2014 (?:(?:\{[^}]+\})+ \u2014 )?", "", text.lstrip("\u2022 "))
    e = _effects_in(body)
    score = 3 * e["each"] + 2 * e["one"] + 2.5 * e["draw"] + 0.7 * e["pump"] + 1.5 * bool(e["counters"]) + 1.5 * e["treasure"] + 2 * (e["land_fetch"] + e["land_hand"])
    for token in e["tokens"]:
        score += token[0] * (token[1] + 1)
    if re.search(r"search your library for (?:a|up to \w+) basic land|\badd \{", body):
        score += 3
    if re.search(r"return target [^.]* from your graveyard", body):
        score += 2
    if re.search(r"\b(?:destroy|exile|fights?|counter target)\b", body):
        score += 1
    if "create a token that's a copy of target creature you control" in body:
        score += 3
    score -= 2 * e["discard"]  # "discard a card, then draw a card" gains nothing: a body or a counter is worth more
    return score + 0.1


_TRIGGER_MODES_RE = re.compile(r"^(?:[a-z' ]{3,24} \u2014 )?((?:whenever|at the beginning|when ~ dies)\b[^\u2014\u2022]*?), choose one\b[^\u2022]*?(?:\u2014|instead\.)\s*$")


def _merge_modes(lines: list[str]) -> list[str]:
    """"Whenever ..., choose one": the trigger is read with its best mode, as one sentence."""
    out, i = [], 0
    while i < len(lines):
        head = _TRIGGER_MODES_RE.match(lines[i])
        block = []
        j = i + 1
        while head and j < len(lines) and lines[j].startswith("\u2022"):
            block.append(lines[j])
            j += 1
        best = max((m for m in block if " if you control " not in m), key=_mode_score, default=None) or max(block, key=_mode_score, default=None)
        if best is None or _mode_score(best) <= 0.1:
            out.append(lines[i])
            i += 1
            continue
        said = re.sub(r"^[a-z' ]{2,24} \u2014 ", "", best.lstrip("\u2022 "))
        if any("put a +1/+1 counter on ~" in m for m in block) and any("remove a counter from a creature you control. if you do, draw a card" in m for m in block):
            said = "take turns growing and drawing."  # Mister Hyde: one upkeep feeds the next
        if any("create a 3/3 green raccoon creature token if you control a creature with power 4 or greater" in m for m in block):
            said = "take a raccoon with something big, else a counter."  # Sylvan Scavenging
        if "at random" in lines[i] and any("bloody mary" in m for m in block):
            said = "play one of the faces at random."  # Typhoid Mary
        if any("create a 1/1 white soldier creature token" in m for m in block) and any("on each of up to two soldiers" in m for m in block):
            said = "muster the program."  # SOLDIER Military Program: both with a commander out
        out.append(f"{head.group(1)}, {said}")
        i = j
    return out


_ARTIFACT_LINES = (  # abilities that make something an artifact (or an artifact a creature) without anything entering
    (r"^\{t\}: target nonland permanent becomes an artifact in addition to its other types until end of turn\.?$", "art_lender"),  # Liquimetal Torque
    (r"^(?:2\+ \| )?at the beginning of combat on your turn, up to one other target artifact you control becomes an artifact creature with base power and toughness 2/2 and gains flying until end of turn\.?$", "art_flyer"),
    (r"^\{1\}, \{t\}: target artifact you control becomes a copy of a second target artifact you control until end of turn, except it isn't legendary\.", "art_mimic"),  # Shuri
    (r"^creatures you control with \+1/\+1 counters on them are artifacts in addition to their other types\.?$", "flesh"),
    (r"^whenever you cast a noncreature spell, if at least four mana was spent to cast it, ~ becomes an artifact creature until end of turn\.?$", "cast_crews"),  # The Prima Vista
    (r'^artifacts you control are foods in addition to their other types and have "\{2\}, \{t\}, sacrifice (?:~|this artifact): you gain 3 life\."$', "food_ping"),  # Ragost
    (r"^\{1\}, \{t\}, sacrifice a food: ~ deals 3 damage to each opponent\.?$", "food_burn"),
    (r"^at the beginning of each end step, if you gained life this turn, untap ~\.?$", "food_untap"),
    (r"^nonartifact creatures get -1/-1\.?$", "flesh_weak"),
)


_IT = r"(?:~|this (?:artifact|creature|enchantment|spacecraft|land|saga))"
_HIVE_FLAGS = (  # lines that only switch something on: (pattern, key in profile["hive"], value)
    (r"^artifact creatures you control have \"\{t\}: add \{c\}\. spend this mana only to cast an artifact spell or activate an ability of an artifact source\.\"$", "bot_mana", True),  # Ambulatory Reactor
    (r"^if one or more charge counters would be put on an artifact you control, that many plus one charge counters are put on it instead\.?$", "charge_plus", True),  # Optimization Annex
    (r"^whenever you cast an artifact spell, put a charge counter on " + _IT + r"\.?$", "cast_charge", "artifact"),  # Maturation Chamber
    (r"^\{4\}, \{t\}: create a 1/1 colorless borg artifact creature token for each charge counter on " + _IT, "charge_army", True),
    (r"^whenever you cast a spell of the chosen type, put a charge counter on " + _IT + r"\.?$", "cast_charge", "chosen"),  # Door of Destinies
    (r"^creatures you control of the chosen type get \+1/\+1 for each charge counter on " + _IT, "door", True),
    (r"^" + _IT + r" enters with two charge counters on it\.?$", "enter_charge", 2),
    (r"^" + _IT + r" enters with x charge counters on it\.?$", "enter_charge", "x"),  # Astral Cornucopia
    (r"^\{t\}: choose a color\. add one mana of that color for each charge counter on [^.]+\. spend this mana only to cast your commander\.?$", "commander_charges", True),  # Queen's Diamond
    (r"^\{t\}: choose a color\. add one mana of that color for each charge counter on [^.]+\.?$", "charge_taps", True),
    (r"^artifact spells you cast have replicate \{2\}\{u\}", "replicate", True),  # Hugh
    (r"^when ~ enters and at the beginning of your first main phase, the next artifact creature spell and the next spacecraft spell you cast this turn have undaunted", "undaunted", True),  # Vox
    (r"^whenever you tap a permanent for \{c\}, add an additional \{c\}\.?$", "monument", True),  # Forsaken Monument
    (r"^players can't activate planeswalkers' loyalty abilities\.?$", "no_loyalty", True),  # The Immortal Sun
    (r"^untap all artifacts you control during each other player's untap step\.?$", "clock", True),  # Unwinding Clock
    (r"^\{1\}, sacrifice an artifact creature: draw a card\.?$", "bot_sac", True),  # Reclamation Specialist
    (r"^whenever a nontoken artifact you control enters, put a quest counter on " + _IT + r"\. create a 1/1 colorless borg artifact creature token\. if " + _IT + r" has six or more quest counters on it, create two of those tokens instead\.?$", "quest", True),  # Conquest Mission
    # what watches for a sacrifice, or for a land reaching the graveyard
    (r"^whenever you sacrifice a land, each opponent loses 2 life\.?$", "sac_drain", True),  # Hearthhull
    (r"^whenever you sacrifice a land, create a tapped 4/4 green beast creature token and untap ~\.?$", "sac_beast", True),  # Baloth Prime
    (r"^whenever you sacrifice a land, create a tapped token that's a copy of ~ if seven or more land cards are in your graveyard\. otherwise, create a tapped 1/1 black insect creature token with flying\.?$", "sac_swarm", True),
    (r"^whenever you sacrifice another nontoken permanent during your turn, put a number of \+1/\+1 counters equal to ~'s power on up to one other target creature\.?$", "sac_szarel", True),
    (r"^whenever you sacrifice a nontoken permanent, exile the top card of your library\.?$", "sac_exile", True),  # Evendo Brushrazer
    (r"^during your turn, as long as you've sacrificed a nontoken permanent this turn, you may play cards exiled with ~\.?$", "sac_play", True),
    (r"^\{t\}, sacrifice a land: add \{r\}\{r\}\.?$", "land_for_mana", True),
    (r"^whenever you sacrifice a permanent, put a \+1/\+1 counter on ~ and draw a card\.?$", "sac_feast", True),  # Korvold
    (r"^whenever you sacrifice a permanent, put a \+1/\+1 counter on ~\.?$", "sac_juri", True),
    (r"^whenever ~ enters or attacks, sacrifice another permanent\.?$", "must_sac", True),
    (r"^whenever a player sacrifices another permanent, put a \+1/\+1 counter on each creature you control\.?$", "sac_mazirek", True),
    (r"^whenever a player sacrifices a permanent, ~ deals 1 damage to any target\.?$", "sac_devil", True),  # Mayhem Devil
    (r"^whenever you sacrifice a clue, put a \+1/\+1 counter on ~\.?$", "sac_clue", True),  # Tireless Tracker
    (r"^whenever a land you control is put into a graveyard from the battlefield, create a 5/3 green elemental creature token\.?$", "land_titania", True),
    (r"^whenever one or more land cards are put into your graveyard from anywhere, draw a card\.?$", "land_gitrog", True),
    (r"^whenever a land card is put into a graveyard from anywhere, you may pay \{g\}\{g\}\. if you do, return this card from your graveyard to your hand\.?$", "land_vine", True),
    (r"^when ~ is put into a graveyard from the battlefield, for each hatchling counter on it, create a 1/1 black insect creature token with flying\.?$", "hatchery", True),
    (r"^at the beginning of your upkeep, sacrifice ~ unless you sacrifice a land\.?$", "upkeep_land", True),  # The Gitrog Monster
    (r"^once during each of your turns, you may cast a permanent spell from your graveyard by sacrificing a land in addition to paying its other costs\.?$", "yard_cast", True),
    (r"^you may play lands from the top of your library\.?$", "top_lands", True),
    (r"^coven \u2014 as long as you control three or more creatures with different powers, you may cast creature spells from the top of your library\.?$", "coven", True),
    (r"^each creature you control gets \+1/\+0 for each time it has attacked this turn\.?$", "moraug_grow", True),
    (r"^landfall \u2014 whenever a land you control enters, if it's your main phase, there's an additional combat phase after this phase\. at the beginning of that combat, untap all creatures you control\.?$", "moraug_combat", True),
    (r"^\{1\}\{g\}, return two lands you control to their owner's hand: return this card from your graveyard to your hand\.?$", "regrow_lands", (2, True)),  # Multani
    (r"^\{2\}\{c\}, sacrifice a land: return this card from your graveyard to your hand\.?", "regrow_sac", (3, True)),  # World Breaker
    (r"^\{1\}\{g\}: return target basic land card from your graveyard to your hand\.?$", "groundskeeper", True),
    (r"^\{g\}, discard a land card: you gain 3 life\.?$", "land_life", True),  # Soul of Windgrace
    (r"^\{1\}\{r\}, discard a land card: draw a card\.?$", "land_loot", True),
    (r"^\{2\}\{b\}, discard a land card: ~ gains indestructible until end of turn\. tap it\.?$", "land_shield", True),  # Soul of Windgrace
    # collection batch D
    (r"^\{1\}: add one mana of any color\. ~ becomes that color until end of turn\. activate only once each turn\.?$", "filter_one", True),
    (r"^creatures with power less than ~'s power can't block it\.?$", "formation", True),
    (r"^repartee \u2014 whenever you cast an instant or sorcery spell that targets a creature, return target creature card from your graveyard to the battlefield\.?$", "necroscribe", True),
    (r"^whenever you activate a boast ability, put a \+1/\+1 counter on ~\.?$", "raider", True),
    (r"^you may play lands and cast spells from the top of your library\.?$", "future_sight", True),
    (r"^as long as you have an enduring story, creatures you control get \+1/\+1\.?$", "fili", True),
    (r"^(?:the allagan eye \u2014 )?whenever one or more other creatures and/or artifacts you control die, draw a card\. this ability triggers only once each turn\.?$", "tia", True),
    (r"^whenever ~ attacks, choose up to one other target creature you control\. its base power and toughness become equal to ~'s power and toughness until end of turn\.?$", "galion", True),
    (r"^whenever the ring tempts you, if you chose a creature other than ~ as your ring-bearer, draw a card\.?$", "gandalf_ring", True),
    (r"^\{6\}: ~'s owner shuffles (?:him|~) into their library and draws three cards\.?$", "wanderer", True),
    (r"^\{t\}: exile target card from a graveyard\.?$", "vacuum", True),
    (r"^\{6\}, \{t\}, sacrifice ~: put each creature card exiled with ~ onto the battlefield under your control with a flying counter on it\. each of them is a 1/1 spirit in addition to its other types\. activate only as a sorcery\.?$", "vacuum_back", True),
    (r"^players can't gain life\.?$", "no_gain", True),
    (r"^whenever ~ enters or attacks, look at the top six cards of your library\. you may put any number of equipment cards from among them onto the battlefield\. put the rest on the bottom of your library in a random order\. when you put one or more equipment onto the battlefield this way, you may attach one of them to a samurai you control\.?$", "gilgamesh", True),
    (r"^at the beginning of each upkeep, if you're the monarch, create a (?:ginger|~)brute token\.?$", "gingerbrutes", True),
    (r"^(?:survival \u2014 )?at the beginning of your second main phase, if ~ is tapped, draw a card if you control a glimmer creature\. if you don't control a glimmer creature, create a 1/1 white glimmer enchantment creature token\.?$", "glimmer", True),
    (r"^whenever ~ becomes blocked by a creature, that creature's controller loses 2 life and you gain 2 life\.?$", "gloom", True),
    (r"^whenever you sacrifice a blood token, you gain 1 life\.?$", "guest", True),
    (r"^at the beginning of your first main phase, add \{r\}\{r\}\.?$", "gloin", True),
    (r"^whenever you cast a spell that targets ~, draw a card\.?$", "rhino", True),
    (r"^whenever ~ becomes blocked, (?:it|~) deals 1 damage to target creature blocking it\.?$", "javelineer", True),
    (r"^\{2\}\{b\}\{r\}, \{t\}, sacrifice ~: put two \+1/\+1 counters on target goblin or orc you control\. activate only as a sorcery\.?$", "goblin_town", True),
    (r"^whenever another creature you control dies, if it had a \+1/\+1 counter on it, put a \+1/\+1 counter on ~\.?$", "grakmaw", True),
    (r"^\{8\}: until end of turn, ~ gets \+1/\+1 for each permanent card in your graveyard\.?$", "ochu", True),
    (r"^if a creature you control would deal damage to a permanent or player, it deals double that damage instead\.?$", "violence", True),
    (r"^\{w\}\{w\}\{b\}, \{t\}, sacrifice ~ and a creature you control: create a 4/4 white angel warrior creature token with flying and vigilance\. activate only as a sorcery\.?$", "starnheim", True),
    (r"^whenever ~ attacks, discard a card\. then draw a card for each card you've discarded this turn\.?$", "revenant", True),
    (r"^whenever ~ attacks, you may pay \{3\}\{b\}\. when you do, return target creature card from your graveyard to the battlefield tapped and attacking with a finality counter on it\.?$", "reaper", True),
    (r"^as long as it's your turn and you control an army, ~ is an artifact creature\.?$", "grond", True),
    (r"^at the beginning of your first main phase, you may blight 2\. if you don't, you lose 3 life\.?$", "gutsplitter", True),
    (r"^(?:web support \u2014 )?\{2\}\{g\}, \{t\}: put a \+1/\+1 counter on target spider\. activate only as a sorcery\.?$", "chair", True),
    (r"^whenever ~ attacks, until end of turn, you may look at the top card of your library any time and you may play cards from the top of your library\. if you cast a spell this way, pay life equal to its mana value rather than pay its mana cost\.?$", "gwenom", True),
    (r"^as long as ~ is on the battlefield, you may cast knight spells from your graveyard\.?$", "haakon", True),
    # collection batch C
    (r"^\{7\}, \{t\}: search your library for a colorless creature card, reveal it, put it into your hand, then shuffle\.?$", "ugin_search", True),
    (r"^12\+ \| \{g\}, \{t\}: add \{g\} for each creature you control\.?$", "evendo", True),
    (r"^\{3\}, \{t\}: double the amount of each type of unspent mana you have\.?$", "cube", True),
    (r"^\{2\}, \{t\}: search your library for a card named dragonstorm globe or boulderborn dragon, reveal it, put it into your hand, then shuffle\.?$", "forecaster", True),
    (r"^when ~ dies, return target creature card with mana value 2 or less from your graveyard to the battlefield\.?$", "dead_driver", True),
    (r"^whenever ~ enters or attacks, put a hone counter on each equipment you control\.?$", "hone", True),
    (r"^whenever ~ attacks, each equipped attacking creature gains double strike until end of turn\.?$", "dain_ds", True),
    (r"^\{1\}, \{t\}: copy target activated or triggered ability you control from a creature source\. you may choose new targets for the copy\.?$", "echo", True),
    (r"^\{2\}\{w\}, sacrifice three other creatures: exile ~, then return it to the battlefield transformed under its owner's control\. activate only as a sorcery\.?$", "norn_turn", True),
    (r"^whenever ~ or another creature you control enters, scry 1\. if this is the second time this ability has resolved this turn, the ring tempts you\.?$", "elrond_ring", True),
    (r"^\{5\}\{u\}\{u\}: exile up to two other target nonland permanents you control\. return those cards to the battlefield under their owner's control at the beginning of the next end step\.?$", "elrond_moon", True),
    (r"^when ~ dies, non-elf creatures get -3/-3 until end of turn\.?$", "dreadlord", True),
    (r"^when ~ dies, if it was a creature, return it to the battlefield under its owner's control\. it's an enchantment\.?", "stays_enchantment", True),
    (r"^\{x\}, \{t\}: put a \+1/\+1 counter on target creature with power x\. activate only as a sorcery\.?$", "basin", True),
    (r"^(?:metalcraft \u2014 )?~ has protection from each color as long as you control three or more artifacts\.?$", "etched", True),
    (r"^\{g\}, sacrifice a creature: reveal cards from the top of your library until you reveal a creature card\. put that card into your hand and the rest on the bottom of your library in a random order\.?$", "leap", True),
    (r"^at the beginning of your end step, if there are six or more permanent cards in your graveyard, transform ~\.?$", "exdeath", True),
    (r"^when ~ enters or leaves the battlefield, exile the top card of your library\. until end of turn, you may play that card\.?$", "synth", True),
    (r"^(?:delirium \u2014 )?whenever a source you control deals noncombat damage to an opponent, if there are four or more card types among cards in your graveyard, ~ deals that amount of damage to target creature that player controls\.?$", "fear_burn", True),
    (r"^(?:delirium \u2014 )?whenever ~ attacks for the first time each turn, if there are four or more card types among cards in your graveyard, untap target creature\. after this phase, there is an additional combat phase\.?$", "fomo", True),
    (r"^when enchanted creature dies, return that card to the battlefield tapped under its owner's control\.?$", "ferocity", True),
    (r"^\{r\}, \{t\}: ~ loses this ability and becomes a creature enchantment that reads \"enchanted creature gains flanking\" instead of a creature\. move ~ onto target creature\. you may pay \{r\} to end this effect\.?$", "licid", True),
    (r"^when ~ enters and whenever you cast a spell with mana value 4 or greater, you may discard a card\. if you do, draw a card\.?$", "cinder", True),
    (r"^whenever you sacrifice another creature, you gain 1 life and scry 1\.?$", "fleshtaker", True),
    (r"^enchanted creature has (?:flying|~ing) and \"whenever ~ deals combat damage to a player, venture into the dungeon\.\"\.?$", "fly_aura", True),
    (r"^at the beginning of combat on your turn, if you've completed a dungeon, up to one target creature becomes a bird with base power and toughness 1/1 and flying until end of turn\.?$", "bird_maker", True),
    # collection batch B
    (r"^~ enters with a shield counter on (?:him|her|it)\.?", "shield_counter", True),
    (r"^tap seven untapped officers you control: search your library for a spacecraft card, put it onto the battlefield with seven charge counters on it, then shuffle\.?$", "picard", True),
    (r"^whenever you sacrifice a treasure, ~ gets \+1/\+0 until end of turn\.?$", "lannery", True),
    (r"^power-up \u2014 \{5\}\{w\}\{w\}: put a \+1/\+1 counter and an indestructible counter on ~\.?", "marvel_up", True),
    (r"^to solve \u2014 three or more creatures attacked this turn\.?", "gateway", True),
    (r"^(?:darkness \u2014 )?whenever ~ deals damage, you lose that much life\. then if your life total is less than or equal to half your starting life total, untap ~ and transform it\.?$", "cecil", True),
    (r"^~ can't attack unless you control two or more other wolves\.?$", "warg_pack", True),
    (r"^whenever one or more birds you control attack, look at that many cards from the top of your library\. you may put one of them into your hand\. then put any number of land cards from among them onto the battlefield tapped and the rest into your graveyard\.?$", "choco", True),
    (r"^as long as ~ is equipped, if a triggered ability of ~ or an equipment attached to it triggers, that ability triggers an additional time\.?$", "cloud_double", True),
    (r"^when ~ dies, discard any number of cards, then draw that many cards plus one\.?$", "colossus", True),
    (r"^repartee \u2014 whenever you cast an instant or sorcery spell that targets a creature, exile up to one target creature\. return that card to the battlefield under its owner's control at the beginning of the next end step\.?$", "banish_repartee", True),
    (r"^whenever ~ attacks, add \{r\} at the beginning of your next main phase this turn\.?$", "storm_mana", True),
    (r"^whenever a creature you control attacks, exile the top card of your library face down\.?$", "dots", True),
    (r"^\{1\}\{r\}, discard your hand, sacrifice ~: put all cards exiled with ~ into their owners' hands\.?$", "dots_cash", True),
    (r"^\{2\}\{u\}: target goblin, orc, or pirate can't be blocked this turn\.?$", "corsairs", True),
    (r"^whenever another villain you control enters, put a \+1/\+1 counter on ~\. (?:~|he) deals 2 damage to each opponent\. this ability triggers only once each turn\.?$", "crossbones", True),
    (r"^\{t\}: target creature you control that's attacking alone gets \+1/\+0 until end of turn\. you gain 1 life\.?$", "believers", True),
    (r"^whenever a face-down permanent you control enters and whenever ~ or another permanent you control is turned face up, put a \+1/\+1 counter on ~\.?$", "inspector", True),
    (r"^you may play historic lands and cast historic spells from the top of your library\.?", "skull_top", True),
    (r"^eerie \u2014 whenever an enchantment you control enters and whenever you fully unlock a room, ~ gains lifelink until end of turn\.?$", "eerie_link", True),
    (r"^whenever enchanted creature deals damage to an opponent, you may draw a card\.?$", "curiosity", True),
    (r"^survival \u2014 at the beginning of your second main phase, if ~ is tapped, you may search your library for a card, put it into your graveyard, then shuffle\.?$", "entomb_second", True),
    (r"^(?:radar sense \u2014 )?you may look at the top card of your library any time\.?$", "look_top", True),
    (r"^whenever you attack, you may exile the top card of your library\. if that card is a hero card, ~ gets \+2/\+1 until end of turn\. you may play that card this turn\.?$", "daredevil", True),
    (r"^~ gets \+2/\+0 for every seven cards in your graveyard\.?$", "yard_sevens", True),
    (r"^at the beginning of combat on your turn, if two or more creatures died this turn, return (?:this card|~) from your graveyard to the battlefield\.?$", "phoenix_back", True),
    (r"^whenever you attack with creatures with total power 12 or greater for the first time each turn, untap all attacking creatures\. after this phase, there is an additional combat phase\.?$", "wereworm", True),
    (r"^at the beginning of combat on your turn, another target creature you control gets \+1/\+1 until end of turn\. if you've scried or surveilled this turn, put a \+1/\+1 counter on that creature instead\.?$", "futurescribe", True),
    (r"^whenever you cast a spell of the chosen color, you gain 1 life\.?$", "mare", True),
    (r"^\{4\}\{w\}\{w\}, \{t\}: exile ~, then return it to the battlefield transformed under its owner's control\. activate only as a sorcery\.?$", "dion", True),
    (r"^whenever an artifact is put into a graveyard from the battlefield, you may have target opponent lose 1 life\.?$", "vault_disciple", True),
    (r"^at the beginning of the upkeep of enchanted creature's controller, that player may pay \{1\}\{b\}\. if the player does, untap that creature\.?$", "dance_wake", True),
    (r"^enchanted creature gets \+1/\+1 and doesn't untap during its controller's untap step\.?$", "dance_hold", True),
    # collection batch A
    (r"^(?:survival \u2014 )?at the beginning of your second main phase, if ~ is tapped, put a flying counter on it\. this ability triggers only once\.?$", "survival_fly", True),
    (r"^when enchanted creature dies, return (?:this card|~) to its owner's hand\.?$", "destiny", True),
    (r"^whenever ~ becomes blocked, untap each creature you control\. after this phase, there is an additional combat phase\.?$", "anzrag_block", True),
    (r"^\{3\}\{r\}\{r\}\{g\}\{g\}: ~ must be blocked each combat this turn if able\.?$", "anzrag_lure", True),
    (r"^whenever a modified creature you control deals combat damage to a player, exile the top card of your library\. you may play that card this turn\.?", "arana", True),
    (r"^when a non-angel creature you control dies, transform ~ at the beginning of the next upkeep\.?$", "avacyn_falls", True),
    (r"^demons you control have menace, lifelink, and haste\.?$", "demon_lord", True),
    (r"^(?:starscourge \u2014 )?at the beginning of combat on your turn, exile up to one target creature card from a graveyard\. if you exiled a card this way, create a token that's a copy of that card, except it's a 5/5 black demon\.?$", "starscourge", True),
    (r"^prevent all combat damage that would be dealt to ~ by creatures blocking it\.?$", "block_proof", True),
    (r"^~ has vigilance as long as you control a gate\.?$", "gate_vigil", True),
    (r"^whenever another nontoken creature you control enters, untap ~\.?$", "arni", True),
    (r"^nontoken creatures you control are forest lands in addition to their other types\.?", "ashaya", True),
    (r"^whenever equipped creature attacks, choose up to one target creature\. that creature can't be blocked this turn and has base power and toughness 1/1 until end of turn\.?$", "microsizer", True),
    (r"^whenever ~ or another dwarf you control enters, you may discard your hand\. draw x cards, where x is the number of cards discarded this way\. if you have an enduring story, ~ deals x damage to each opponent\.?$", "balin", True),
    (r"^\{x\}\{x\}\{b\}, \{t\}: amass orcs x\. activate only if a creature died this turn\.?$", "barad", True),
    (r"^boast \u2014 exile any number of black cards from your graveyard with fifteen or more black mana symbols among their mana costs: copy those exiled cards\. you may cast up to three of the copies without paying their mana costs\.?$", "zemo", True),
    (r"^whenever a token you control enters, you gain 1 life if this is the first time this ability has resolved this turn\. if it's the second time, draw a card\. if it's the third time, put a \+1/\+1 counter on each creature you control\.?$", "belladonna", True),
    (r'^\{5\}\{g\}\{g\}: ~ becomes a bear creature in addition to its other types and gains "~\'s power and toughness are each equal to the number of lands you control\."\.?$', "beorn", True),
    (r"^whenever one or more \+1/\+1 counters are put on ~, add one mana of any color\.?$", "berta_mana", True),
    (r"^\{x\}, \{t\}: create a 0/0 green and blue fractal creature token and put x \+1/\+1 counters on it\.?$", "fractal_x", True),
    (r"^as long as you have an enduring story, if a triggered ability of a dwarf you control triggers, that ability triggers an additional time\.?$", "bifur", True),
    (r"^sacrifice a food: until end of turn, target creature you control assigns combat damage equal to its toughness rather than its power\.?$", "pony", True),
    (r"^whenever a creature you control attacks alone, it gains first strike and menace until end of turn\.?$", "alone_edge", True),
    (r"^whenever ~ deals combat damage to a player, that player exiles cards from the top of their library until they exile a nonland card\. you may put a \+1/\+1 counter on ~\. if you don't, you may cast the exiled nonland card until end of turn and mana of any type can be spent to cast that spell\.?$", "spy", True),
    (r'^equipped creature has "\{t\}, sacrifice (?:blazing torch|~|this equipment): (?:blazing torch|~|this equipment) deals 2 damage to any target\."\.?$', "torch", True),
    (r"^~ has first strike as long as it's attacking\.?$", "fs_attacking", True),
    (r"^at the beginning of each end step, if an opponent lost 2 or more life this turn, you may put a quest counter on ~\.?", "ascension", True),
    (r"^whenever a card is put into an opponent's graveyard from anywhere, if ~ has three or more quest counters on it, you may have that player lose 2 life\. if you do, you gain 2 life\.?$", "ascension_drain", True),
    (r"^whenever you cast a spell, if that spell was kicked, ~ gets \+1/\+1 and gains menace until end of turn\.?$", "kick_pump", True),
    (r"^~ doesn't untap during your untap step unless you have an enduring story\.?$", "slumber", True),
    (r"^as long as enchanted permanent is a creature, it gets \+1/\+1 for each creature and/or vehicle you control\.?$", "born", True),
    (r"^whenever a creature you control enters, you may pay \{1\}\. if you do, attach ~ to that creature\.?$", "wings", True),
    (r"^\{2\}: until end of turn, equipped creature gets \+x/\+0, where x is the number of times this ability has resolved this turn\.?$", "cudgels", True),
    (r"^\{4\}\{b\}\{g\}, \{t\}, sacrifice ~: create a number of 1/1 black and green insect creature tokens with flying equal to the number of card types among cards in your graveyard\.?$", "broodspin", True),
    (r"^\{3\}, \{t\}, sacrifice an artifact or discard a nonland card: ~ deals 2 damage to any target\.?$", "bullseye", True),
    (r"^(?:this creature|~) enters with a \+1/\+1 counter on it if a creature died this turn\.?$", "died_counter", True),
    # the Turtle deck
    (r"^whenever a token you control enters, you may put a \+1/\+1 counter on each creature you control\. do this only once each turn\.?$", "leo_tokens", True),
    (r"^whenever a mutant, ninja, or turtle you control enters, investigate\.?", "april", True),
    (r"^whenever (?:~|baxter) enters or attacks, each creature you control with a counter on it gains flying until end of turn\.?$", "baxter", True),
    (r"^whenever ~ attacks, double the number of \+1/\+1 counters on it\.?$", "double_attack", True),
    (r"^whenever you put one or more \+1/\+1 counters on a creature you control, (?:~|casey jones) deals that much damage to target opponent\.?$", "casey", True),
    (r"^if damage would be dealt to another creature you control, prevent that damage\. put a \+1/\+1 counter on that creature for each 1 damage prevented this way\.?$", "vigor", True),
    (r"^when (?:~|vigor) is put into a graveyard from anywhere, shuffle it into its owner's library\.?$", "vigor_back", True),
    (r"^whenever one or more mutants, ninjas, and/or turtles you control deal combat damage to a player, put a \+1/\+1 counter on each of those creatures and draw a card\.?$", "half_shell", True),
    (r"^if a player drawing a card causes a triggered ability of a permanent you control to trigger, that ability triggers an additional time\.?$", "krang_double", True),
    (r"^if one or more tokens would be created under your control, those tokens plus a mutagen token are created instead\.?$", "donatello", True),
    (r"^double all damage that creatures you control with counters on them would deal\.?$", "raph_double", True),
    (r"^whenever (?:~|rat king) or another nontoken creature you control leaves the battlefield, create a 1/1 black (?:rat|~) creature token\.?$", "ratking", True),
    (r"^\{2\}, sacrifice a token: draw a card\.?$", "ratking_draw", True),
    (r"^whenever ~ deals combat damage to a player, create a mutagen token\.?", "rodney", True),
    (r"^whenever (?:~|splinter) or another nontoken creature you control leaves the battlefield, create a mutagen token\.?", "splinter", True),
    (r"^whenever another nontoken creature you control leaves the battlefield, put a \+1/\+1 counter on ~ and create a treasure token\. this ability triggers only once each turn\.?$", "tokka", True),
    (r"^whenever (?:~|shredder) attacks a player, for each other opponent, create a token that's a copy of (?:~|shredder) tapped and attacking that player, except it isn't legendary\. sacrifice those tokens at end of combat\.?$", "shredder_copies", True),
    (r"^\{2\}\{r\}, \{t\}, sacrifice an artifact: create a token that's a copy of another target creature you control, except it isn't legendary\. it gains haste\. sacrifice it at the beginning of the next end step\.?$", "tempestra", True),
    (r"^\{1\}: choose target creature with a counter on it\. when that creature dies this turn, return that card to its owner's hand\.?$", "forever", True),
    (r"^\{2\}, \{t\}, sacrifice a token: double the number of each kind of counter on target creature\.?$", "arcade", True),
    (r"^each creature you control enters with an additional \+1/\+1 counter on it for each mana from an artifact source spent to cast it\.?$", "coin", True),
    (r"^\{2\}\{w\}\{u\}\{b\}\{r\}\{g\}, \{t\}, sacrifice ~: target player gains 3 life and draws a card\. each of your opponents discards a card\. ~ deals 3 damage to any target\. put three \+1/\+1 counters on up to one target creature\.?$", "everything_pizza", True),
    (r"^whenever equipped creature deals combat damage to a player, you may sacrifice it\. if you do, draw cards equal to its power\.?$", "chopper", True),
    (r"^whenever (?:~|this vehicle) deals combat damage to a player, mill four cards\. you may put a permanent card from among them onto the battlefield\.?$", "mole", True),
    (r"^\{5\}, \{t\}: create a 1/1 black rat creature token for each opponent you have\.?$", "big_apple", True),
    (r"^\{2\}, \{t\}: target creature you control with a counter on it gains lifelink until end of turn\.?$", "hideout", True),
    (r"^\{3\}, \{t\}: target ninja or turtle can't be blocked this turn\.?$", "lair_slip", True),
    (r"^at the beginning of your end step, draw a card if you control a creature with the greatest power among creatures on the battlefield\.?$", "high_score", True),
    (r'^enchanted creature has "whenever ~ attacks, double the number of \+1/\+1 counters on it\. then if it has power 10 or greater, draw a card\."\.?$', "level_up", True),
    (r"^at the beginning of your second main phase, create a food token\.?", "pizza_food", True),
    (r"^whenever ~ deals combat damage to a player, you may draw x cards, where x is the number of counters on ~\. if you do, you lose x life\.?$", "bebop", True),
    (r"^when ~ dies, create a number of 1/1 colorless robot artifact creature tokens equal to the number of \+1/\+1 counters on ~\.?$", "mouser", True),
    (r'^foods you control have "\{t\}, sacrifice (?:~|this artifact): add one mana of any color\."\.?$', "pizza_mana", True),
    # the Necron deck (its abilities carry printed names)
    (r"^(?:[a-z' -]{3,40} \u2014 )?(?:~|this creature) can't be blocked\.?$", "wraith_form", True),
    (r"^(?:[a-z' -]{3,40} \u2014 )?at the beginning of combat on your turn, choose an opponent\.?$", "stalker_pick", True),
    (r"^(?:[a-z' -]{3,40} \u2014 )?whenever an artifact is put into a graveyard from the battlefield or is put into exile from the battlefield, put two \+1/\+1 counters on ~\.?$", "absorb", True),
    (r"^(?:[a-z' -]{3,40} \u2014 )?whenever ~ attacks, you may cast an artifact spell from your hand or graveyard by paying life equal to its mana value rather than paying its mana cost\.?$", "anrakyr", True),
    (r"^creatures you control are artifacts in addition to their other types\. the same is true for creature spells you control and creature cards you own that aren't on the battlefield\.?$", "all_artifact", True),
    (r"^whenever a land's ability causes you to add one or more mana of the chosen color, add an additional one mana of that color\.?$", "caged_mana", True),
    (r"^(?:[a-z' -]{3,40} \u2014 )?whenever another nontoken artifact creature or vehicle you control enters, draw a card\.?$", "spyder", True),
    (r"^(?:[a-z' -]{3,40} \u2014 )?when ~ deals combat damage to a player, you may pay \{3\} and sacrifice it\. if you do, choose a land you control\. then search your library for up to two basic land cards which have the same name as the chosen land, put them onto the battlefield tapped, then shuffle\.?$", "wraith", True),
    (r"^(?:[a-z' -]{3,40} \u2014 )?\{1\}, \{t\}, sacrifice another artifact: draw a card\.?$", "transmute", True),
    (r"^(?:[a-z' -]{3,40} \u2014 )?as long as you control your commander, activated abilities of cards in your graveyard cost \{2\} less to activate\. this effect can't reduce the mana in that ability's activation cost to less than one mana\.?$", "convergence", True),
    (r"^(?:[a-z' -]{3,40} \u2014 )?\{3\}, \{t\}: mill three cards\.?$", "mill_tap", True),
    (r"^equipped creature gets \+1/\+0 for each artifact you control\.?$", "plating", True),
    (r"^\{b\}\{b\}: attach ~ to target creature you control\.?$", "plating_move", True),
    (r"^\{1\}\{b\}, \{t\}: choose another target artifact creature you control\. when that creature dies this turn, return it to the battlefield tapped under your control\.?$", "cryptek", True),
    (r"^flashback\u2014sacrifice three creatures\.", "dread_back", True),
    (r"^(?:[a-z' -]{3,40} \u2014 )?whenever ~ becomes crewed, each artifact creature card in your graveyard gains unearth \{3\} until end of turn\.?$", "ghost_ark", True),
    (r"^(?:[a-z' -]{3,40} \u2014 )?~ can't be blocked except by six or more creatures\.?$", "six_block", True),
    (r"^(?:[a-z' -]{3,40} \u2014 )?\{t\}, sacrifice another creature: add an amount of \{b\} equal to the sacrificed creature's mana value\.?$", "szeras", True),
    (r"^(?:[a-z' -]{3,40} \u2014 )?whenever one or more artifact cards leave your graveyard, create two 2/2 black necron warrior artifact creature tokens\.?$", "phaeron", True),
    (r"^(?:[a-z' -]{3,40} \u2014 )?at the beginning of combat on your turn, another target artifact creature you control gets \+2/\+2 and gains menace until end of turn\.?$", "strategist", True),
    (r"^(?:[a-z' -]{3,40} \u2014 )?\{3\}\{b\}, sacrifice ~: return all legendary creature cards from your graveyard to your hand\.?$", "lychguard", True),
    (r"^you may cast artifact spells and colorless spells from the top of your library\.?$", "forge_top", True),
    (r"^\{t\}, pay 1 life: exile the top card of your library\.?$", "forge_dig", True),
    (r"^(?:[a-z' -]{3,40} \u2014 )?whenever ~ attacks, mill three cards\. for each creature card milled this way, create a 2/2 black necron warrior artifact creature token\.?$", "monolith", True),
    (r"^(?:[a-z' -]{3,40} \u2014 )?\{x\}, \{t\}, tap x untapped artifacts you control: target opponent loses x life\.?$", "overlord", True),
    (r"^at the beginning of your upkeep, put two eon counters on ~, then mill cards equal to the number of eon counters on it\.?$", "eons", True),
    (r"^if you would draw a card while your library has no cards in it, instead return a creature card from your graveyard to the battlefield\. if you can't, you lose the game\.?$", "eons_draw", True),
    (r"^(?:[a-z' -]{3,40} \u2014 )?whenever ~ or another nontoken artifact you control is put into a graveyard from the battlefield or is put into exile from the battlefield, target opponent loses 1 life and you gain 1 life\.?$", "psycho", True),
    (r"^whenever equipped creature dies, return that card to the battlefield under its owner's control at the beginning of the next end step\.?$", "orb", True),
    (r"^(?:[a-z' -]{3,40} \u2014 )?~ enters with a \+1/\+1 counter on it for each creature that died this turn\.?$", "death_counters", True),
    (r"^\{t\}: add three mana of any one color\. activate only if you control three or more lands with the same name\.?$", "sceptre", True),
    (r"^(?:[a-z' -]{3,40} \u2014 )?whenever ~ attacks, each opponent sacrifices a nonland permanent of their choice\.?$", "foe_sac", True),
    (r"^(?:[a-z' -]{3,40} \u2014 )?whenever an artifact you control enters, ~ gains first strike until end of turn\.?$", "thresher", True),
    (r"^you may cast (?:this card|~) from your graveyard\.?$", "recast_yard", True),
    (r"^whenever ~ deals combat damage to a player, that player loses life equal to the number of creatures they control unless they sacrifice a creature of their choice\.?$", "tomb_blade", True),
    (r"^\{2\}\{b\}\{b\}\{b\}, \{t\}, exile ~: mill four cards, then return a creature card from your graveyard to the battlefield\. activate only as a sorcery\.?$", "fortress", True),
    (r"^(?:[a-z' -]{3,40} \u2014 )?as long as ~ is on the battlefield, it has all activated abilities of all artifact cards in your graveyard\.?$", "trazyn", True),
    (r"^creatures attacking the last chosen player have menace\.?$", "stalker", True),
    # the Equipment deck
    (r"^whenever one or more creatures you control with power 7 or greater deal combat damage to a player, untap all creatures you control\. if it's the first combat phase of your turn, there is an additional combat phase after this phase\.?$", "tifa", True),
    (r"^(?:jump \u2014 )?during your turn, ~ has flying\.?$", "turn_flyer", True),
    (r"^\{2\}, \{t\}: return target equipment or vehicle card from your graveyard to your hand\.?$", "gear_back", True),
    (r"^at the beginning of combat on your turn, target creature you control gets \+x/\+0 until end of turn, where x is the number of soldiers you control\.?$", "soldiers", True),
    (r"^at the beginning of your end step, create a number of 1/1 white soldier creature tokens equal to the number of opponents who control more creatures than you\.?$", "recruits", True),
    (r"^equip abilities you activate that target ~ cost \{2\} less to activate\.?$", "cheap_equip", True),
    (r"^(?:lucky slots \u2014 )?at the beginning of combat on your turn, scry 1, then exile the top card of your library\. you may play that card this turn\. when you exile a card this way, target creature you control gets \+x/\+0 until end of turn, where x is that card's mana value\.?$", "slots", True),
    (r"^(?:chaos \u2014 )?whenever ~ deals combat damage to an opponent, it deals that much damage to each other opponent if ~'s power is 7 or greater\.?$", "chaos", True),
    (r"^the first activated ability you activate during your turn that targets a creature you control costs \{2\} less to activate\.?$", "hojo_less", True),
    (r"^whenever one or more creatures you control become the target of an activated ability, draw a card\. this ability triggers only once each turn\.?$", "hojo_draw", True),
    (r"^(?:raise \u2014 )?at the beginning of your end step, if you gained life this turn, return target creature card from your graveyard to your hand\. if you gained 7 or more life this turn, return that card to the battlefield instead\.?$", "aerith", True),
    (r"^at the beginning of combat on your turn, attach up to one target equipment you control to target rebel you control\.?$", "barret", True),
    (r"^(?:jenova cells \u2014 )?whenever ~ attacks, you may put a cell counter on target creature\. until end of turn, each modified creature you control has base power and toughness 7/5\.?$", "jenova", True),
    (r"^(?:the reunion \u2014 )?\{3\}, sacrifice a modified creature: return (?:this card|~) from your graveyard to the battlefield tapped\.?$", "reunion", True),
    (r"^whenever an equipment you control enters, you may draw a card\.?$", "gear_draw", True),
    (r"^(?:metalcraft \u2014 )?equipment you control have equip \{0\} as long as you control three or more artifacts\.?$", "free_equip", True),
    (r"^at the beginning of your upkeep, if you control twenty or more artifacts, you win the game\.?$", "tyrant_win", True),
    (r"^sacrifice a treasure: exile the top card of your library\. you may play that card this turn\.?$", "breaker", True),
    (r"^whenever ~ enters or attacks, you may attach any number of target equipment to it\.?$", "automaton_gear", True),
    (r"^\{1\}, sacrifice ~: target creature you control gains indestructible until end of turn\. put ~'s counters on that creature and attach an equipment that was attached to ~ to that creature\.?$", "zack", True),
    (r"^at the beginning of your end step, if you control a creature with power 4 or greater, exile the top card of your library\. you may play that card until you exile another card with ~\.?$", "furious", True),
    (r"^as long as ~ is attached to a creature, you may cast creature spells from the top of your library\.?$", "materia", True),
    (r"^equipped creature has \"whenever ~ attacks, tap target creature defending player controls\. if that creature has greater power than ~, put a number of \+1/\+1 counters on ~ equal to the difference\.\"\.?$", "shuriken", True),
    (r"^equipped creature gets \+1/\+1 for each color among permanents you control\.?$", "per_color", True),
    (r"^nonartifact spells you cast have improvise\.?$", "statuary", True),
    (r"^whenever equipped creature attacks, look at the top card of your library\. if it's a land card, you may put it onto the battlefield tapped\.?$", "scope", True),
    (r"^equipped creature has nonbasic landwalk\.?$", "boots", True),
    (r"^\{3\}, \{t\}: draw a card\. activate only if you control a creature with power 4 or greater\.?$", "enclave", True),
    (r"^\{r\}\{w\}, \{t\}: target creature gets \+2/\+0 and gains vigilance and haste until end of turn\.?$", "stronghold", True),
    # the Villain deck
    (r"^whenever you discard one or more land cards, each opponent loses 2 life\.?$", "doom_lands", True),
    (r"^at the beginning of combat on your turn, target villain you control gains menace until end of turn\. it connives\.?$", "doom_connive", True),
    (r"^whenever you discard a card, you may exile that card from your graveyard\.?$", "converter_keep", True),
    (r"^\{t\}: put a card exiled with ~ into its owner's graveyard\. if it's a land card, create a treasure token\. if it's a nonland card, create a 2/2 black rogue creature token\.?$", "converter_make", True),
    (r"^whenever you discard a card, you may exile that card from your graveyard\. if you do, you may play that card this turn\.?$", "discard_play", "now"),
    (r"^whenever you discard a card, you may exile that card from your graveyard\. if you do, until the end of your next turn, you may play that card\.?$", "discard_play", "next"),
    (r"^whenever ~ deals combat damage to a player, that player faces a villainous choice \u2014 they sacrifice a nontoken creature of their choice, or they lose 2 life and you draw two cards\.?$", "damocles", True),
    (r"^whenever you attack, exile target nonland card from your graveyard with two time counters on it\. if it doesn't have suspend, it gains suspend\.?$", "time_platform", True),
    (r"^whenever another villain you control enters, you may have it connive\. do this only once each turn\.?$", "strucker", True),
    (r"^whenever ~ attacks, you may cast target instant or sorcery card with mana value less than or equal to (?:his|its|~'s) power from your graveyard\. if that spell would be put into your graveyard, exile it instead\. if you cast a spell this way, put a \+1/\+1 counter on ~\.?$", "zemo", True),
    (r"^whenever a creature you control connives, put a \+1/\+1 counter on each villain you control\.?$", "monger", True),
    (r"^whenever a creature you control connives, you may pay \{1\}\. if you do, create a 2/2 colorless robot villain artifact creature token\.?$", "connive_bot", True),
    (r"^whenever you cast your first instant, sorcery, or villain spell each turn, exile it, then exile cards from the top of your library until you exile a nonland card\. ~ deals damage to each opponent equal to the difference between that spell's mana value and that nonland card's mana value\. you may cast that card without paying its mana cost\.?$", "lady_loki", True),
    (r"^whenever ~ attacks, for each card you've discarded this turn, create a token that's a copy of ~, except the token isn't legendary\. the tokens enter tapped and attacking\. exile the tokens at the beginning of the next end step\.?$", "laser", True),
    (r"^whenever ~ attacks, create a tapped and attacking token that's a copy of another target villain you control, except it isn't legendary and it's an illusion in addition to its other types\. sacrifice that token at the beginning of the next end step\.?$", "loki_copy", True),
    (r"^nonland cards in your hand have miracle \{0\}\.", "molecule", True),
    (r"^whenever you attack, goad target creature an opponent controls\. it can't block this turn\.?$", "puppet", True),
    (r"^whenever you cast a spell with mana value 4 or greater, you may exile the top card of your library\. if you do, you may play that card until you exile another card with ~\.?$", "superior", True),
    (r"^whenever ~ enters or attacks, you may draw a card for each other creature you control that shares a creature type with it\. if you do, discard a card\.?$", "titan", True),
    (r"^melee\b\.?$", "self_melee", True),
    (r"^other creatures you control have melee\.?$", "team_melee", True),
    (r"^enchant opponent\.?$", "enchant_foe", True),
    (r"^whenever you attack enchanted player, that player loses 2 life\. you draw a card and gain 2 life\.?$", "archnemesis", True),
    (r"^whenever a creature you control connives, put a \+1/\+1 counter on that creature and a plan counter on ~\.?$", "purpose", True),
    (r"^when the sixth plan counter is put on ~, sacrifice it\. if you do, exile the top four cards of your library\. you may cast any number of spells from among them without paying their mana costs\. put the rest into your hand\.?$", "purpose_six", True),
    (r"^whenever your commander enters or attacks, you may pay \{1\}\{b\}\. if you do, return (?:this card|~) from your graveyard to your hand\.?$", "endless", True),
    (r"^whenever ~ enters or attacks, exile cards from the top of your library until you exile a nonland card\. put two time counters on that card\. if it doesn't have suspend, it gains suspend\.?$", "kang_prime", True),
    (r"^~ enters with a \+1/\+1 counter on (?:him|her|it) for each time (?:he|she|it) was kicked\.?$", "kick_counters", True),
    (r"^when ~ enters, (?:he|she|it) deals damage equal to (?:his|her|its) power to each of up to x targets, where x is the number of times (?:he|she|it) was kicked\.?$", "kick_ping", True),
    # the Heroes deck
    (r"^whenever another hero you control enters, it gains vigilance and haste until end of turn\. put a \+1/\+1 counter on that hero and a \+1/\+1 counter on ~\.?$", "cap_leader", True),
    (r"^at the beginning of your upkeep, look at the top card of your library\. if it's a creature card of the chosen type, you may reveal it and put it into your hand\.?$", "horn", True),
    (r"^whenever a legendary creature you control enters, you may attach ~ to it\.?$", "hero_blade", True),
    (r"^commander creatures you own have \"whenever you cast a spell that shares a creature type with [^,]+, draw a card\. this ability triggers only once each turn\.\"\.?$", "folk", True),
    (r"^when enchanted creature dies, return that card to the battlefield under its owner's control\. return (?:~|this card) to the battlefield attached to that creature at the beginning of the next end step\.?$", "immortal", True),
    (r"^whenever a creature you control of the chosen type enters or attacks, draw a card\.?$", "discovery", True),
    (r"^whenever you attack with exactly two creatures, those creatures gain first strike until end of turn, then draw a card\. whenever either of those creatures deals combat damage to a player this combat, put a \+1/\+1 counter on it\.?$", "love", True),
    (r"^whenever ~ deals combat damage to a player, create that many treasure tokens\.?$", "hit_gold", True),
    (r"^whenever a creature you control becomes tapped during your turn, if it's the first time that creature has become tapped this turn, untap it\.?$", "living_legend", True),
    (r"^whenever you put one or more counters on another creature, if it's not a kree, you may put the same number and kind of counters on ~\.?$", "marvel", True),
    (r"^whenever you attack, look at the top four cards of your library\. you may reveal a hero card from among them and put that card into your hand\.", "fury", True),
    (r"^whenever ~ deals? combat damage to a player, create that many 1/1 white bird creature tokens with flying, then put a \+1/\+1 counter on ~\.?$", "hit_birds", True),
    (r"^whenever ~ attacks, other attacking creatures get \+x/\+0 until end of turn, where x is ~'s power\.?$", "firebird", True),
    (r"^whenever ~ is dealt damage for the first time each turn, put that many \+1/\+1 counters on him\.?$", "hercules", True),
    (r"^whenever ~ attacks, other attacking modified creatures gain flying until end of turn\.", "iron_wings", True),
    (r"^whenever your commander deals combat damage to a player, put a \+1/\+1 counter on ~\.?$", "jocasta_grow", True),
    (r"^whenever you attack with your commander, if (?:~|this card) is in your graveyard, you may return it to the battlefield tapped and attacking\.?$", "jocasta_back", True),
    (r"^each other creature you control of the chosen type enters with an additional \+1/\+1 counter on it\.?$", "mimic_counter", True),
    (r"^whenever ~ deals combat damage to a player, add that much mana of any one color\. until end of turn, you don't lose this mana as steps and phases end\.?$", "photon", True),
    (r"^whenever ~ deals combat damage to a player, draw that many cards\.?$", "hit_cards", True),
    (r"^whenever ~ deals combat damage to a player, look at the top two cards of your library, then exile them face down\. then you may cast a hero or noncreature spell from among cards exiled with ~ without paying its mana cost\.?$", "witch", True),
    (r"^when the tenth \+1/\+1 counter is put on [^,]+, you draw five cards and gain 5 life\.?$", "tenth", True),
    (r"^whenever a hero you control becomes blocked, put a \+1/\+1 counter on that hero for each creature blocking it\.?$", "she_hulk", True),
    (r"^whenever you cast a noncreature spell, you may pay \{1\}\. when you do, target creature with haste can't be blocked this turn except by creatures with haste\.?$", "speed", True),
    (r"^whenever ~ attacks, tap target creature defending player controls\.?$", "wasp", True),
    (r"^if another source you control would deal damage to an opponent or a permanent an opponent controls, it deals that much damage plus 1 instead\.?$", "thor", True),
    (r"^whenever ~ attacks, attacking modified creatures you control gain double strike until end of turn\.", "war_machine", True),
    (r"^whenever ~ attacks, return target creature card with mana value less than or equal to ~'s power from your graveyard to the battlefield\. if a hero enters this way, it enters with an additional \+1/\+1 counter on it\.?$", "winter", True),
    # the Vampire deck
    (r"^whenever you attack, target attacking vampire that isn't a demon becomes a demon in addition to its other types\. it gains \"when ~ dies, draw a card and create a tapped 4/3 [^\"]+\"\.?$", "clavileno", True),
    (r"^whenever a creature dies, put a \+1/\+1 counter on equipped creature\. if equipped creature is a vampire, put two \+1/\+1 counters on it instead\.?$", "bloodchief", True),
    (r"^~ has haste as long as an opponent has 10 or less life\.?$", "ghast_haste", True),
    (r"^(?:landfall \u2014 )?whenever a land you control enters, you may return (?:this card|~) from your graveyard to the battlefield\.?$", "ghast_back", True),
    (r"^when ~ leaves the battlefield, draw a card for each \+1/\+1 counter on it\.?$", "leave_draw", True),
    (r"^whenever a player sacrifices a permanent, put a \+1/\+1 counter on ~ and you gain 1 life\.?$", "carmen_grow", True),
    (r"^whenever ~ attacks, return up to one target permanent card with mana value less than or equal to ~'s power from your graveyard to the battlefield\.?$", "carmen_back", True),
    (r"^whenever a vampire you control dies, you may pay 2 life\. if you do, draw a card\.?$", "crossway", True),
    (r"^\{1\}\{b\}, sacrifice ~: each nontoken vampire creature you control gains persist until end of turn\.?", "sergeant", True),
    (r"^\{b\}\{b\}, \{t\}, sacrifice ~ and thirteen blood tokens: each opponent loses 13 life and you gain 13 life\.?$", "glass_heart", True),
    (r"^whenever equipped creature dies, you may reveal cards from the top of your library until you reveal a creature card that shares a creature type with it\. put that card into your hand and the rest on the bottom of your library in a random order\.?$", "heirloom", True),
    (r"^\{1\}\{w\}: put a divinity counter on target creature you control of the chosen type\.", "divinity", True),
    (r"^at the beginning of your upkeep, if your devotion to white and black is seven or greater, create a 4/3 [^.]+ creature token with flying\.?$", "canonized", True),
    (r"^\{t\}, sacrifice another creature: add \{b\}\{b\}\{b\}\. spend this mana only to cast vampire, cleric, and/or demon spells\.?$", "dark_rites", True),
    (r"^~'s power is equal to 1 plus the number of card types among cards in your opponents' graveyards\.?$", "foe_types", True),
    (r"^you may cast (?:this card|~) from your graveyard if you gained life this turn\.?$", "oathsworn", True),
    (r"^other vampires you control have exalted\.", "vamp_exalted", True),
    (r"^at the beginning of your end step, you may sacrifice a non-demon creature\. if you do, populate\.", "aclazotz", True),
    (r"^ascend\b", "ascend", True),
    (r"^at the beginning of your upkeep, if you have the city's blessing, reveal the top card of your library and put it into your hand\. each opponent loses x life and you gain x life, where x is that card's mana value\.?$", "prophet", True),
    (r"^whenever another nontoken vampire you control dies, you may pay \{1\} and exile it\. if you do, create a 1/1 black bat creature token with flying\. it gains \"when [^\"]+ deals combat damage to a player, sacrifice it and return the exiled card to the battlefield tapped\.\"\.?$", "timothar", True),
    (r"^\{2\}\{w\}\{b\}, \{t\}: creatures you control gain deathtouch and lifelink until end of turn\.?$", "vault", True),
    (r"^whenever one or more other creatures you control with power 2 or less enter, draw a card\. this ability triggers only once each turn\.?$", "welcoming", True),
    (r"^(?:coven \u2014 )?whenever ~ enters or attacks, if you control three or more creatures with different powers, return target permanent card with mana value 3 or less from your graveyard to the battlefield\.?$", "choir", True),
    (r"^\{w\}, \{t\}: you may play the exiled card without paying its mana cost if you attacked with three or more creatures this turn\.?$", "windbrisk", True),
    # the counters deck
    (r"^\{2\}, \{t\}: put a charge counter on ~, then draw a card for each charge counter on it\.?$", "insight", True),
    (r"^~ gets \+1/\+0 for each artifact you control\.?$", "art_size", True),
    (r"^whenever you attack a player, put a charge counter on ~\.?$", "sensor", True),
    (r"^\{1\}, remove two charge counters from ~: discover 4\. activate only as a sorcery\.?", "sensor_discover", True),
    (r"^\{t\}: add one mana of any color\. when you next cast an artifact spell this turn, that spell gains sunburst\.", "solar", True),
    (r"^at the beginning of combat on your turn, put a charge counter on [^.]+\.?$", "gavel_charge", True),
    (r"^equipped creature gets \+1/\+1 for each counter on [^.]+\.?$", "gavel_size", True),
    (r"^as long as [^.]+ has four or more counters on it, equipped creature has double strike\.?$", "gavel_ds", True),
    (r"^at the beginning of your upkeep, you may put a charge counter on ~\.?$", "reactor_tick", True),
    (r"^when ~ has twenty or more charge counters on it, you win the game\.?$", "reactor_win", True),
    (r"^\{t\}: put a charge counter on ~\. add x mana of any one color, where x is the number of charge counters on ~\.?$", "autogen", True),
    (r"^whenever you cast an artifact creature spell, it gains sunburst\.", "lux_sunburst", True),
    (r"^at the beginning of your end step, if there are thirty or more counters among artifacts and creatures you control, ~ deals 10 damage to each opponent\.?$", "lux_end", True),
    (r"^\{t\}: put a charge counter on ~\.?$", "cannon_charge", True),
    (r"^\{3\}, \{t\}: put a charge counter on ~\.?$", "forge_charge", True),
    (r"^\{t\}, remove three charge counters from ~: create a 9/9 colorless golem artifact creature token\.?$", "forge_make", True),
    (r"^remove a charge counter from ~: add one mana of any color\.?$", "prism", True),
    (r"^sunburst\b", "sunburst", True),
    (r"^whenever you cast an artifact spell, you may put a charge counter on ~\.?$", "foundry_cast", True),
    (r"^remove three charge counters from ~: create a 3/3 colorless golem artifact creature token\.?$", "foundry_make", True),
    (r"^whenever an opponent commits a crime, proliferate\.", "crime", True),
    (r"^each artifact creature you control has melee, trample, and haste\.", "melee", True),
    (r"^whenever another nontoken artifact you control enters, proliferate\.", "surge", True),
    (r"^whenever you cast a noncreature spell, incubate x, where x is that spell's mana value\.", "seedshark", True),
    (r"^\{t\}: choose target artifact card in your graveyard\. you may cast that card this turn\.", "emry", True),
    (r"^whenever ~ or another artifact you control enters, put a \+1/\+1 counter on ~\. it can't be blocked this turn\.?$", "cannoneer", True),
    (r"^if you would proliferate, proliferate twice instead\.?$", "double_prolif", True),
    (r"^\{1\}\{u/p\}\{u/p\}, remove three counters from among other artifacts, creatures, and planeswalkers you control: put an indestructible counter on ~\.", "counter_shield", True),
    (r"^whenever one or more artifact creatures you control attack, ~ deals x damage to any target and you scry x, where x is the number of tapped artifacts you control\.?$", "alibou", True),
    (r"^remove a \+1/\+1 counter from ~: add one mana of any color\.?$", "crawler_mana", True),
    (r"^\{t\}: put a \+1/\+1 counter on ~\.?$", "crawler_grow", True),
    (r"^\{2\}, sacrifice another artifact: put a \+1/\+1 counter on ~\.?$", "hulk_feed", True),
    (r"^\{t\}: put a charge counter on target artifact\.?$", "tapper", True),
    (r"^sacrifice ~: put two charge counters on target artifact\.?$", "tapper_sac", True),
    (r"^\{1\}, remove four \+1/\+1 counters from ~: (?:target player draws|draw) three cards\.?$", "oracle_draw", True),
    (r"^remove two \+1/\+1 counters from ~: draw a card\.?$", "automaton", True),
    (r"^whenever a permanent you control leaves the battlefield, if it had counters on it, put those counters on target permanent you control\.?$", "defense", True),
    (r"^\{4\}\{w\}: move any number of counters from target permanent you control onto a second target permanent you control\.?$", "defense_move", True),
    (r"^\{x\}, \{t\}: ~ becomes a copy of target nontoken artifact you control with mana value x\.?$", "gardens", True),
    # the Dragon deck
    (r"^whenever you cast a creature spell, put a \+1/\+1 counter on ~\. if that spell's power is 4 or greater, draw a card\. if that spell's power is 6 or greater, ~ deals damage equal to ~'s power to each opponent\.?$", "eshki", True),
    (r"^you may cast creature spells with power 4 or greater from the top of your library\. if you cast a creature spell this way, it gains haste until end of turn\.?$", "thundermane", True),
    (r"^~ can't attack unless you control four or more artifacts\.?$", "needs_artifacts", 4),
    (r"^at the beginning of your end step, create a treasure token for each nontoken creature that died this turn\.", "gadrak_end", True),
    (r"^you don't lose unspent red mana as steps and phases end\.?$", "red_bank", True),
    (r"^when ~ dies, you may pay any amount of \{r\}\. when you do, it deals that much damage to any target\.?$", "red_burst", True),
    (r"^riot\b", "riot", True),
    (r"^\{3\}\{r\}: ~ deals 2 damage divided as you choose among one or two targets\. activate only if ~ has a \+1/\+1 counter on it\.?$", "dragon_ping", True),
    (r"^\{5\}\{r\}\{r\}: monstrosity 3\.", "monstrous", 3),
    (r"^at the beginning of combat on your turn, choose an opponent at random that ~ didn't attack during your last combat\. ~ attacks that player this combat if able\. if you can't choose an opponent this way, tap ~\.?$", "territorial", True),
    (r"^whenever a dragon you control becomes the target of a spell or ability an opponent controls, ~ deals 3 damage to that player\.?$", "regent", True),
    (r"^whenever a dragon you control enters, you may have ~ become a copy of it until end of turn", "sarkhan_copy", True),
    (r"^whenever you cast a spell of the chosen type, copy that spell\.", "reflections", True),
    (r"^whenever a dragon you control enters, put a gold counter on ~\.?$", "hoard_gold", True),
    (r"^\{t\}, remove a gold counter from ~: draw a card\.?$", "hoard_draw", True),
    (r"^\{2\}, \{t\}, sacrifice ~: return target dragon creature card or ugin planeswalker card from your graveyard to your hand\.?$", "haven", True),
    (r"^\{x\}\{r\}\{g\}, \{t\}: target creature gets \+x/\+0 and gains trample until end of turn\.?$", "wolf_run", True),
    (r"^hideaway 4\b", "hideaway", True),
    (r"^\{g\}, \{t\}: you may play the exiled card without paying its mana cost if creatures you control have total power 10 or greater\.?$", "hideaway_play", True),
    # the graveyard deck
    (r"^once during each of your turns, you may cast a creature spell from your graveyard by exiling three other cards from your graveyard in addition to paying its other costs\.?$", "kotis_cast", True),
    (r"^whenever one or more creatures you control enter, if one or more of them entered from a graveyard or was cast from a graveyard, put two \+1/\+1 counters on ~\.?$", "kotis_grow", True),
    (r"^\{g\}, discard a creature card: return target land card from your graveyard to the battlefield tapped\.?$", "evoker", True),
    (r"^creatures you control have all activated abilities of all land cards exiled with ~\.?$", "steward", True),
    (r"^whenever one or more creature cards are put into your graveyard from your library, put one of them onto the battlefield\.?$", "reaver", True),
    (r"^you may cast this card from your graveyard as long as you control a zombie\.?$", "crawl", True),
    (r"^whenever ~ or another permanent enters from a graveyard, draw a card\.?$", "kelpie", True),
    (r"^whenever a player casts a spell from a graveyard, draw a card\.?$", "kelpie_cast", True),
    (r"^pay 1 life: add \{c\}\. spend this mana only to cast a spell from your graveyard\.?$", "yard_mana", True),
    (r"^landfall \u2014 whenever a land you control enters, you may have target player lose 3 life\. if you do, put three \+1/\+1 counters on ~\.?$", "obnix", True),
    (r"^\{2\}\{g/u\}\{g/u\}: mill two cards, then return a nonland card of an opponent's choice from your graveyard to your hand\.?$", "tasigur", True),
    (r"^~ escapes with two \+1/\+1 counters on it\.?$", "escape_counters", 2),
    (r"^\{1\}\{g\}, \{t\}, return ~ to its owner's hand: reveal the top four cards of your library\. you may put a land card from among them onto the battlefield tapped\. put the rest into your graveyard\.?$", "shigeki_ramp", True),
    (r"^channel \u2014 \{x\}\{x\}\{g\}\{g\}, discard this card: return x target nonlegendary cards from your graveyard to your hand\.?$", "channel", True),
    (r"^sacrifice a swamp and a forest: return this card from your graveyard to your hand\.?$", "jarad_back", True),
    (r"^whenever another creature you control dies, you get an experience counter\.?$", "experience", True),
    (r"^at the beginning of your end step, choose target creature card in your graveyard\. if that card's mana value is less than or equal to the number of experience counters you have, return it to the battlefield\. otherwise, put it into your hand\.?$", "meren_end", True),
    (r"^landfall \u2014 whenever a land you control enters, target player mills three cards\.", "crab", True),
    (r"^\{1\}\{b\}\{g\}, exile ~: return target card from your graveyard to your hand\.?$", "weaver", True),
    (r"^\{t\}: mill two cards\.", "prophet", True),
    (r"^whenever one or more land cards are put into your graveyard from anywhere for the first time each turn, create a 1/1 green insect creature token\.?$", "sensation", True),
    (r"^\{t\}: choose target nonland permanent card in your graveyard\. if you haven't cast a spell this turn, you may cast that card\. if you do, you can't cast additional spells this turn\. activate only as a sorcery\.?$", "conduit", True),
    (r"^\{t\}: create a 2/2 black zombie druid creature token\. activate only during your turn and only if a card left your graveyard this turn\.?$", "anchor", True),
    (r"^\{t\}, sacrifice ~: put your commander into your hand from the command zone\.?$", "beacon", True),
    (r"^(?:threshold \u2014 )?\{u\}, \{t\}, sacrifice ~: draw three cards, then discards three cards\. activate only if there are seven or more cards in your graveyard\.?$", "coliseum", True),
    (r"^(?:dualcast \u2014 )?the second spell you cast each turn costs \{2\} less to cast\.?$", "second_less", True),  # Alisaie
    (r"^(?:throw wide the gates \u2014 )?whenever you cast a noncreature spell, you may pay x life, where x is that spell's mana value\. if you do, create a 1/1 colorless hero creature token and put x \+1/\+1 counters on it\. do this only once each turn\.?$", "graha", True),
    (r"^(?:trace aether \u2014 )?whenever you cast a noncreature spell, you may return target creature card with mana value equal to that spell's mana value from your graveyard to your hand\. do this only once each turn\.?$", "krile", True),
    (r"^as long as you've cast two or more noncreature spells this turn, ~ has double strike\.?$", "two_spells_ds", True),  # Lyse
    (r"^whenever one or more opponents lose life, you may cast target instant or sorcery card from your graveyard\. if that spell would be put into your graveyard, exile it instead\. do this only once each turn\.?$", "emet", True),
    (r"^whenever you play a land from exile or cast a spell from exile, you gain 2 life\.?$", "exile_gain", True),  # Urianger
    (r"^(?:draw arcanum \u2014 )?\{t\}: look at the top card of your library\. you may exile it face down\.?$", "arcanum_draw", True),
    (r"^(?:play arcanum \u2014 )?\{t\}: until end of turn, you may play cards exiled with ~\. spells you cast this way cost \{2\} less to cast\.?$", "arcanum_play", True),
    (r"^whenever a land an opponent controls enters, if that player controls more lands than you, you may put a land card from your hand onto the battlefield\.?$", "map", True),  # Archaeomancer's Map
    (r"^tap an untapped legendary creature you control: add one mana of any color\.?$", "legend_tap", True),  # Relic of Legends
    (r"^(?:this artifact|~) enters with a page counter on it\.?$", "page_start", True),  # Tome of Legends
    (r"^equipped creature gets \+1/\+1 for each soul counter on [^.]+ and is an assassin in addition to its other types\.?$", "soul_size", True),
    (r"^at the beginning of your end step, put a soul counter on [^.]+ for each player who lost life this turn\.?$", "souls", True),  # Reaper's Scythe
    (r'^equipped creature is a wizard in addition to its other types and has "whenever you cast a noncreature spell and whenever you draw your third card each turn, put a \+1/\+1 counter on ' + _IT + r'\."$', "planisphere", True),
    (r"^\{2\}, \{t\}, sacrifice " + _IT + r": exile any number of target players' graveyards\. draw a card\.?$", "flood_cash", True),  # Stonespeaker Crystal
)
_HIVE_ENTERS = (  # whole lines that happen once, as the card comes in or the spell resolves
    (r"^when ~ enters, return target land card from your graveyard to the battlefield\.?$", {"yard_land": True}),  # Titania
    (r"^when ~ enters, you may discard one or more land cards\. when you do, return up to that many target nonland permanent cards from your graveyard to your hand\.?$", {"faun": True}),
    (r"^when ~ enters, search your library for a land card with a basic land type, reveal it, put it into your hand, then shuffle\.?$", {"land_hand": 1}),  # Sprouting Goblin, kicked
    (r"^(?:[a-z' -]{3,40} \u2014 )?when ~ enters, exile target player's graveyard\. for each artifact or land card exiled this way, create a 1/1 colorless insect artifact creature token with flying\.?$", {"scarabs": True}),
    (r"^when ~ enters, mill four cards, then put all elf cards from among them into your hand\.?$", {"keepers": True}),
    (r"^when ~ enters, you may return an enchantment you control to its owner's hand\. if you do, you gain 3 life\.?$", {"geothermal": True}),
    (r"^amass goblins 3\.?$", {"amass_goblins": 3}),
    (r"^when ~ enters, you may cast target instant or sorcery card with mana value 3 or less from your graveyard without paying its mana cost\. if that spell would be put into your graveyard, exile it instead\.?$", {"darkdwell": True}),
    (r"^when ~ enters, search your library for a card, put it into your graveyard, then shuffle\.?$", {"bury_one": True}),
    (r"^when ~ enters, you may return another target historic permanent you control to its owner's hand\.?$", {"koilos": True}),
    (r"^when ~ enters, look at the top three cards of your library\. you may put one of those cards back on top of your library\. put the rest into your graveyard\.?$", {"nightwatch": True}),
    (r"^when ~ enters, for each opponent, tap up to one target creature that player controls\. put a stun counter on each of those creatures\.?$", {"stun_each": True}),
    (r"^for each player, choose a creature card in that player's graveyard\. put those cards onto the battlefield under your control\. they're black zombies in addition to their other colors and types and they gain decayed\.?$", {"ghouls": True}),
    (r"^put target creature card from a graveyard onto the battlefield under your control with a corpse counter on it\. you take the initiative\. if that creature would leave the battlefield, exile it instead of putting it anywhere else\.?$", {"catacombs": True}),
    (r"^when ~ enters, if it was cast, each player exiles all but the bottom six cards of their library face down\.?$", {"excruciate": True}),
    (r"^when ~ enters, create a colorless equipment artifact token named axe with \"equipped creature gets \+1/\+0\" and equip \{2\}\. when you do, attach it to target creature you control\.?$", {"axe": True}),
    (r"^when ~ enters, create a food token\. when you do, target creature you control gets \+1/\+1 until end of turn for each food you control\.?$", {"farmer": True}),
    (r"^when ~ enters, venture into the dungeon\.?$", {"venture": True}),
    (r"^when ~ enters, mill three cards, then return a creature or spacecraft card from your graveyard to your hand\.?$", {"gravship": True}),
    (r"^reveal the top eight cards of your library\. you may put a creature card from among them onto the battlefield\. if ~ was cast using teamwork, put any number of creature cards from among them onto the battlefield instead\. put the rest into your graveyard\.?$", {"mightiest": True}),
    (r"^reveal the top five cards of your library\. an opponent separates those cards into two piles\. put one pile into your hand and the other into your graveyard\.?$", {"piles": True}),
    (r"^each player mills two cards\. then you put a creature card from a graveyard onto the battlefield under your control\.?$", {"extract": True}),
    (r"^when ~ enters, you may search your library for a basic land card, reveal it, then shuffle and put that card on top\. if you control a dragon, put that card onto the battlefield tapped instead\.?$", {"embermouth": True}),
    (r"^when ~ enters, return target creature card with mana value 3 or less from your graveyard to the battlefield\. it gains \"~ attacks each combat if able\" and \"when ~ deals combat damage to a player, sacrifice it\.\"\.?$", {"carnage": True}),
    (r"^when you cast ~, you may search your library for a colorless creature card with mana value 7 or greater, reveal it, then shuffle and put that card on top\.?$", {"ruin_tutor": True}),
    (r"^when ~ enters, reveal cards from the top of your library until you reveal x creature cards, where x is the number of opponents you have\. put those creature cards onto the battlefield, then shuffle\. they're goaded for the rest of the game\. for each of those permanents, choose a different opponent\. each opponent gains control of", {"dack": True}),
    (r"^when ~ enters, if it's on the battlefield, it loses \"enchant creature card in a graveyard\" and gains \"enchant creature put onto the battlefield with ~\.\" put enchanted creature card onto the battlefield tapped under your control and attach ~ to it\.", {"dance": True}),
    (r"^when ~ enters, search your library and/or graveyard for an artifact card with mana value 2 or less, reveal it, and put it into your hand\. if you search your library this way, shuffle\.?$", {"moogle": True}),
    (r"^when ~ enters, you gain 2 life for each gate you control\.?$", {"gate_life": True}),
    (r"^(?:[a-z' -]{3,40} \u2014 )?when ~ enters, you draw x cards and you lose x life, where x is the number of demons you control\.?$", {"belakor": True}),
    (r"^you may have ~ enter as a copy of any creature on the battlefield, except it enters with x additional \+1/\+1 counters on it\.?$", {"metamorph": "ego"}),
    (r"^when ~ enters, you may sacrifice another creature\. when you do, ~ deals damage equal to that creature's power to another target creature\. if excess damage was dealt this way, amass goblins x, where x is that excess damage\.?$", {"bolg": True}),
    (r"^when you cast ~, you gain 1 life for each colorless permanent you control\.?$", {"colorless_life": True}),
    (r"^when ~ enters, if you cast it, each player sacrifices all other creatures they control\. then each player returns all creature cards from their graveyard that weren't put there this way to the battlefield\.?$", {"last_gift": True}),
    (r"^when ~ enters, support 2\.?", {"support": 2}),
    (r"^partner with rocksteady, mutant marauder", {"partner_with": "Rocksteady, Mutant Marauder"}),
    (r"^partner with bebop, skull & crossbones", {"partner_with": "Bebop, Skull & Crossbones"}),
    (r"^when (?:~|raphael) enters, create a mutagen token\.?", {"mutagen": 1}),
    (r"^when ~ enters, put a \+1/\+1 counter on each of up to four target creatures\.?$", {"four_counters": True}),
    (r"^create x tapped 2/2 black necron warrior artifact creature tokens, then you gain life equal to the number of artifacts you control\. exile ~\.?$", {"legion_life": True}),
    (r"^put target artifact or creature card from a graveyard onto the battlefield under your control\. shuffle ~ into its owner's library\.?$", {"beacon": True}),
    (r"^(?:[a-z' -]{3,40} \u2014 )?when ~ enters, each player sacrifices a creature of their choice\.?$", {"must_sac": True}),
    (r"^(?:[a-z' -]{3,40} \u2014 )?when ~ enters, destroy up to one target creature and target player mills three cards\.?$", {"deathmark": True}),
    (r"^(?:[a-z' -]{3,40} \u2014 )?when ~ enters, if you cast it, target opponent loses half their life, rounded up\. you gain life equal to the life lost this way\.?$", {"drain_half": True}),
    (r"^(?:iii \u2014 )?choose up to three target creature cards with total mana value 8 or less in your graveyard\. return each of them to the battlefield with a necrodermis counter on it\. they're artifacts in addition to their other types\.?$", {"war_return": True}),
    (r"^you may have ~ enter as a copy of any artifact on the battlefield\.?$", {"metamorph": "artifact"}),
    (r"^when ~ enters, return target non-assassin historic card from your graveyard to your hand\.?$", {"regrow_historic": True}),
    (r"^(?:cosmo memory \u2014 )?when ~ enters, return target aura or equipment card from your graveyard to your hand\.?$", {"regrow_gear": True}),
    (r"^when ~ enters, gain control of target noncreature artifact for as long as you control ~\. then you may attach an equipment you control to ~\.?$", {"attach_one": True}),
    (r"^when ~ enters, gain control of target creature until end of turn\. untap that creature\. until end of turn, it becomes a villain in addition to its other types and gains haste\.?$", {"scepter": True}),
    (r"^when ~ enters, return target villain card from your graveyard to your hand\.?$", {"tombstone": True}),
    (r"^look at the top card of each player's library, then exile those cards face down\. you may play them without paying their mana costs for as long as they remain exiled\.?$", {"extract": True}),
    (r"^you may have ~ enter as a copy of a creature or planeswalker you control, except it enters with an additional \+1/\+1 counter on it if it's a creature, it enters with an additional loyalty counter on it if it's a planeswalker, and it isn't legendary\.?$", {"metamorph": "spark"}),
    (r"^you may have ~ enter as a copy of a creature you control, except [^.]*name is [^.]+\.?$", {"metamorph": "creature"}),
    (r"^return target creature card from your graveyard to the battlefield\. if a hero enters this way, it enters with two additional \+1/\+1 counters on it\.?$", {"hero_return": True}),
    (r"^when ~ enters, you may return target vampire or wizard creature card from your graveyard to the battlefield\.?$", {"necromancer": True}),
    (r"^when ~ enters, you draw x cards and you lose x life, where x is the number of vampires you control\.?$", {"dusk_draw": True}),
    (r"^choose a creature type\. (?:target player draws|draw) x cards(?: and loses x life| and you lose x life| and lose x life)?[^.]*, where x is the number of creatures (?:they|you) control of the chosen type\.?$", {"pact": True}),
    (r"^when ~ enters, any number of target noncreature artifacts you control become 3/3 artifact creatures\. sacrifice them at the beginning of the next end step\.?$", {"awaken": (3, True)}),
    (r"^when ~ enters, each noncreature artifact you control becomes a 4/4 artifact creature until end of turn\.?$", {"awaken": (4, False)}),
    (r"^when ~ enters, double the number of each kind of counter on any number of target permanents\.?$", {"deepglow": True}),
    (r"^you may have ~ enter as a copy of any artifact or creature on the battlefield, except it's an artifact in addition to its other types\.?$", {"metamorph": True}),
    (r"^return all artifact cards from your graveyard to the battlefield\. they gain haste until end of turn\.?$", {"wake": True}),
    (r"^when ~ enters, exile up to three target land cards from your graveyard\.?$", {"steward_in": True}),
    (r"^when ~ enters, you may put a commander you own from the command zone onto the battlefield\. it gains haste\. return it to the command zone at the beginning of the next end step\.?$", {"courser": True}),
    (r"^when ~ enters, exile cards from the top of your library until you exile a nonland card\. you may cast it without paying its mana cost if that spell's mana value is 8 or less\. if you don't, put that card into your hand\.?$", {"discover": 8}),
    (r"^draw a card for each creature you control with power 4 or greater\. then creatures you control get \+x/\+x until end of turn, where x is the number of cards in your hand\.?$", {"avalanche": True}),
    (r"^(?:council's dilemma \u2014 )?starting with you, each player votes for wild or free\. reveal cards from the top of your library until you reveal a creature card for each wild vote\. put those creature cards onto the battlefield, then shuffle the rest into your library\. you may put a permanent card from your hand onto the battlefield for each free vote\.?$", {"stampede": True}),
    (r"^draw two cards, then discard a card and you lose 2 life\. create x tapped 2/2 black zombie druid creature tokens, where x is the number of cards that were put into your graveyard from your hand or library this turn\.?$", {"welcome": True}),
    (r"^create an x/x colorless shapeshifter creature token with changeling and deathtouch, where x is the number of land cards in your graveyard\.?$", {"land_ghost": True}),
)
# compiled once: there are more of these than the re module's cache holds, and the audit reads every line many times
_HIVE_FLAGS = tuple((re.compile(rx), key, value) for rx, key, value in _HIVE_FLAGS)
_HIVE_ENTERS = tuple((re.compile(rx), what) for rx, what in _HIVE_ENTERS)
_SPELL_FLAGS = ("endless", "dread_back", "recast_yard")  # abilities of an instant or sorcery card that work from the graveyard
_BOT_HIT_RE = re.compile(r'^artifact creatures you control have "whenever ' + _IT + r' deals combat damage to a player, (create a 1/1 colorless borg artifact creature token|draw a card|'
                         r'put a \+1/\+1 counter on it|you may pay 1 life\. if you do, draw a card)\."$')


def _hive_line(ln: str, profile: dict, red: bool, is_permanent: bool) -> bool:
    """The lines about a collective of artifact creatures, charge counters and assimilating. True when the line is fully taken."""
    def special(**what) -> None:
        profile["etb_special"].append({**_boosted(_effects_in(""), red), **what})

    def dies(**what) -> None:
        profile["death"].append({"only": True, "self": True, "nontoken": False, "type": "creature", "nondecayed": False, "min_power": 0, "hit_power": False,
                                 **_boosted(_effects_in(""), red), **what})

    if re.match(r"^when ~ enters, create zabu, a legendary 2/2 green cat creature token with \"landfall \u2014 whenever a land you control enters, put a \+1/\+1 counter on zabu\.\"$", ln):  # Ka-Zar
        special(zabu=True)
        return True
    simple = next((what for rx, what in _HIVE_ENTERS if rx.match(ln)), None)
    if simple:
        special(**simple)
        return True
    if re.match(r"^whenever ~ enters or attacks, you may put a land card from a graveyard onto the battlefield tapped under your control\.?$", ln):  # Soul of Windgrace
        special(yard_land=True)
        profile["on_attack"].append({**_boosted(_effects_in(""), red), "yard_land": True, "scaling": None, "cost": 0, "needs": None})
        return True
    if re.match(r"^whenever ~ enters or attacks, sacrifice another permanent\.?$", ln):  # Korvold
        special(must_sac=True)
        profile["on_attack"].append({**_boosted(_effects_in(""), red), "must_sac": True, "scaling": None, "cost": 0, "needs": None})
        return True
    if re.match(r"^whenever ~ attacks, you and defending player each discard a card or sacrifice a permanent\. you draw a card for each land card put into a graveyard this way\.?$", ln):
        profile["on_attack"].append({**_boosted(_effects_in(""), red), "wastewake": True, "scaling": None, "cost": 0, "needs": None})
        return True
    if re.match(r"^whenever ~ attacks, mill three cards\. then you may return a land card from your graveyard to the battlefield tapped\.?$", ln):  # Teval
        profile["on_attack"].append({**_boosted(_effects_in(""), red), "attack_mill": 3, "yard_land": True, "scaling": None, "cost": 0, "needs": None})
        return True
    if re.match(r"^whenever ~ attacks, mill four cards\. you may cast an instant or sorcery spell from your graveyard with mana value 4 or less without paying its mana cost\. if that spell would be put into your graveyard, exile it instead\.?$", ln):  # Diviner of Mist
        profile["on_attack"].append({**_boosted(_effects_in(""), red), "attack_mill": 4, "yard_free": 4, "scaling": None, "cost": 0, "needs": None})
        return True
    eternal = re.match(r"^eternalize ((?:\{[^}]+\})+)", ln)
    if eternal:  # Timeless Witness: a 4/4 token copy from the graveyard
        symbols = re.findall(r"\{([^}]+)\}", eternal.group(1))
        profile["hive"]["eternalize"] = ({x.upper(): symbols.count(x) for x in "wubrg" if x in symbols}, sum(int(x) if x.isdigit() else 1 for x in symbols))
        return True
    if re.match(r"^whenever ~ enters or attacks, look at the top eight cards of your library\. you may put a dragon creature card from among them onto the battlefield\. put the rest on the bottom of your library in a random order\.?$", ln):  # Ureni
        special(dragon_dig=8)
        profile["on_attack"].append({**_boosted(_effects_in(""), red), "dragon_dig": 8, "scaling": None, "cost": 0, "needs": None})
        return True
    if re.match(r"^whenever ~ attacks, if you control three or more dragons, until end of turn, ~ becomes a dragon with base power and toughness 5/5 and gains flying\.?$", ln):  # Nogi
        profile["on_attack"].append({**_boosted(_effects_in(""), red), "nogi": True, "scaling": None, "cost": 0, "needs": None})
        return True
    if re.match(r"^whenever one or more dragons you control deal combat damage to a player, you may put a permanent card with mana value less than or equal to that damage from your hand onto the battlefield\.?$", ln):  # Broodcaller
        profile["team_hits"].append({"types": frozenset({"Dragon"}), "kw": None, "nontoken": False, "per_creature": False, "when": "hit",
                                     **_boosted(_effects_in(""), red), "brood": True})
        return True
    if re.match(r"^\{1\}\{r\}: dragons you control get \+1/\+0 until end of turn\.?$", ln):  # Lathliss
        profile["team_pump"].append({"mana": 2, "pips": {"R": 1}, "amount": 1, "types": "Dragon"})
        return True
    if re.match(r"^whenever ~ enters or attacks, create a number of 1/1 colorless gnome artifact creature tokens equal to its power\.?$", ln):  # Threefold Thunderhulk
        special(gnomes=True)
        profile["on_attack"].append({**_boosted(_effects_in(""), red), "gnomes": True, "scaling": None, "cost": 0, "needs": None})
        return True
    if re.match(r"^whenever you attack a player, create a lander token\.?$", ln):  # Horizon Explorer
        profile["you_attack"].append({**_boosted(_effects_in(""), red), "lander": 1})
        return True
    if re.match(r"^when ~ dies, you may cast it from your graveyard as an adventure until the end of your next turn\.?$", ln):  # Hildibrand: Gentleman's Rise
        dies(gentleman=True)
        return True
    if re.match(r"^when ~ dies, put (?:it|~) on the bottom of its owner's library\.?$", ln):  # Murderous Rider
        profile["dies_to"] = "bottom"
        return True
    if re.match(r"^when ~ is put into a graveyard from the battlefield, return (?:it|~) to its owner's hand\.?$", ln):  # Eye of Nidhogg
        profile["dies_to"] = "hand"
        return True
    if re.match(r"^when ~ enters, you may cast target instant card from your graveyard without paying its mana cost\. if that spell would be put into your graveyard, exile it instead\.?$", ln):  # Torrential Gearhulk
        special(yard_instant=True)
        return True
    if re.match(r"^whenever you attack with one or more birds, scry 2\.?$", ln):  # Hermes
        profile["team_hits"].append({"types": frozenset({"Bird"}), "kw": None, "nontoken": False, "per_creature": False, "when": "attack",
                                     **_boosted({**_effects_in(""), "scry": 2}, red)})
        return True
    party = re.match(r"^(?:[a-z ]+ \u2014 )?whenever you attack with (four|eight) or more creatures, (scry 2, then draw a card|those creatures get \+4/\+4 until end of turn)\.?$", ln)
    if party:  # Champions from Beyond
        what = {"scry": 2, "draw": 1} if "draw" in party.group(2) else {"team_temp_attackers": 4}
        profile["you_attack"].append({**_boosted(_effects_in(""), red), **what, "swarm_needed": _num(party.group(1))})
        return True
    copies = re.match(r"^(?:\u2022 )?create a token that's a copy of target creature(?: you control)?\.?(?: if (?:~|this spell) was kicked, create five of those tokens instead\.?)?$|^create (five) of target creatures\.?$", ln)
    if copies and not is_permanent:  # Sublime Epiphany, Rite of Replication (and its kicked text)
        special(copy_best=5 if copies.group(1) else 1)
        return True
    saga_copy = re.match(r"^whenever you cast a noncreature spell this turn, create a token that's a copy of a non-saga token you control\.?$", ln)
    if saga_copy and not is_permanent:  # Summon: Good King Mog XII, II and III
        special(mog=True)
        return True

    if not is_permanent:
        if re.match(r"^assimilate target nonartifact creature an opponent controls\.?", ln):  # The Best of Both Worlds, I
            special(assimilate=1, saga_bot=True)
        elif re.match(r"^artifact creatures you control get \+2/\+2 until end of turn\.?$", ln):  # II
            special(bots_temp=2)
        elif re.match(r"^exile the borg assimilated with [^,]+, then return it to the battlefield under its owner's control\.?$", ln):  # III
            special(give_back=True)
        elif (spell_flag := next(((key, value) for rx, key, value in _HIVE_FLAGS if key in _SPELL_FLAGS and rx.match(ln)), None)):
            profile["hive"][spell_flag[0]] = spell_flag[1]
        else:
            return False
        return True
    flag = next(((key, value) for rx, key, value in _HIVE_FLAGS if rx.match(ln)), None)
    if flag:
        profile["hive"][flag[0]] = flag[1]
        return True
    hit = _BOT_HIT_RE.match(ln)
    if hit:  # Locutus of Borg, Supplementation Node, Co-Option Adjutant, Hive Mind Coprocessor
        what, effects = hit.group(1), _effects_in("")
        if what.startswith("create"):
            effects["tokens"] = [(1, 1, frozenset({"Artifact", "Borg"}), False, 1, frozenset())]
        elif "draw a card" in what:
            effects["draw"], effects["lose"] = 1, int("pay 1 life" in what)
        rule = {"types": frozenset({"Artifact"}), "kw": None, "nontoken": False, "per_creature": True, "when": "hit", **_boosted(effects, red)}
        if "counter" in what:
            rule["counter_self"] = 1
        profile["team_hits"].append(rule)
        return True
    if re.match(r"^whenever one or more artifact creatures you control deal combat damage to a player, create a token that's a copy of target artifact token you control\.?$", ln):  # Jurati
        profile["team_hits"].append({"types": frozenset({"Artifact"}), "kw": None, "nontoken": False, "per_creature": False, "when": "hit",
                                     **_boosted(_effects_in(""), red), "copy_art_token": True})
        return True
    shrinks = re.match(r'^artifact creatures you control have menace and "whenever a creature blocks ' + _IT + r', that creature gets -1/-1 until end of turn\."$', ln)
    shared = re.match(r"^artifact creatures you control have ((?:(?:flying|double strike|vigilance|menace|lifelink|trample|haste|reach|first strike|deathtouch)(?:, (?:and )?| and )?)+)(?:ward \{\d\})?\.?(?: \(|$)", ln)
    if shrinks or shared:  # Extraction Integrant; One, Borg Evolved
        words = frozenset({"menace", "blockshrink"}) if shrinks else frozenset(k for k in _COMBAT_KEYWORDS + ("haste",) if k in shared.group(1))
        profile["hive"]["kw_for"] = (*profile["hive"].get("kw_for", ()), (frozenset({"Artifact"}), words))
        return True
    if re.match(r"^(?:battlefront \u2014 )?whenever ~ attacks, creatures you control get \+x/\+x until end of turn, where x is the number of opponents you attacked this turn\.?$", ln):  # Korok
        profile["on_attack"].append({**_boosted(_effects_in(""), red), "pump_foes": True, "scaling": None, "cost": 0, "needs": None})
        return True
    if re.match(r"^when " + _IT + r" enters, mill five cards\. you may put up to two artifact cards from among them into your hand\.?$", ln):  # Transwarp Hub
        special(hub=(5, 2))
        return True
    if re.search(r"when you discard a nonland card this way, put two charge counters on up to one target artifact", ln):  # Seven of Nine (the loot is read as usual)
        profile["hive"]["loot_charge"] = 2
    return False


def _whole_spell(low: str) -> str | None:
    if "each opponent reveals cards from the top of their library until they reveal a creature card. assimilate one of the creature cards" in low:  # Gift of Perfection
        return "assimilate"
    if "draw three cards. then discard two cards unless you discard an artifact card" in low:  # Thirst for Knowledge
        return "thirst"
    if "put x +1/+1 counters on target creature, where x is the number of lands you control" in low and "return all land cards from your graveyard" in low:
        return "sultai_will"
    if "becomes an artifact creature with base power and toughness 4/4 and gains flying" in low:
        return "iron_man"
    if "target noncreature artifact you control becomes a 0/0 artifact creature" in low:
        return "rise_shine"
    if "create a 1/1 colorless borg artifact creature token for each attacking creature" in low:
        return "override"
    if "except it's a 4/4 dragon creature with flying" in low and "greatest mana value among permanents you control" in low:
        return "temur_will"
    return None


def _pick_modes(lines: list[str]) -> list[str]:
    """A "choose one" card does one of its modes: keep the best-scoring one (two for "choose two"; every useful one for "one or both" and
    "one or more"), not all of them added together."""
    out, i = [], 0
    while i < len(lines):
        out.append(lines[i])
        head = _MODE_HEADER_RE.search(lines[i])
        i += 1
        if not head:
            continue
        block = []
        while i < len(lines) and lines[i].startswith("\u2022"):
            block.append(lines[i])
            i += 1
        ranked = sorted(block, key=_mode_score, reverse=True)
        how = head.group(1)
        keep = (ranked if how in ("one or both", "one or more", "any number") else ranked[:{"two": 2, "three": 3}.get(how, 1)])
        if how in ("one or both", "one or more", "any number"):
            keep = [m for m in ranked if _mode_score(m) >= 1] or ranked[:1]
        out.extend(m for m in block if m in keep)
    return out


def _profile(entry: CardEntry, info: dict, stats: dict, keep: bool = False) -> dict | None:
    """What the card adds to the clock, or None when it adds nothing the engine understands (`keep`: return it anyway)."""
    text = info.get("oracle_text") or ""
    type_line = entry.type_line or info.get("type_line") or ""
    mv = int(entry.cmc or info.get("cmc") or 0)
    name = entry.name
    low = text.lower()
    # legendary cards refer to themselves by a short name: "Kaalia", "Edgar Markov" for "Edgar Markov"
    front = name.split(" // ")[0]
    short = front.split(",")[0]
    aliases = {name, front, short, short.split(" of ")[0]}
    first = short.split()[0] if short.split() else ""
    if "Legendary" in type_line and first.lower() not in ("the", "a", "an"):  # "The Borg Queen" is not called "The"
        aliases.add(first)
    if "Legendary" in type_line and len(short.split()) >= 3:  # "Captain Jean-Luc Picard" calls himself "Captain Picard"
        aliases.add(f"{short.split()[0]} {short.split()[-1]}")
    for alias in sorted(aliases, key=len, reverse=True):
        low = re.sub(r"(?<!\w)" + re.escape(alias.lower()) + r"(?!\w)", "~", low)  # whole words: "Pawn" is not in "spawn"
    low = re.sub(r"\bthis (?:creature|permanent|artifact|enchantment|equipment|aura|spell|vehicle|spacecraft|land)\b", "~", low)
    lines = [ln.strip() if _REMINDER_IS_EFFECT_RE.search(ln) else _REMINDER_RE.sub("", ln).strip() for ln in low.split("\n")]
    # a card for "target player" is a card for you (the goldfish picks itself): Cost of Brilliance, Gleaming Splendor's second target is an opponent's
    lines = ["job select (when ~ enters, create a 1/1 colorless hero creature token, then attach this to it.)" if ln == "job select" else ln for ln in lines]
    lines = [re.sub(r"\btwo target players each draw a card\b", "draw a card", ln) for ln in lines]
    lines = [re.sub(r"\btarget player creates (an? [^.]*? creature token)", r"create \1", ln) for ln in lines]  # Atlantis Attacks: the goldfish takes it
    lines = [re.sub(r"\beach opponent discards two cards and loses\b", "each opponent loses", ln) for ln in lines]  # Junji: they hold no cards to us
    lines = [re.sub(r"\btarget player draws (\w+ cards?)( and loses (\d+) life)?", lambda m: f"draw {m.group(1)}" + (f" and you lose {m.group(3)} life" if m.group(2) else ""), ln) for ln in lines]
    # what only happens on a flashback isn't part of the first cast (Moment of Glory), and tokens counted off creatures
    # you gave up for them aren't free ones (The Eagles Are Coming!)
    # Nor are the tokens Pongify gives the creature's controller yours, and recruit's draw is discarded again
    lines = [re.sub(r" ?(?:then )?if (?:this spell|~) was cast from a graveyard, [^.]*\.|[^.]*\bcreate [^.]*\bfor each creature returned[^.]*\."
                    r"|[^.]*\b(?:its|that \w+'s) controller (?:creates|draws) [^.]*\.|[^.]*\bif (?:it|that \w+|that permanent) was attacking, [^.]*\.|draw a card, then discard a card\. (?=if you discarded)"
                    r"|[^.]*\bwhen (?:its|~'s) power becomes [^.]*\."
                    r"|\bcreate [^.]*? token[^.]*? if there (?:are|is) [^.]*\.", "", ln).strip()
             for ln in lines]
    # Survival's choices and land animation, read as the best of them: a +1/+1 counter, a 3/3 body (Reluctant Role Model, Rootwise Survivor)
    lines = [re.sub(r"put a flying, lifelink, or \+1/\+1 counter on it", "put a +1/+1 counter on ~", ln) for ln in lines]
    lines = [re.sub(r"put three \+1/\+1 counters on up to one target land you control\. that land becomes a 0/0 elemental creature in addition to its other types[^.]*\.", "create a 3/3 green elemental creature token.", ln) for ln in lines]
    if categorize(type_line) not in ("Instants", "Sorceries"):
        lines = _merge_modes(lines)
    # a modal ability that waits for something to happen isn't a list of things you get when the permanent arrives
    waiting, kept = False, []
    for ln in lines:
        if not ln.startswith("\u2022"):
            waiting = bool(re.match(r"(?:[a-z' ]{3,24} \u2014 )?(?:whenever|at the beginning|when ~ dies)", ln))
        elif waiting and categorize(type_line) not in ("Instants", "Sorceries"):
            continue
        kept.append(ln)
    lines = _pick_modes(kept)
    if any(ln.startswith("\u2022 jeskai \u2014 ") for ln in lines):  # Windcrag Siege: "choose Mardu or Jeskai" as it enters: the Goblin a turn is the one the goldfish takes
        lines = [re.sub(r"^\u2022 jeskai \u2014 ", "", ln) for ln in lines if not ln.startswith("\u2022 mardu \u2014 ")]
    # a Case's solved ability, and one that is only had while you control something, aren't there on arrival
    gateway_solved = "solved \u2014 creatures you control get +1/+0." in lines  # Gateway Express: given out once the case is solved
    lines = [ln for ln in lines if ln and not ln.startswith("solved \u2014 ") and not _HAS_WHILE_RE.match(ln)]
    saga = "Saga" in type_line and "Land" not in type_line
    if saga:
        lines = [ln for ln in lines if not re.match(r"(?:[ivx]+)(?:, [ivx]+)* \u2014 ", ln)]
    for ln in list(lines):  # afterlife N is a death trigger that makes N Spirits
        for part in re.split(r"[,;] ", ln.split(" (")[0]):
            afterlife = re.fullmatch(r"afterlife (\d+)", part)
            if afterlife and "Creature" in type_line:
                lines.append(f"when ~ dies, create {afterlife.group(1)} 1/1 white and black spirit creature tokens with flying.")
    paid_tap = _TAP_PAID_HIT_RE.search(low)
    is_creature = "Creature" in type_line
    is_permanent = categorize(type_line) not in ("Instants", "Sorceries")
    red = "R" in (entry.mana_cost or info.get("mana_cost") or "")
    profile: dict = {"on_cast": [], "landfall": [], "burn": 0, "floor": False, "red": red,
                     "drain_red": False, "each_turn_red": False, "etb_red": False, "ping_red": False, "burn_red": False, "scaling_red": False,
                     "creature": is_creature, "tokens": [], "etb_gate": None, "drain": 0, "each_turn_tokens": [], "each_turn_drain": 0,
                     "anthem": 0, "type_anthem_more": [], "chosen_anthem": 0, "is_chosen_type": False, "tribe_anthem": None, "pump": 0, "pump_one": 0, "evolve": False, "global_haste": False, "all_haste": False, "haste": False, "enters_tapped": False, "stun": 0, "clamp": None, "untap_by": None, "attack_lands": 0, "attack_counter": 0, "double_strike": False,
                     "on_attack": [], "cheat": None, "type_anthem": None, "mill": 0, "etb_special": [], "mass_polymorph": False,
                     "death": [], "sacrifice": None, "recast": False, "yard_lands": False, "transform": None, "back": None,
                     "each_turn_scaling": None, "each_turn_mill": 0, "self_scaling": None, "cast_milled": False, "return_lands": False, "estimated": False, "subtypes": set(), "power": 0,
                     "scaling": None, "scaling_gain": False, "extra_combat": None, "ping": 0, "etb_ping": 0, "art_ping": 0, "art_grow": 0, "harness": None, "color_anthem": 0, "sac_grow": False, "braids": 0, "yard_haste": False, "skip_draw": False, "top_play": False, "token_drain": 0, "story": False, "no_lands": False, "teamwork_tap": None, "evade_historic": False, "gain_plus": 0, "gain_twice": 0, "life_anthem": None, "lands_untapped": False, "double_draws": False, "charge_count": None, "charge_mana": "", "ozolith": False, "ozolith_move": False, "sac_ten": 0, "sac_ten_cost": 0, "exile_discards": False, "life_draw": False, "loyalty_tokens": None, "artifact_dragons": False, "artifact_trio": False, "token_draw": 0, "gain_draw": False, "loyalty": None, "activated": [], "equipment": None, "aura": None,
                     "doubles": None, "chosen_doubles": False, "stifle": None, "outlet": None, "draw_punish": [], "extra_draws": 0,
                     "enters_counters": 0, "enters_scaled": [], "increment": False, "each_turn_counters": [], "counter_boost": None, "token_boost": False, "on_counters": [],
                     "creature_enters": [], "discount": None, "life_pips": None, "mana": None,
                     "dies_to": None, "revive": None, "returns_dead": False, "copies": None, "attach_equipment": False,
                     "lifelink": False, "global_lifelink": False, "gain": 0, "lose": 0, "creature_gain": 0, "each_turn_gain": 0, "each_turn_lose": 0, "burden_lose": False,
                     "on_gain": [], "end_step_life": False, "opp_upkeep": 0, "opp_upkeep_red": False, "opp_lost": [],
                     "attack_sacrifice": None, "emblem": None, "loyalty_gain": None, "pact": None, "draw_on_loss": False, "tribe_mill_cast": None, "opp_cast": None,
                     "army_tempts": False, "tempt_wheel": 0, "cascade": 0,
                     "copy_prepared": False, "prepare_when": (), "prepare": None, "turns_back": 0,
                     "each_turn_treasure": 0, "each_turn_tempt": 0, "connect_treasure": 0, "ring_draw": 0, "connect_draw": 0, "yard_leave": [], "team_hit_draw": None, "team_hits": [], "hit_draw": None, "hit_effects": [], "on_tempt": [], "has_cascade": 0,
                     "toughness": 0, "keywords": frozenset(), "team_kw": frozenset(),
                     "storm": False, "extort": 0, "toxic": 0, "mobilize": 0, "annihilator": 0,
                     "grants": [], "empower": 0, "devotion_gate": None, "fleeting": None, "shrunk": 0, "walls_attack": None, "flash": False,
                     "own_attack": None, "unwall": None, "toughness_hits": None, "anthem_gap": 0, "wall_enters": [], "creature_arrivals": [], "enchant_arrivals": [], "on_scry": [], "art_arrivals": [], "you_attack": [],
                     "attack_hits": [], "tap_hits": [], "enter_bite": None, "aura_bite": False,
                     "reflect": None, "creature_burn": 0, "sweep": None, "fling": None, "gear_drain": False,
                     "per_creature_less": False, "burn_any": False, "anthem_other": False, "haste_who": None, "punisher": 0,
                     "scaling_one": False, "art_lender": False, "art_flyer": False, "art_mimic": False, "flesh": False, "cast_crews": False, "food_ping": False, "food_burn": False, "food_untap": False, "flesh_weak": False, "hive": {}, "art_copy": 0, "free_spells": False, "any_creature_mana": False, "enter_counter": None, "tribe_drop": None, "winged_return": False, "ability_draw": False, "discard_land": False, "discard_other": None, "attack_ds": None, "drawn_army": False, "plan": None, "yard_arrive": [], "blood": False, "copy_self": 0, "pages": None, "yard_use": None, "chapters": [], "hoard_saga": None, "each_turn_discard": 0, "extra_drops": 0, "hand_size": None, "land_tax": 0, "behind_fetch": 0, "discounts": [], "crew": 0, "station": 0, "x_use": None, "end_double": False, "cda": None, "self_boost": [], "combat_pump": [], "combat_counters": False, "regenerate": None, "yard_return": None, "end_if": [], "team_pump": [], "draw_trigger": [], "their_draw_step": 0, "cast_self": [], "on_self_counters": []}
    if paid_tap and is_creature:
        profile["tap_hits"].append({"amount": int(paid_tap.group(1)), "each": False, "cost": 1})
    is_equipment, is_aura = "Equipment" in type_line, "Aura" in type_line
    equip_bonus = equip_haste = equip_tough = 0
    equip_cost = equip_legend = equip_base = None    # None: not printed ("equip {0}" is a real, free cost)
    equip_double = equip_combat = equip_less_power = False
    equip_hits: list[dict] = []
    equip_swings: list[dict] = []
    clamp_effects, clamp_shrinks = None, 0
    living_weapon = False
    trigger_double = False  # Wizard's Staff: what the wearer's triggered abilities do, they do twice
    attach_free = False
    leveled = False
    is_vehicle = "Vehicle" in type_line and not is_creature
    if is_vehicle:  # a Vehicle is a creature only while crewed: it keeps its own size and keywords for the turns it is
        crew = next((int(m.group(1)) for m in (re.match(r"^crew (\d+)", ln) for ln in low.split("\n")) if m), 0)
        profile["crew"] = crew
    if "Spacecraft" in type_line and not is_creature and any(ln.startswith("station") for ln in low.split("\n")):
        # a Spacecraft is a creature once it holds enough charge counters: the biggest "N+" line is the one that gives it its size
        profile["station"] = max((int(m.group(1)) for m in (re.match(r"^(\d+)\+ \|", ln) for ln in low.split("\n")) if m), default=0)
        # Synthesizer Labship's combat ability is the one "N+" line followed: the game checks its two counters
        for words, key in (("2+ | {1}, {t}, sacrifice a land: draw two cards. you may play an additional land this turn", "hull_draw"),
                           ("3+ | you may play an additional land on each of your turns", "station_drop"),
                           ("1+ | at the beginning of combat on your turn, put your choice of a +1/+1 counter or two charge counters", "inspirit"),
                           ("3+ | whenever you cast an artifact spell, draw a card. put a charge counter on", "uthros")):
            if words in low:
                profile["hive"][key] = int(words[0])
        profile["art_flyer"] = "2+ | at the beginning of combat on your turn, up to one other target artifact you control becomes an artifact creature" in low
        # what the "N+" lines give only counts once it is charged: not read, rather than counted from the start
        lines = [ln for ln in lines if not re.match(r"^\d+\+ \|", ln.lower())]
        low = "\n".join(ln for ln in low.split("\n") if not re.match(r"^\d+\+ \|", ln))
    rows = [re.match(r"^(\d+)(?:—(\d+))? \| you gain (\d+) life\.?$", ln) for ln in low.split("\n")]
    if any(rows) and any(ln.startswith("whenever ~ attacks, roll a d20") for ln in low.split("\n")):
        # a d20 table of life gains: the average of the table on each attack, not the rows added together
        mean = sum((int(m.group(2) or m.group(1)) - int(m.group(1)) + 1) * int(m.group(3)) for m in rows if m) / 20
        lines = [ln for ln in lines if not re.match(r"^\d+(?:—\d+)? \| ", ln.lower()) and not ln.lower().startswith("whenever ~ attacks, roll a d20")]
        lines.append("whenever ~ attacks, you gain %d life." % round(mean))
        low = "\n".join(ln.lower() for ln in lines)
    if is_creature or ((is_vehicle and profile["crew"]) or profile["station"]):
        raw = (stats.get(normalize_name(name)) or {}).get("p")
        profile["power"], profile["estimated"] = _power(raw, mv)
        if "—" in type_line:
            profile["subtypes"] = set(type_line.split("—", 1)[1].split())
        if "Artifact" in type_line:
            profile["subtypes"] = profile["subtypes"] | {"Artifact"}
        if re.search(r"(?im)^changeling\b", text) or "changeling" in low.split("\n")[0]:
            profile["subtypes"] = profile["subtypes"] | _creature_types() | {"Changeling"}  # every creature type
        keyword_lines = [
            {k.strip() for k in ln.split(" (")[0].split(",")} for ln in lines
            if ln.split(" (")[0].split(",")[0].strip().split(" ")[0] in {w.split(" ")[0] for w in _KEYWORDS}
        ]
        keywords = set().union(*[ks for ks in keyword_lines
                                 if all(k in _KEYWORDS or k.startswith(("ward", "protection from")) for k in ks)]) if keyword_lines else set()
        profile["haste"] = "haste" in keywords
        profile["flash"] = "flash" in keywords
        profile["double_strike"] = "double strike" in keywords
        profile["lifelink"] = "lifelink" in keywords
        unblockable = {"unblockable"} if any(ln.startswith("~ can't be blocked") and "except" not in ln and " by " not in ln and " if " not in ln and "as long as" not in ln and "while" not in ln for ln in lines) else set()
        cannot_block = {"can't block"} if any(ln.startswith("~ can't block") for ln in lines) else set()
        if any(re.match(r"~ can't attack(?: or block)?\.", ln) for ln in lines):
            keywords = keywords | {"defender"}
        profile["keywords"] = frozenset({k for k in keywords if k in _COMBAT_KEYWORDS} | unblockable | cannot_block)
        printed = (stats.get(normalize_name(name)) or {}).get("t")
        profile["toughness"] = int(printed) if printed is not None and str(printed).isdigit() else max(1, profile["power"])
    is_planeswalker = "Planeswalker" in type_line
    loyalty_abilities = []
    whole = " ".join(lines)
    gate = _DEVOTION_GATE_RE.search(whole)
    if gate and is_creature:
        profile["devotion_gate"] = ([_COLOR_WORDS[w] for w in gate.groups()[:2] if w in _COLOR_WORDS], _num(gate.group(3)))
    walls = _wall_rules(low)
    if is_permanent:
        profile["walls_attack"], profile["toughness_hits"] = walls["walls_attack"], walls["toughness_hits"]
        profile["unwall"] = walls["unwall"]
        profile["own_attack"] = walls["own_attack"] if is_creature else None
    profile["recast"] = is_permanent and bool(_RECAST_RE.search(whole))
    profile["yard_lands"] = is_permanent and "you may play lands from your graveyard" in whole
    if is_permanent:
        profile["extra_drops"] = _extra_drops_of(whole)[0]
        profile["hand_size"] = _hand_rule(whole)
        profile["discounts"] = _global_cuts_of(lines)
        tax = _LAND_TAX_RE.search(whole)
        profile["land_tax"] = _NUMBER_WORDS.get(tax.group(1), 3) if tax else 0
        profile["behind_fetch"] = int(bool(_BEHIND_FETCH_RE.search(whole)))
    if is_creature and re.search(r"(?:^|\n)~'s power and toughness are each equal to the number of lands you control", low):
        profile["cda"] = "lands"  # its size is the lands in play: it is built from 0 and read off the table
    if is_creature and re.search(r"(?:^|\n)~'s power and toughness are each equal to the number of cards in your hand", low):
        profile["cda"] = "hand"  # Psychosis Crawler: the hand at the time it fights
    if is_creature and re.search(r"(?:^|\n)~'s power and toughness are each equal to the number of cards in all graveyards", low):
        profile["cda"] = "all_yards"
    if gateway_solved:
        profile["hive"]["gateway_solved"] = True
    if is_creature and re.search(r"(?:^|\n)~'s power and toughness are each equal to the number of cards in your opponents' graveyards", low):
        profile["cda"] = "foe_yards"
        profile["hive"]["aberration_cda"] = True
    if "where x is the number of charge counters on ~" in low and "~ enters tapped." in low.split("\n"):  # Empowered Autogenerator: no mana the turn it comes
        profile["hive"]["autogen_tapped"] = True
    if "{5}, {t}: create a blood token. this ability costs {1} less to activate for each vampire you control." in low:  # Voldaren Estate
        profile["hive"]["estate"] = True
        lines = [x for x in lines if not x.lower().startswith("{5}, {t}: create a blood token.")]
    if "enters or attacks, choose one" in low and "put a hero creature card from your hand onto the battlefield" in low:  # Avengers Quinjet
        profile["hive"]["quinjet"] = tuple(kind for kind, words in (("hand", "put a hero creature card from your hand onto the battlefield"), ("yard", "return target hero creature card from your graveyard to your hand")) if words in low)
        lines = [x for x in lines if not x.startswith("\u2022") and "enters or attacks, choose one" not in x.lower()]
    if "at the beginning of your first main phase, choose one or more" in low and "sell contraband" in low:  # Black Market Connections
        profile["hive"]["market"] = tuple(kind for kind, words in (("gold", "sell contraband"), ("card", "buy information"), ("hire", "hire a mercenary")) if words in low)
        lines = [x for x in lines if not x.startswith("\u2022") and "choose one or more" not in x.lower()]
    if "remove x counters from an artifact or creature you control: choose one" in low:  # Moxite Refinery
        profile["hive"]["moxite"] = tuple(kind for kind, words in (("charge", "put x charge counters on target artifact"), ("plus", "put x +1/+1 counters on target creature")) if words in low)
        lines = [x for x in lines if not x.startswith("\u2022") and "remove x counters from" not in x]
    if "whenever one or more dragons you control deal combat damage to an opponent, choose one that hasn't been chosen this turn" in low:  # Parapet Thrasher
        profile["hive"]["parapet"] = tuple(kind for kind, words in (("burn", "deals 4 damage to each other opponent"), ("exile", "\u2022 exile the top card of your library. you may play it this turn")) if words in low)
        profile["team_hits"].append({"types": frozenset({"Dragon"}), "kw": None, "nontoken": False, "per_creature": False, "when": "hit",
                                     **_boosted(_effects_in(""), red), "parapet": True})
        lines = [x for x in lines if not x.startswith("\u2022") and "hasn't been chosen this turn" not in x]
    if "as ~ enters, choose khans or dragons" in low:  # Frontier Siege
        profile["hive"]["siege"] = tuple(kind for kind, words in (("khans", "add {g}{g}"), ("dragons", "have it fight target creature")) if words in low)
        lines = [x for x in lines if not x.startswith("\u2022") and "choose khans or dragons" not in x]
    lines = [x.replace(' with "whenever a land you control enters, this token gets +1/+0 until end of turn."', "") for x in lines]  # the Chocobo birds (kept in _prepare)
    bulleted = lambda *words: all(w in low for w in words)
    drop_modes = lambda head: [x for x in lines if not x.startswith("\u2022") and head not in x]
    if bulleted("enters or attacks, choose one. if you have no cards in hand", "discard a card, then draw a card", "officer creature token", "creatures you control get +1/+0"):  # Kirk
        profile["hive"]["kirk"] = True
        lines = drop_modes("enters or attacks, choose one")
    elif bulleted("enters, choose one", "scry 2", "you gain 3 life", "exile another target creature you own"):  # Charming Prince
        profile["etb_special"].append({**_boosted(_effects_in(""), red), "prince": True})
        lines = drop_modes("enters, choose one")
    elif bulleted("enters, choose one", "tap target creature", "untap target creature", "draw a card, then discard a card"):  # Divining Duelist
        profile["etb_special"].append({**_boosted(_effects_in(""), red), "loot_one": True})
        lines = drop_modes("enters, choose one")
    elif bulleted("choose one or both", "return target villain card from your graveyard", "return target hero card from your graveyard"):  # Decoy Ploy
        profile["etb_special"].append({**_boosted(_effects_in(""), red), "decoy": True})
        lines = drop_modes("choose one or both")
    elif bulleted("choose one that hasn't been chosen", "deals 4 damage to any target and you gain 4 life", "draw two cards", "you lose the game"):  # Demonic Pact
        profile["hive"]["demonic"] = True
        lines = drop_modes("hasn't been chosen")
    elif bulleted("choose one or more", "remove a lore counter from target saga", "put a lore counter on target saga"):  # Clash of the Eikons
        profile["etb_special"].append({**_boosted(_effects_in(""), red), "lore_again": True})
        lines = drop_modes("choose one or more")
    if "sacrifice an artifact. if you do, put two +1/+1 counters on ~" in low and "destroy up to one target artifact" in low:  # Gearbane Orangutan
        profile["etb_special"].append({**_boosted(_effects_in(""), red), "orangutan": True})
        lines = [x for x in lines if not x.startswith("\u2022") and "choose one" not in x]
    elif "tap target nonland permanent" in low and "untap target nonland permanent" in low and "enters, choose one" in low:  # Giant-Sized Flying Ant
        profile["etb_special"].append({**_boosted(_effects_in(""), red), "tap_blocker": True})
        lines = [x for x in lines if not x.startswith("\u2022") and "choose one" not in x]
    if "choose one that hasn't been chosen" in low and "mana value of the chosen quality" in low:  # Gollum, Riddle Master
        modes = [w for w, said in (("drain", "each opponent loses 2 life and you gain 2 life"), ("draw", "draw a card"), ("counter", "put a +1/+1 counter on ~")) if said in low]
        profile["hive"]["riddles"] = tuple(modes) if "as ~ enters, choose odd or even" in low else ()
        lines = [x for x in lines if not x.startswith("\u2022") and "chosen" not in x and "choose odd or even" not in x]
    if "landfall \u2014 whenever a land you control enters, choose one" in low and "untap target creature you control" in low:  # Elven Raft-Steerer
        profile["hive"]["raft"] = True
        lines = [x for x in lines if not x.startswith("\u2022") and "choose one" not in x]
    if "choose up to two. return those cards from your graveyard to your hand" in low and all("target " + w + " card" in low for w in ("artifact", "creature", "enchantment", "land")):  # Call Damage Control
        profile["etb_special"].append({**_boosted(_effects_in(""), red), "regrow_modes": True})
        lines = [x for x in lines if not x.startswith("\u2022") and "choose up to two" not in x]
    if "whenever ~ becomes blocked, choose one" in low and "create a treasure token" in low and "gains control of target horse you control" in low:  # Bill Ferny
        profile["hive"]["ferny"] = True
        lines = [x for x in lines if not x.startswith("\u2022") and "becomes blocked, choose one" not in x]
    if re.search(r"when (?:~|this creature) enters, choose one", low) and "double the number of +1/+1 counters on" in low and "fights target creature you don't control" in low:  # Voracious Hydra
        profile["hive"]["double_enter"] = True
        lines = [x for x in lines if not x.startswith("\u2022") and "enters, choose one" not in x]
    if all(x in low for x in ("whenever another creature you control enters, choose one that hasn't been chosen this turn", "put a +1/+1 counter on", "create a food token", "scry 1")):  # Lita
        profile["hive"]["lita"] = ["counter", "food", "scry"]
        lines = [x for x in lines if not x.startswith("\u2022") and "hasn't been chosen this turn" not in x]
    if "whenever one or more cards leave your graveyard, choose one that hasn't been chosen this turn" in low:  # Teval's Judgment
        profile["hive"]["judgment"] = tuple(kind for kind, words in (("draw", "\u2022 draw a card"), ("treasure", "\u2022 create a treasure token"),
                                                                     ("zombie", "\u2022 create a 2/2 black zombie druid creature token")) if words in low)
        lines = [x for x in lines if not x.startswith("\u2022") and "hasn't been chosen this turn" not in x]
    profile["self_boost"] = (_self_boosts(lines) + _attack_boosts(lines)) if is_creature else []
    for ln in lines if is_permanent else ():  # "At the beginning of combat on your turn, another target creature you control gets +1/+0"
        pumped_at = _COMBAT_PUMP_RE.match(ln)
        if pumped_at:
            x_power = "x" in pumped_at.group(3)
            profile["combat_pump"].append({"other": bool(pumped_at.group(1)), "targets": 2 if pumped_at.group(2) == "two" else 1,
                                           "power": None if x_power else int(pumped_at.group(3)), "x_power": x_power})
        counters_at = _COMBAT_COUNTERS_RE.match(ln)
        if counters_at:
            profile["combat_counters"] = "haste" if counters_at.group("haste") else True  # Halana and Alena: the creature it picks can attack at once
        drawn_for = _DRAW_TRIGGER_RE.match(ln)
        if drawn_for:  # "Whenever you draw a card, each opponent loses 1 life" / "...your second card each turn, put a +1/+1 counter on ~"
            said = drawn_for.group(2).split(". ")[0]
            gained = _effects_in(said)
            if _has_effect(gained) and not said.startswith(("if ", "you may pay")):
                profile["draw_trigger"].append({"when": "each" if drawn_for.group(1) == "a card" else "second", **_boosted(gained, red)})
    profile["x_use"] = _x_use_of(low, entry.mana_cost or info.get("mana_cost") or "")
    special = _whole_spell(low)
    if special:  # Collective Override, Will of the Temur: both modes count the board, so the game plays the whole card
        profile["etb_special"].append({**_boosted(_effects_in(""), red), special: True})
        lines = []
    if is_permanent and re.search(r"remove a counter from (?:~|this creature): choose one", low):  # Reconnaissance Partition: a mode for each counter
        profile["hive"]["partition"] = tuple(kind for kind, words in (("land", "search your library for a basic land card"), ("draw", "\u2022 draw a card")) if words in low)
        lines = [ln for ln in lines if not (ln.startswith("\u2022") or "remove a counter from" in ln)]
    profile["mass_polymorph"] = bool(_MASS_POLYMORPH_RE.search(whole))
    profile["end_double"] = is_permanent and bool(re.search(r"at the beginning of each end step, each opponent loses life equal to the life that player lost this turn", whole))  # Archfiend of Despair
    profile["self_scaling"] = "greatest" if _GRAVE_GREATEST_RE.search(whole) else "count" if _GRAVE_COUNT_RE.search(whole) else None
    profile["cast_milled"] = is_permanent and bool(_CAST_MILLED_RE.search(whole))
    profile["return_lands"] = "return all land cards from your graveyard to the battlefield" in whole
    flip = _COUNTER_FLIP_RE.search(whole)
    if flip:
        profile["transform"] = {"spell_mv": _num(flip.group(1)), "need": _num(flip.group(2))}
    profile["prepare_when"] = tuple(when for when, rx in _PREPARE_WHEN if rx.search(whole)) if is_creature else ()
    for ln in lines:
        if _hive_line(ln, profile, red, is_permanent):
            continue
        made_artifact = next((key for rx, key in _ARTIFACT_LINES if re.match(rx, ln)), None) if is_permanent else None
        if made_artifact:
            profile[made_artifact] = True
            continue
        if any(rx.search(ln) for _, rx in _PREPARE_WHEN):
            continue
        if _COPY_PREPARED_RE.match(ln) and is_permanent:
            profile["copy_prepared"] = True
            continue
        keywords_here = [part.strip() for part in re.split(r"[,;] ", ln.split(" (")[0])]
        for part in keywords_here:  # keywords with a number, and the ones that aren't about the creature's body
            numbered = re.fullmatch(r"(toxic|mobilize|annihilator) (\d+)", part)
            if numbered:
                profile[numbered.group(1)] += int(numbered.group(2))
                if numbered.group(1) == "toxic":
                    profile["keywords"] = profile["keywords"] | {"toxic"}
            elif part == "storm" and not is_permanent:
                profile["storm"] = True
            elif part == "extort" and is_permanent:
                profile["extort"] += 1
            elif part in ("persist", "undying") and is_creature:
                profile["revive"] = {"counter": -1 if part == "persist" else 1, "clean": "minus" if part == "persist" else "plus",
                                     "stun": 0, "tapped": False, "times": 1, "delay": False}
            elif part in ("prowess", "exalted", "infect") and is_permanent:
                profile["keywords"] = profile["keywords"] | {part}
        if "cascade" in keywords_here:  # cascade printed on the card itself
            profile["has_cascade"] += keywords_here.count("cascade")
            continue
        ring = _RING_DRAW_RE.match(ln)
        if ring and is_permanent:
            profile["ring_draw"] = int(ring.group(1))
            continue
        left = _YARD_LEAVE_RE.match(ln)
        if left and is_permanent:
            said = _effects_in(left.group(3).split(". ")[0] if "you draw a card and you lose" not in left.group(3) else left.group(3))
            if _has_effect(said) or said["gain"] or said["lose"]:
                profile["yard_leave"].append({"creatures": bool(left.group(1)), "mine": bool(left.group(2)), "once": bool(left.group(4)) or "triggers only once" in ln,
                                              **_boosted(said, red)})
                continue
        team_hit = _TEAM_HIT_DRAW_RE.match(ln)
        if team_hit and is_permanent:
            profile["team_hit_draw"] = {"each": bool(team_hit.group(1)), "counters": bool(team_hit.group(2))}
            continue
        team_hits = _TEAM_HITS_RE.match(ln) if is_permanent and not _CONNECT_TREASURE_RE.match(ln) else None
        if team_hits:  # "whenever one or more Ninja or Rogue creatures you control deal combat damage to a player, create a Treasure token"
            effect = team_hits.group(6).split(". ")[0].rstrip(".").replace(" on ~", " on ~")
            effects = _effects_in(effect)
            if team_hits.group(5).startswith("deal") and effect == "draw that many cards":  # Starwinder: a card for each point of combat damage
                profile["team_hits"].append({"types": _types_in(team_hits.group(3)), "kw": team_hits.group(4), "nontoken": bool(team_hits.group(2)), "per_creature": team_hits.group(1) is not None,
                                             "when": "hit", "draw_damage": True, **_boosted(_effects_in(""), red)})
                continue
            if _has_effect(effects) and not effect.startswith(("if ", "you may pay", "each player", "that player exiles")):
                profile["team_hits"].append({"types": _types_in(team_hits.group(3)), "kw": team_hits.group(4), "nontoken": bool(team_hits.group(2)), "per_creature": team_hits.group(1) is not None,
                                             "when": "attack" if team_hits.group(5).startswith("attack") else "hit", **_boosted(effects, red)})
                continue
        hit_draw = _CONNECT_DRAW_RE.match(ln)
        if hit_draw and is_permanent:
            profile["connect_draw"] = _num(hit_draw.group(1))
            continue
        if is_creature and re.match(r"^whenever ~ deals combat damage to a player, you may mill that many cards\. if you do, you may put a creature card from among them into your hand\.?$", ln):  # Barrowgoyf
            profile["hit_effects"].append({**_boosted(_effects_in(""), red), "hit_dig": True})
            continue
        if is_creature and re.match(r"^whenever ~ deals combat damage to a player, each player discards their hand, then draws seven cards\.?$", ln):  # Dragon Mage
            profile["hit_effects"].append({**_boosted(_effects_in(""), red), "wheel": 7})
            continue
        if is_permanent and re.match(r"^when ~ dies, you lose (\d+) life\.?$", ln):  # Haakon
            profile["death"].append({"only": True, "self": True, "nontoken": False, "type": "creature", "nondecayed": False, "min_power": 0, "hit_power": False,
                                     **_boosted({**_effects_in(""), "lose": int(re.search(r"\d+", ln).group())}, red)})
            continue
        if is_permanent and re.match(r"^whenever ~ or another creature you control dies, if it had counters on it, put (?:its|those) counters on up to one target creature(?: you control)?\.?$", ln):  # Host of the Hereafter
            profile["death"].append({"whose": "mine", "self": True, "nontoken": False, "type": "creature", "nondecayed": False, "min_power": 0, "hit_power": False,
                                     "cond": "counter", **_boosted(_effects_in(""), red), "move_counters": True})
            continue
        if is_permanent and re.match(r"^when ~ dies, return another target non-bear creature card with mana value less than or equal to ~'s power from your graveyard to the battlefield\.?$", ln):  # Fiendish Panda
            profile["death"].append({"only": True, "self": True, "nontoken": False, "type": "creature", "nondecayed": False, "min_power": 0, "hit_power": False,
                                     **_boosted(_effects_in(""), red), "raise_by_power": "Bear"})
            continue
        if is_permanent and re.match(r"^when ~ dies, if it isn't a token, create a token that's a copy of it\.?$", ln):  # Sphinx of False Conclusions
            profile["death"].append({"only": True, "self": True, "nontoken": True, "type": "creature", "nondecayed": False, "min_power": 0, "hit_power": False,
                                     **_boosted(_effects_in(""), red), "copy_back": True})
            continue
        if is_permanent and re.match(r"^whenever ~ or another vampire you control dies, you may pay \{b\}\. if you do, target player loses 2 life and you gain 2 life\.?$", ln):  # Kalastria Highborn
            profile["death"].append({"whose": "mine", "self": True, "nontoken": False, "type": "vampire", "nondecayed": False, "min_power": 0, "hit_power": False,
                                     **_boosted({**_effects_in(""), "one": 2, "gain": 2}, red), "price": 1})
            continue
        if is_permanent and re.match(r"^when ~ enters, if you control three or more creatures, return target permanent card from your graveyard to your hand\.?$", ln):  # Dundoolin Weaver
            profile["etb_special"].append({**_boosted(_effects_in(""), red), "regrow": "permanent", "creatures_min": 3})
            continue
        toll = re.match(r"^when ~ enters, sacrifice it unless you (discard a card at random|return another creature you control to its owner's hand)\.?$", ln) if is_creature else None
        if toll:  # Balduvian Horde, Faerie Impostor
            profile["etb_special"].append({**_boosted(_effects_in(""), red), "etb_toll": "random" if "random" in toll.group(1) else "bounce"})
            continue
        if is_creature and re.match(r"^when ~ enters, you may discard your hand and draw cards equal to the damage dealt to target opponent this turn\.?$", ln):  # Knollspine Dragon
            profile["etb_special"].append({**_boosted(_effects_in(""), red), "knoll": True})
            continue
        if is_permanent and re.match(r"^when ~ enters and whenever you gain life, surveil 1\. this ability triggers only once each turn\.?$", ln):  # MACH-1
            profile["etb_special"].append(_boosted({**_effects_in(""), "surveil": 1}, red))
            profile["on_gain"].append({"equal": False, "lotus": False, "once": True, "each_many": False, "some_many": False, **_boosted({**_effects_in(""), "surveil": 1}, red)})
            continue
        own_hit = _HIT_DRAW_RE.match(ln)
        if own_hit and is_creature:
            profile["hit_draw"] = (_num(own_hit.group(1)), _num(own_hit.group(3)) if own_hit.group(2) else 0)
            continue
        own_connect = _SELF_HIT_RE.match(ln)
        if own_connect and is_creature:  # "whenever ~ deals combat damage to a player, create a Treasure / investigate / put a counter on it"
            effect = (own_connect.group(1).rstrip(".") if own_connect.group(1).startswith("roll a d20") else own_connect.group(1).split(". ")[0]).replace(" on it", " on ~")
            effects = _effects_in(effect)
            if _has_effect(effects) and not effect.startswith(("if ", "you may pay", "each player")):
                profile["hit_effects"].append(_boosted(effects, red))
                continue
        connect = _CONNECT_TREASURE_RE.match(ln)
        if connect and is_permanent:
            profile["connect_treasure"] += _num(connect.group(1))
            continue
        tempted_by = _ON_TEMPT_RE.match(ln)
        if tempted_by and is_permanent and not _TEMPT_WHEEL_RE.match(ln):
            effects = _effects_in(tempted_by.group(1))
            if _has_effect(effects) and not tempted_by.group(1).startswith(("if ", "you may pay")):
                profile["on_tempt"].append(_boosted(effects, red))
            continue
        temple = _TEMPLE_BACK_RE.search(ln)
        if temple:
            profile["turns_back"] = int(temple.group(1))
            continue
        granted_to_walkers = _GRANT_WALKERS_RE.match(ln) if is_permanent else None
        if granted_to_walkers:  # "planeswalkers you control have "[−2]: ...": one more ability each of them can choose
            for cost_text, effect in _GRANTED_ABILITY_RE.findall(granted_to_walkers.group(1)):
                effects = _effects_in(effect)
                if _has_effect(effects) and not effect.startswith(("you may", "when you next")):
                    profile["grants"].append({"cost": int(cost_text.replace("\u2212", "-").replace("+", "")), **_boosted(effects, red)})
            continue
        empower = _EMPOWER_RE.search(_QUOTED_OR_REMINDER_RE.sub("", ln))
        if (empower and not ln.startswith(("whenever", "at the beginning", "[", "counter target"))
                and (not is_permanent or re.match(r"when ~ enters,", ln))):
            profile["empower"] += int(empower.group(1))
        grows = _LOYALTY_GAIN_RE.match(ln) if is_planeswalker else None
        if grows:
            profile["loyalty_gain"] = "life" if grows.group(1) == "you gain life" else "artifact"
            continue
        loyal = _LOYALTY_RE.match(ln) if is_planeswalker else None
        if loyal:
            cost_text = loyal.group(1).replace("\u2212", "-")
            if cost_text.lstrip("+-") == "x":  # X is taken as 3, spent or gained as printed
                cost = -3 if cost_text.startswith("-") else 3
            else:
                cost = int(cost_text.replace("+", ""))
            effects = _effects_in(loyal.group(2))
            if "for each opponent who didn't discard two nonland cards this way, you draw a card" in loyal.group(2):
                effects["draw"] = 2  # three opponents, each often short of two spells to give up
            if "if an insect card was milled this way, put a loyalty counter on" in loyal.group(2):  # Grist: the token and mill repeat
                effects["swarm"], effects["tokens"], effects["mill"] = True, [], 0
            # a plus ability we can't read still builds loyalty; so does gaining life for one that watches for it
            if _has_effect(effects) or cost > 0 or (cost == 0 and effects["gain"]):
                loyalty_abilities.append({"cost": cost, **_boosted(effects, red)})
            continue
        raw_line, ln = ln, _ABILITY_WORD_RE.sub("", ln)
        discount = _DISCOUNT_RE.match(ln)
        if discount and is_permanent:
            words = [w for w in re.findall(r"[a-z]+", discount.group(2)) if w not in ("and", "or")]
            profile["discount"] = {"less": int(discount.group(3)), "other": bool(discount.group(1)), "eminence": "command zone" in ln,
                                   "colors": [_COLOR_WORDS[w] for w in words if w in _COLOR_WORDS], "noncreature": "noncreature" in words,
                                   "types": [w.capitalize() for w in words if w not in _COLOR_WORDS and w != "noncreature"]}
            continue
        life = _LIFE_PIPS_RE.match(ln)
        if life and is_permanent:
            profile["life_pips"] = life.group(1).upper()
            continue
        mana_line = own_mana(ln) if is_permanent and "doesn't untap during your untap step" not in whole else None
        if mana_line:
            profile["mana"] = {**mana_line, **({"tapped": True} if "~ enters tapped." in lines else {})}  # Arc Reactor
            continue
        leaves = _FLEETING_RE.match(ln) if is_creature else None
        if leaves:
            profile["fleeting"] = "returns" if leaves.group(1) == "return" else "dies"
            continue
        shrunk = _ENTERS_SHRUNK_RE.match(ln) if is_creature else None
        if shrunk:
            profile["shrunk"] = _num(shrunk.group(1))
            continue
        if is_creature and re.match(r"^unleash\b", ln):  # you may have it enter with a +1/+1 counter: the goldfish never blocks
            profile["enters_counters"] += 1
            continue
        if is_creature and re.match(r"^increment\b", ln):
            profile["increment"] = True
            continue
        scaled_in = _ENTERS_SCALED_RE.match(ln) if is_creature else None
        if scaled_in:
            what = scaled_in.group(2)
            term = None if what.startswith("color") else _boost_term(what.replace("and/or", "or"))
            if what.startswith("color") or term:
                profile["enters_scaled"].append({"per": _num(scaled_in.group(1)), "term": term})
                continue
        equal = re.match(r"^~ enters(?: the battlefield)? with a number of \+1/\+1 counters on it equal to (?:the number of (.+?)|(the amount of mana spent to cast it))\.?$", ln) if is_creature else None
        if equal:  # Centaur Vinecrasher: the land cards in graveyards; Dyadrine: the mana paid
            term = None if equal.group(2) else _boost_term(equal.group(1))
            if equal.group(2) or term:
                profile["enters_scaled"].append({"per": 1, "term": term, "spent": bool(equal.group(2))})
                continue
        enters = _ENTERS_COUNTERS_RE.match(ln)
        if enters and is_creature:
            profile["enters_counters"] += _num(enters.group(1))
            continue
        boost = _COUNTER_BOOST_RE.match(ln)
        if boost and is_permanent:
            twice = boost.group(1) == "twice that many"
            profile["counter_boost"] = {"plus": 0 if twice else 1, "times": 2 if twice else 1,
                                        "any": "+1/+1" not in ln and "on a creature" not in ln}
            continue
        if _TOKEN_BOOST_RE.match(ln) and is_permanent:
            profile["token_boost"] = True
            continue
        own_counted = _ON_SELF_COUNTERS_RE.match(ln)
        if own_counted and is_creature:  # a creature that does something when it grows
            said = own_counted.group(1).split(". ")[0]
            effects = _effects_in(said)
            if _has_effect(effects) and not said.startswith("if "):
                profile["on_self_counters"].append(_boosted(effects, red))
                continue
        if is_creature and re.match(r"^whenever one or more \+1/\+1 counters are put on another non-hydra creature you control, put a \+1/\+1 counter on ~\.?$", ln):  # Wildwood Scourge
            profile["on_counters"].append({"types": {"Creature"}, "not": "Hydra", **_boosted(_effects_in("put a +1/+1 counter on ~."), red)})
            continue
        if is_permanent and re.match(r"^when a dragon you control enters, return ~ to its owner's hand\.?$", ln):  # the Dragonstorm enchantments: cast again later
            profile["creature_arrivals"].append({"copy_power": False, "other": False, "min_power": None, "max_power": None, "kind": "Dragon", "nontoken": False,
                                                 "legend": False, **_boosted(_effects_in(""), red), "bounce_self": True})
            continue
        led = re.match(r"^whenever ~ attacks, each other ([a-z]+) you control gets \+x/\+x until end of turn, where x is ~'s toughness\.?$", ln) if is_creature else None
        if led:  # Captain America
            profile["on_attack"].append({**_boosted(_effects_in(""), red), "tribe_temp": led.group(1).capitalize(), "scaling": None, "cost": 0, "needs": None})
            continue
        paid_draw = re.match(r"^whenever ~ attacks, you may pay \{x\}((?:\{[wubrg]\})+)\. if you do, draw x cards\.?$", ln) if is_creature else None
        if paid_draw:  # Elenda and Azor: what mana is left becomes cards
            profile["on_attack"].append({**_boosted(_effects_in(""), red), "x_draw": paid_draw.group(1).count("{"), "scaling": None, "cost": 0, "needs": None})
            continue
        if is_permanent and re.match(r"^at the beginning of each end step, you may pay 4 life\. if you do, create a number of 1/1 black vampire knight creature tokens with lifelink equal to the number of cards you've drawn this turn\.?$", ln):
            profile["drawn_army"] = True
            continue
        counted = _ON_COUNTERS_RE.match(ln)
        if counted and is_permanent:
            effects = _effects_in(counted.group(2))
            if _has_effect(effects) and not counted.group(2).startswith(("if ", "you may pay")):
                types = {w.capitalize() for w in re.findall(r"[a-z]+", counted.group(1)) if w != "or"}
                profile["on_counters"].append({"types": types, **_boosted(effects, red)})
            continue
        arrival = _ENTERS_PUT_RE.match(ln)
        if arrival and is_permanent:
            counters = _counters_in(arrival.group(1))
            if counters:
                profile["creature_enters"].append(counters)
                continue
        if is_permanent and re.match(r"^if a triggered ability of another creature you control of the chosen type triggers, it triggers an additional time\.?$", ln):
            profile["chosen_doubles"] = True  # Roaming Throne: the creatures of its type, a share of the deck's
            continue
        double = _DOUBLE_RE.match(ln)
        if (double or _CAST_DOUBLE_RE.match(ln)) and is_permanent:
            types = frozenset(double.group(1).split(" or ")) if double and double.group(1) != "permanent" else None
            event = {"attacking": "attack", "dying": "death", "entering": "etb"}[double.group(2)] if double else "cast"
            profile["doubles"] = {"event": event, "types": types}
            continue
        stifle = _STIFLE_RE.match(ln)
        if stifle and is_permanent:
            profile["stifle"] = {"types": None if stifle.group(1) == "permanents" else frozenset({"creature"}), "mine": "opponents" not in ln}
            continue
        if is_permanent and re.match(r"^when ~ dies or is put into exile from the battlefield, you may put (?:him|her|it|~) into (?:his|her|its|their) owner's library third from the top\.?$", ln):
            profile["dies_to"] = "library3"  # God-Eternal Bontu and the other God-Eternals
            continue
        if is_permanent and (_DIES_TO_LAND_RE.match(ln) or _DIES_TO_HAND_RE.match(ln)):
            profile["dies_to"] = "land" if _DIES_TO_LAND_RE.match(ln) else "hand"
            continue
        if is_permanent and _RETURNS_DEAD_RE.match(ln):
            profile["returns_dead"] = True
            continue
        copies = _COPY_ENTERS_RE.match(ln)
        if copies and is_permanent:
            profile["copies"] = copies.group(1).capitalize()
            continue
        if is_creature and _ATTACH_ENTER_RE.match(ln):
            profile["attach_equipment"] = True
            continue
        arrival_gain = _CREATURE_GAIN_RE.match(ln)
        if arrival_gain and is_permanent:
            profile["creature_gain"] += int(arrival_gain.group(1))
            continue
        if is_permanent and re.match(r"^if one or more artifact tokens would be created under your control, that many 5/5 red dragon creature tokens with flying are created instead\.?$", ln):
            profile["artifact_dragons"] = True  # Draconic Visitor
            continue
        if is_creature and re.match(r"^at the beginning of your upkeep, you may sacrifice another creature\. if you do, put a \+1/\+1 counter on ~ and exile the top card of your library\. you may play that card this turn\.?$", ln):
            profile["sac_grow"] = True  # Redcap Gutter-Dweller: a token for a counter and a card
            continue
        chosen_color = re.match(r"^creatures you control of the chosen color get \+(\d+)/\+(?:0|\1)\.?$", ln) if is_permanent else None
        if chosen_color:
            profile["color_anthem"] = int(chosen_color.group(1))  # Heraldic Banner, Caged Sun: the deck's commonest creature color
            continue
        braids = re.match(r"^at the beginning of your end step, you may sacrifice an artifact, creature, enchantment, land, or planeswalker\. if you do, each opponent may sacrifice a permanent of their choice that shares a card type with it\. for each opponent who doesn't, that player loses (\d+) life and you draw a card\.?$", ln) if is_permanent else None
        if braids:
            profile["braids"] = int(braids.group(1))  # Braids, Arisen Nightmare: the goldfish's opponents have nothing to sacrifice in its place
            continue
        if is_creature and re.match(r"^as long as (?:this card|~) is in your graveyard and you control a mountain, creatures you control have haste\.?$", ln):
            profile["yard_haste"] = True  # Anger
            continue
        if is_permanent and re.match(r"^you may play lands and cast spells from the top of your library\. if you cast a spell this way, pay life equal to its mana value rather than pay its mana cost\.?$", ln):
            profile["top_play"] = True  # Bolas's Citadel
            continue
        ten = re.match(r"^\{t\}, sacrifice (\w+) nonland permanents: each opponent loses (\d+) life\.?$", ln) if is_permanent else None
        if ten:
            profile["sac_ten"] = _num(ten.group(2))  # Bolas's Citadel: ten permanents for ten life, taken as the finishing blow
            profile["sac_ten_cost"] = _num(ten.group(1))
            continue
        if is_permanent and re.match(r"^whenever a creature you control leaves the battlefield, if it had counters on it, put those counters on ~\.?$", ln):
            profile["ozolith"] = True  # The Ozolith: the counters of what dies wait on it, then go to a creature at the beginning of combat
            continue
        if is_permanent and re.match(r"^at the beginning of combat on your turn, if ~ has counters on it, you may move all counters from ~ onto target creature\.?$", ln):
            profile["ozolith_move"] = True
            continue
        drained = re.match(r"^whenever you create or sacrifice a token, each opponent loses (\d+) life\.?$", ln) if is_permanent else None
        if drained:
            profile["token_drain"] = int(drained.group(1))  # Mirkwood Bats: each token made, and each Treasure spent
            continue
        if is_permanent and re.match(r"^whenever you create one or more creature tokens, put a story counter on ~\.?$", ln):
            profile["story"] = True  # Staff of the Storyteller
            continue
        if is_permanent and re.match(r"^you can't play lands\.?$", ln):
            profile["no_lands"] = True  # Aggressive Mining
            continue
        gain_line = re.match(r"^if you would gain life, you gain (?:that much life plus (\d+)|(twice) that much life) instead\.?$", ln) if is_permanent else None
        if gain_line:
            profile["gain_plus"] += int(gain_line.group(1) or 0)  # Angel of Vitality, Leyline of Hope
            profile["gain_twice"] += 1 if gain_line.group(2) else 0  # Alhammarret's Archive
            continue
        if is_permanent and re.match(r"^lands you control enter untapped\.?$", ln):
            profile["lands_untapped"] = True  # The Wandering Minstrel, Warp Speed
            continue
        if is_permanent and re.match(r"^if you would draw a card except the first one you draw in each of your draw steps, draw two cards instead\.?$", ln):
            profile["double_draws"] = True  # Alhammarret's Archive, Bard
            continue
        life_over = re.match(r"^as long as you have at least (\d+) life more than your starting life total, creatures you control get \+(\d+)/\+\d+\.?$", ln) if is_permanent else None
        if life_over:
            profile["life_anthem"] = (LIFE + int(life_over.group(1)), int(life_over.group(2)))  # Leyline of Hope
            continue
        charge = re.match(r"^whenever a creature( you control)? dies, put a charge counter on ~\.?$", ln) if is_permanent else None
        if charge:
            profile["charge_count"] = {"own": bool(charge.group(1))}  # Black Market, Gardenize
            continue
        charge_mana = re.match(r"^at the beginning of your first main phase, add \{([wubrgc])\} for each charge counter on ~\.?$", ln) if is_permanent else None
        if charge_mana:
            profile["charge_mana"] = charge_mana.group(1).upper()
            continue
        if is_permanent and re.match(r"^skip your draw step\.?$", ln):
            profile["skip_draw"] = True  # Necropotence
            continue
        if is_permanent and re.match(r"^whenever you discard a card, exile that card from your graveyard\.?$", ln):
            profile["exile_discards"] = True
            continue
        if is_permanent and re.match(r"^pay 1 life: exile the top card of your library face down\. put that card into your hand at the beginning of your next end step\.?$", ln):
            profile["life_draw"] = True  # four cards for four life a turn while thirty life lasts, then one: paid at the end step
            continue
        loyal = re.match(r"^whenever you activate a loyalty ability, (create [^.]*creature token[^.]*)\.?$", ln) if is_permanent else None
        if loyal and _tokens_in(loyal.group(1)):
            profile["loyalty_tokens"] = _tokens_in(loyal.group(1))  # Ajani Unrelenting's Cadet
            continue
        if is_permanent and re.match(r"^if you would create a clue, food, or treasure token, instead create one of each\.?$", ln):
            profile["artifact_trio"] = True  # Academy Manufactor
            continue
        harness = re.match(r"^\{(\d+)\}(\{[wubrg]\})?, \{t\}, exile a creature you control: harness ~\.?$", ln) if is_permanent else None
        if harness:  # The Soul Stone: seven mana and a creature, then a creature comes back at every upkeep
            profile["harness"] = {"mana": int(harness.group(1)) + (1 if harness.group(2) else 0), "pip": harness.group(2).strip("{}").upper() if harness.group(2) else None}
            continue
        if is_permanent and re.match(r"^\u221e \u2014 at the beginning of your upkeep, return target creature card from your graveyard to the battlefield\.?$", ln):
            if profile["harness"]:
                profile["harness"]["back"] = True  # what harnessing gives
            continue
        if is_permanent and re.match(r"^whenever you gain life, you may pay that much life\. if you do, draw that many cards\.?$", ln):  # Niv-Mizzet, Ghost Counsel
            profile["gain_draw"] = True
            continue
        gained = _ON_GAIN_RE.match(ln)
        if gained and is_permanent:
            effect = gained.group(1)
            effects = _effects_in(effect)
            equal = "target opponent loses that much life" in effect
            lotus = bool(_LOTUS_RE.search(effect))
            each_many = bool(re.match(r"(?:you may )?put that many \+1/\+1 counters on each creature you control", effect))  # Nykthos Paragon
            some_many = bool(re.match(r"choose up to that many target creatures you control\. put a \+1/\+1 counter on each of them", effect))  # Heroic Feast
            if (_has_effect(effects) or equal or lotus or each_many or some_many) and not effect.startswith(("if ", "you may pay")):
                profile["on_gain"].append({"equal": equal, "lotus": lotus, "once": "only once each turn" in ln or "for the first time" in ln.split(",")[0],
                                           "each_many": each_many, "some_many": some_many, **_boosted(effects, red)})
            continue
        if is_permanent and _PLAN_NEED_RE.match(ln):
            profile["plan"] = _plan_of(ln)
            continue
        arrivals = re.match(r"^whenever one or more creature cards are put into your graveyard from anywhere, (.*)", ln) if is_permanent else None
        if arrivals:  # Robot Domination
            gained = _effects_in(arrivals.group(1))
            lose = re.search(r"you draw a card, lose (\d+) life", arrivals.group(1))
            if lose:
                gained["draw"], gained["lose"] = 1, int(lose.group(1))
            if _has_effect(gained):
                profile["yard_arrive"].append(_boosted(gained, red))
                continue
        if is_permanent and re.match(r"^whenever an opponent loses life, you gain that much life\.?$", ln):  # Exquisite Blood, Bloodthirsty Conqueror
            profile["blood"] = True
            continue
        if _END_STEP_LIFE_RE.match(ln) and is_permanent:
            profile["end_step_life"] = True
            continue
        upkeep = _OPP_UPKEEP_RE.match(ln)
        if upkeep and is_permanent:
            profile["opp_upkeep"] += int(upkeep.group(1) or upkeep.group(2))
            profile["opp_upkeep_red"] = red and bool(upkeep.group(1))
            continue
        opp_lost = _OPP_LOST_RE.match(ln)
        if opp_lost and is_permanent:
            profile["opp_lost"].append(_boosted(_effects_in(opp_lost.group(1)), red))
            continue
        if is_permanent and _ENTER_OR_ATTACK_SAC_RE.match(ln):
            profile["attack_sacrifice"] = {"many": False, "enter": True}
            continue
        if is_permanent and _ATTACK_SAC_ALL_RE.match(ln):
            profile["attack_sacrifice"] = {"many": True, "enter": False}
            continue
        given, _rest = emblems.split(ln)
        if given and is_permanent and ln.startswith(("as ~ transforms", "as ~ enters")):  # Sephiroth
            profile["emblem"] = _emblem_of(*given)
            continue
        both = _ENTERS_OR_DIES_RE.match(ln)
        if both and is_permanent:
            effects = _boosted(_effects_in(both.group(1)), red)
            if _has_effect(effects) or effects.get("gain"):
                profile["etb_special"].append(effects)
                profile["death"].append({"only": True, "self": True, "nontoken": False, "type": "creature", "nondecayed": False, **effects})
            continue
        if is_permanent and _RUMMAGE_ALL_RE.match(ln):
            rummage = {**_boosted(_effects_in(""), red), "draw": KEFKA_DRAWS, "discard": 1}
            profile["etb_special"].append(rummage)
            profile["on_attack"].append({**rummage, "scaling": None, "cost": 0})
            continue
        if is_permanent and _DRAW_ON_LOSS_RE.match(ln):
            profile["draw_on_loss"] = True
            continue
        tribe_cast = _TRIBE_CAST_MILLED_RE.match(ln)
        if tribe_cast and is_permanent:
            profile["tribe_mill_cast"] = tribe_cast.group(1).capitalize()
            continue
        opp_cast = _OPP_CAST_RE.match(ln)
        if opp_cast and is_permanent:
            profile["opp_cast"] = _counters_in(opp_cast.group(1))
            continue
        if is_permanent and _ARMY_TEMPTS_RE.match(ln):
            profile["army_tempts"] = True
            continue
        tempt = _TEMPT_WHEEL_RE.match(ln)
        if tempt and is_permanent:
            profile["tempt_wheel"] = _num(tempt.group(1))
            continue
        walled = _WALL_ENTERS_RE.match(ln)
        if walled and is_permanent:
            effects = _effects_in(walled.group(2))
            if _has_effect(effects):
                profile["wall_enters"].append({"other": walled.group(1) == "another", **_boosted(effects, red)})
            continue
        topped = re.match(r"^at the beginning of your end step, if you have fewer than (\w+) cards in hand, draw cards equal to the difference", ln) if is_permanent else None
        if topped and topped.group(1) in _NUMBER_WORDS:  # Doctor Octopus: refill the hand at the end step
            profile["end_if"].append({"cond": ("always", 0), "when": "end", "boost": 0, **_boosted({**_effects_in(""), "fill_hand": _NUMBER_WORDS[topped.group(1)]}, red)})
            continue
        step = next(((when, name) for pattern, when, name in _STEP_SPECIALS if re.match(pattern, ln)), None) if is_permanent else None
        if step:
            if step[1] in ("reveal_flip", "mill_flip"):
                profile["transform"] = {"top": True}  # so the back face is read too
            profile["end_if"].append({"cond": ("always", 0), "when": step[0], "boost": 0, **_boosted(_effects_in(""), red), "special": step[1]})
            continue
        ln_cond = _front_condition(ln) if is_permanent else ln
        end_if = _END_IF_RE.match(ln_cond) if is_permanent else None
        cond = _turn_cond(end_if.group(2)) if end_if else None
        if not end_if and is_permanent and (always := _ALWAYS_RE.match(ln)):  # "at the beginning of your upkeep, surveil 1": every turn, no condition
            effects = _effects_in(always.group(2).split(". ")[0].rstrip("."))
            if any(effects[k] for k in ("scry", "surveil", "explore", "investigate", "connive")) and not _SAFE_BREAK_RE.search(ln) or effects["blink"]:
                profile["end_if"].append({"cond": ("always", 0), "when": {"upkeep": "upkeep", "combat": "combat"}.get(always.group(1), "end"), "boost": 0, **_boosted(effects, red)})
                continue
        if cond:  # Lyra, Dragonmaster Outcast, Edgar: a payoff at the end step or upkeep when the turn went a certain way
            said = end_if.group(3).split(". ")[0].rstrip(".")
            effects = _effects_in(said)
            boost = re.match(r"(?:another )?(?:up to one )?target creature you control gets \+(\d+)/\+\d+(?: and gains? [a-z, ]+?)? until end of turn$", said)
            if _has_effect(effects) or boost:
                profile["end_if"].append({"cond": cond, "when": {"upkeep": "upkeep", "combat": "combat"}.get(end_if.group(1), "end"),
                                          "boost": int(boost.group(1)) if boost else 0, **_boosted(effects, red)})
                continue
        alone = _ALONE_RE.match(ln)
        if alone and is_permanent:  # "that creature gets +1/+1" / "it gains double strike": only when it attacks by itself
            said = alone.group(1).split(". ")[0].rstrip(".")
            small = re.match(r"(?:that creature|it) gets \+(\d+)/\+\d+ until end of turn", said)
            twice = re.match(r"(?:that creature|it) gains double strike until end of turn", said)
            if small or twice:
                profile["you_attack"].append({"team": 0, "one": 0, "one_x": False, "alone": True, "alone_pump": int(small.group(1)) if small else 0,
                                              "double": bool(twice), "effects": _boosted(_effects_in(""), red)})
                continue
        attacking = _YOU_ATTACK_RE.match(ln)
        if attacking and is_permanent:  # Lionheart Glimmer, Araña, Misty Mountains Raider, Marshal of the Lost
            said = attacking.group(1).split(". ")[0].rstrip(".")
            team, one = _TEAM_TEMP_RE.search(said), _ONE_PUMP_RE.match(said)
            effects = _effects_in(said)
            if team or one or (_has_effect(effects) and not said.startswith(("if ", "you may"))):
                profile["you_attack"].append({"team": int(team.group(1)) if team else 0, "one": (0 if one.group(1) == "x" else int(one.group(1))) if one else 0,
                                              "one_x": bool(one and one.group(1) == "x"), "effects": _boosted(effects, red)})
                continue
        repartee = _REPARTEE_RE.match(ln)
        if repartee and is_permanent:
            said = repartee.group(1).split(". ")[0].rstrip(".")
            effects = _effects_in(said)
            if _has_effect(effects) and not said.startswith(("if ", "pay ")):
                profile["on_cast"].append({"spell": "a targeted instant or sorcery spell", **_boosted(effects, red)})
            continue
        art_arrived = _ART_ARRIVAL_RE.match(ln)
        if art_arrived and is_permanent and not _ETB_PING_RE.match(ln) and not _ART_GROW_RE.match(ln):
            said = art_arrived.group(1).split(". ")[0].rstrip(".")
            effects = _effects_in(said)
            if _has_effect(effects) and not said.startswith(("if ", "pay ")):
                profile["art_arrivals"].append({**_boosted(effects, red), "once": "only once each turn" in ln})
                continue
        scried = _ON_SCRY_RE.match(ln)
        if scried and is_permanent:
            said = scried.group(1).split(". ")[0].rstrip(".")
            effects = _effects_in(said)
            team = _TEAM_TEMP_RE.search(said)
            if team:
                effects["team_temp"] = int(team.group(1))  # Prudent Fateseer: the team gets +1/+0 until end of turn
            if (_has_effect(effects) or effects.get("team_temp")) and not said.startswith(("if ", "pay ")):
                profile["on_scry"].append({**_boosted(effects, red), "once": "only once each turn" in ln})
                continue
        enchant_arrived = _ENCHANT_ARRIVAL_RE.match(ln)
        if enchant_arrived and is_permanent:
            said = enchant_arrived.group(1).split(". ")[0]
            effects = _effects_in(said)
            if _has_effect(effects) and not said.startswith(("if ", "pay ")):
                profile["enchant_arrivals"].append(_boosted(effects, red))
                continue
        arrived = _ARRIVAL_RE.match(ln)
        if arrived and is_permanent and not _ETB_PING_RE.match(ln):  # Garruk, Temur Ascendancy: a big creature of yours comes in
            said = arrived.group(8).split(". ")[0]
            effects = _effects_in(said)
            if "put a plan counter on ~" in arrived.group(8):  # Doom Reigns Supreme
                effects["plan"] = 1
            copy_power = bool(re.match(r"~ gets \+x/\+0 until end of turn, where x is that creature's power", said))
            if (_has_effect(effects) or copy_power) and not said.startswith(("if ", "pay ")):
                profile["creature_arrivals"].append({"copy_power": copy_power, "other": arrived.group(1) == "another", "min_power": int(arrived.group(6)) if arrived.group(6) and arrived.group(7) == "greater" else None,
                                                     "max_power": int(arrived.group(6)) if arrived.group(6) and arrived.group(7) == "less" else None,
                                                     "kind": (arrived.group(5) or "").capitalize() or None, "nontoken": bool(arrived.group(2)),
                                                     "legend": bool(arrived.group(3)), **_boosted(effects, red)})
                continue
        cascade = _CASCADE_RE.match(ln)
        if cascade and is_permanent:
            profile["cascade"] = int(cascade.group(1))
            continue
        mana_flip = _MANA_FLIP_RE.match(ln)
        if mana_flip:
            profile["transform"] = {"mana": sum(int(x) if x.isdigit() else 1 for x in re.findall(r"\{([^}]+)\}", mana_flip.group(1)))}
            continue
        if re.match(r"^at the beginning of each upkeep, if no spells were cast last turn, transform ~\.?$", ln) and is_creature:
            profile["transform"] = {"quiet": True}  # the goldfish's opponents cast nothing, so it turns over at your next upkeep
            continue
        if ln == "evolve" and is_creature:
            profile["evolve"] = True  # a counter whenever a bigger creature enters under your control
            continue
        if _COUNTER_FLIP_RE.search(ln):
            continue
        comes_back_self = _OWN_RETURN_RE.match(ln) if is_creature else None
        if comes_back_self:
            counter = comes_back_self.group("c") or ""
            profile["revive"] = {"counter": 1 if counter.startswith("a") else 0, "clean": "any" if "if it had no counters" in ln else None,
                                 "stun": 2 if counter.startswith("two") else 0, "tapped": bool(comes_back_self.group("tapped")),
                                 "times": 99 if "if it had no counters" in ln else 1, "delay": False}
            continue
        if is_creature and _NINE_LIVES_RE.match(ln):
            profile["revive"] = {"counter": 0, "clean": None, "stun": 0, "tapped": False, "times": 8, "delay": True}
            continue
        own_death = _OWN_DEATH_RE.match(ln)
        if own_death and is_permanent:
            said = own_death.group(1)
            scaled_death = _DEATH_SCALED_RE.match(said)
            if scaled_death:
                what = scaled_death.group("what")
                kind = "power" if "power" in what else "yard" if "graveyard" in what else "counters"
                types = frozenset(w.capitalize() for w in re.findall(r"[a-z]+", scaled_death.group("kind").lower()) if w not in _NOT_TOKEN_TYPES)
                size = scaled_death.group("pt").split("/")
                one_big = scaled_death.group("pt") == "x/x"  # one token as big as the count; otherwise a token for each
                profile["death"].append({"only": True, "self": True, "nontoken": False, "type": "creature", "nondecayed": False, "min_power": 0, "hit_power": False,
                                         **_boosted(_effects_in(""), red),
                                         "dead_tokens": {"count": kind, "one_big": one_big, "power": None if one_big else int(size[0]), "tough": None if one_big else int(size[1]),
                                                         "types": types, "kw": frozenset(k for k in _COMBAT_KEYWORDS if scaled_death.group("kw") and k in scaled_death.group("kw"))}})
                continue
            if re.match(r"^put its counters on (?:up to one )?target creature you control", said):  # Dockworker Drone, Graft Surgeon
                profile["death"].append({"only": True, "self": True, "nontoken": False, "type": "creature", "nondecayed": False, "min_power": 0, "hit_power": False,
                                         **_boosted(_effects_in(""), red), "move_counters": True})
                continue
            big = _POWER_WAS_RE.match(said)
            if big:
                said = big.group(2)
            hits = bool(_HIT_POWER_RE.search(said))
            effects = _effects_in(said)
            if (_has_effect(effects) or effects.get("gain") or hits) and not said.startswith(("if ", "you may pay")):
                profile["death"].append({"only": True, "self": True, "nontoken": False, "type": "creature", "nondecayed": False,
                                         "min_power": int(big.group(1)) if big else 0, "hit_power": hits, **_boosted(effects, red)})
            continue
        flips = _DEATHS_FLIP_RE.search(ln)
        if flips and is_permanent:
            profile["transform"] = {"deaths": 4 if flips.group(1) == "fourth" else 3}
        many = _MANY_DIE_RE.match(ln)
        if many and is_permanent:
            effects = _effects_in(many.group(3))
            if _has_effect(effects) and not many.group(3).startswith(("if ", "you may pay")):
                whose = "own" if (many.group(2) or "").strip() == "you control" else "theirs" if many.group(2) else "any"
                profile["death"].append({"whose": whose, "self": not many.group(1), "nontoken": False, "type": "creature", "nondecayed": False,
                                         "once": bool(many.group(4)), **_boosted(effects, red)})
            continue
        wearer = _WEARER_DIES_RE.match(ln) if is_equipment else None
        if wearer:
            clamp_effects = _effects_in(wearer.group(1))
            continue
        shrinks = _SHRINKS_RE.search(ln) if is_equipment else None
        if shrinks:
            clamp_shrinks = int(shrinks.group(1))
        death = _DEATH_RE.match(ln)
        if death and is_permanent:
            kinds = [k for k in re.findall(r"[a-z]+", death.group(3)) if k != "or"]
            effect = death.group(8)
            controller = (death.group(5) or "").strip()
            whose = "own" if controller == "you control" else "theirs" if controller else "any"
            if death.group(7):  # "dies during your turn" and the like: not followed, so never off the other side's deaths
                whose = "own" if whose != "theirs" else None
            nondecayed = effect.startswith("if it didn't have decayed, ")
            effect = effect.removeprefix("if it didn't have decayed, ")
            effects = _effects_in(effect)
            bled = whose == "theirs" and _THAT_PLAYER_LOSES_RE.match(effect)
            if bled:
                effects["one"] = int(bled.group(1))
            trigger = {"whose": whose, "self": bool(death.group(1)), "nontoken": bool(death.group(2)),
                       "type": "creature" if "creature" in kinds or "permanent" in kinds else "|".join(kinds), "nondecayed": nondecayed,
                       "cond": {"a +1/+1 counter on it": "counter", "flash or haste": "flash_or_haste"}.get(death.group(6))}
            if whose == "own" and _PACT_RE.match(effect):
                profile["pact"] = trigger  # only means something with creatures on the other side
            elif whose and (_has_effect(effects) or effects.get("gain")) and not effect.startswith(("if ", "you may pay")):
                profile["death"].append({**trigger, **_boosted(effects, red)})
            continue
        if is_creature and profile["enters_tapped"]:
            if _UNTAP_SAC_RE.match(ln):
                profile["untap_by"] = {"creature": True, "land": None, "count": 0, "counter": 1 if "+1/+1 counter" in ln else 0}
                continue
            untap_lands = _UNTAP_LANDS_RE.match(ln)
            if untap_lands:
                profile["untap_by"] = {"creature": False, "land": untap_lands.group(2), "count": _num(untap_lands.group(1)), "counter": 0}
                continue
        attack_lands = _ATTACK_LANDS_RE.match(ln) if is_creature else None
        if attack_lands:
            profile["attack_lands"] = _num(attack_lands.group(1))
            continue
        if is_creature and (_ATTACK_COUNTER_RE.match(ln) or ln == "dethrone"):  # dethrone: the one opponent is the player with the most life
            profile["attack_counter"] += 1
            continue
        if is_permanent and _TOKEN_DRAW_RE.match(ln):  # Mister Fantastic: a card whenever tokens arrive
            profile["token_draw"] += 1
            continue
        if is_creature and _ART_GROW_RE.match(ln):  # Machinesmith Automaton, Tidus: grows as artifacts arrive
            profile["art_grow"] += 1
            continue
        if not is_planeswalker and is_permanent and ":" in ln and not ln.startswith(("when", "whenever", "at the beginning")):
            costs = [c.strip() for c in ln.split(":", 1)[0].split(",")]
            victim = next((m for c in costs if (m := _OUTLET_COST_RE.match(c))), None)
            if victim and victim.group(1) not in _NOT_VICTIMS and "activate only if" not in ln and not re.match(r"(?:return|put) (?:this|~|it)\b[^.]*\bfrom your graveyard", ln.split(":", 1)[1].strip()) and all(_OUTLET_COST_RE.match(c) or re.fullmatch(r"(?:\{[^}]+\})+|pay \d+ life", c) for c in costs):
                effect = ln.split(":", 1)[1]
                mana = sum(int(x) if x.isdigit() else 1 for x in re.findall(r"\{([^}]+)\}", ln.split(":")[0]) if x not in ("t", "q"))
                profile["outlet"] = profile["outlet"] or {"type": victim.group(1), "mana": mana, "tap": "{t}" in ln.split(":")[0],
                                                          "drain_power": bool(re.search(r"loses? life equal to the sacrificed creature's power", effect)),  # Jarad, Golgari Lich Lord
                                                          **_boosted(_effects_in(effect), red)}
                continue
        if (not is_planeswalker and ":" in _QUOTED_OR_REMINDER_RE.sub("", ln) and not ln.startswith(("when", "whenever", "at the beginning"))
                and not ln.startswith(("equip", "cycling", "channel")) and not _PAST_DEFENDER_RE.search(ln)):
            cost_part, effect_part = ln.split(":", 1)
            life_cost = sum(int(m.group(1)) for c in cost_part.split(",") if (m := re.fullmatch(r"\s*pay (\d+) life\s*", c)))
            self_sac = any(re.fullmatch(r"\s*sacrifice ~\s*", c) for c in cost_part.split(","))  # "{2}, Sacrifice ~: Draw a card" (a land or rock gives up its mana too)
            rummage = any(re.fullmatch(r"\s*discard a card\s*", c) for c in cost_part.split(","))  # "{T}, Discard a card: Draw a card"
            land_sac = any(re.fullmatch(r"\s*sacrifice (?:a land|(?:an|another) artifact or land)\s*", c) for c in cost_part.split(","))  # Aggressive Mining; Marwyn gives up a land
            yard_cost = next(((_NUMBER_WORDS.get(m.group(1), 1), bool(m.group(2))) for c in cost_part.split(",")
                              if (m := re.fullmatch(r"\s*exile (a|two|three) (creature )?cards? from your graveyard\s*", c))), None)  # Varina, Great Arashin City
            tap_two = any(re.fullmatch(r"\s*tap two untapped creatures you control\s*", c) for c in cost_part.split(","))  # Grove of the Guardian
            story_cost = any(re.fullmatch(r"\s*remove a (?:story|page) counter from ~\s*", c) for c in cost_part.split(","))  # Staff of the Storyteller, Tome of Legends
            page_cost = any(re.fullmatch(r"\s*put a page counter on ~\s*", c) for c in cost_part.split(","))  # Mazemind Tome
            life_colors = any(re.fullmatch(r"\s*pay life equal to the number of colors in your commanders' color identity\s*", c) for c in cost_part.split(","))  # War Room
            payable = all(_MANA_COST_RE.fullmatch(c.strip()) or re.fullmatch(r"\s*pay \d+ life\s*", c) or (self_sac and re.fullmatch(r"\s*sacrifice ~\s*", c))
                          or re.fullmatch(r"\s*discard a card\s*", c) or re.fullmatch(r"\s*sacrifice (?:a land|(?:an|another) artifact or land)\s*", c)
                          or re.fullmatch(r"\s*(?:exile (?:a|two|three) (?:creature )?cards? from your graveyard|tap two untapped creatures you control)\s*", c) or re.fullmatch(r"\s*pay life equal to the number of colors in your commanders' color identity\s*", c) or re.fullmatch(r"\s*(?:remove a page counter from|put a page counter on) ~\s*", c) or re.fullmatch(r"\s*remove a story counter from ~\s*", c) for c in cost_part.split(",")) and "{x}" not in cost_part and "{e}" not in cost_part
            if re.fullmatch(r"(?:\{[^}]+\})+, exile this card from your graveyard", cost_part.strip()):  # Suspicious Shambler, Seasoned Cryomancer
                effects = _effects_in(re.sub(r" activate only as a sorcery\.?$", "", effect_part.strip()))
                if _has_effect(effects) and "activate only if" not in effect_part:
                    symbols = re.findall(r"\{([^}]+)\}", cost_part)
                    profile["yard_use"] = {"mana": sum(int(x) if x.isdigit() else 1 for x in symbols), "pips": {col.upper(): symbols.count(col) for col in "wubrg" if col in symbols},
                                           **_boosted(effects, red)}
                    continue
            back = re.fullmatch(r"return (?:~|this card) from your graveyard to (?:the|your) (battlefield|hand)( tapped)?\.?", effect_part.strip())
            if back and not rummage and is_permanent and all(_MANA_COST_RE.fullmatch(c.strip()) for c in cost_part.split(",")):
                symbols = re.findall(r"\{([^}]+)\}", cost_part)  # {1}{B}: Return this card from your graveyard to the battlefield tapped
                profile["yard_return"] = {"mana": sum(int(x) if x.isdigit() else 1 for x in symbols), "to": back.group(1),
                                          "pips": {col.upper(): symbols.count(col) for col in "wubrg" if col in symbols}}
                continue
            lands_gate = re.search(r"activate only if you control (\w+) or more lands", effect_part)  # Cryptic Caves
            tough_gate = re.search(r"activate only if you control a creature with toughness (\d+) or greater", effect_part)  # Baxter Building
            dead_gate = re.search(r"activate only if there are (\w+) or more creature cards in your graveyard", effect_part)  # Arnim Zola
            cheaper = re.search(r"this ability costs \{1\} less to activate for each (equipment|town) you control", effect_part)  # The Lonely Mountain
            effect_part = re.sub(r" ?(?:activate only if there are \w+ or more creature cards in your graveyard|this ability costs \{1\} less to activate for each (?:equipment|town) you control)\.?", "", effect_part)
            if (payable and not effect_part.strip().startswith("add ") and "exiled with" not in effect_part
                    and not _UNMET_RE.search(re.sub(r"activate only if you control (?:\w+ or more lands|a creature with toughness \d+ or greater)\.?", "", effect_part))):
                symbols = re.findall(r"\{([^}]+)\}", cost_part)
                mana = sum(int(s) if s.isdigit() else 1 for s in symbols if s not in ("t", "q"))
                pips = {col.upper(): symbols.count(col) for col in "wubrg" if col in symbols}
                if is_creature and effect_part.strip().rstrip(".") == "regenerate ~" and "{t}" not in cost_part:  # {1}{B}: Regenerate ~
                    profile["regenerate"] = {"mana": mana, "pips": pips}
                team = re.match(r"^(?:other )?creatures you control get \+(\d+)/\+\d+ until end of turn", effect_part.strip())
                if team and is_permanent and "{t}" not in cost_part:  # a mana sink for the attack: each payment is +N for every attacker
                    profile["team_pump"].append({"mana": mana, "pips": pips, "amount": int(team.group(1))})
                sized = re.match(r"^(?:other )?creatures you control get \+x/\+x until end of turn, where x is the (greatest power among creatures|number of towns) you control", effect_part.strip())
                if sized and is_permanent and "{t}" not in cost_part:  # Tyvar, the Pummeler; The Wandering Minstrel
                    profile["team_pump"].append({"mana": mana, "pips": pips, "amount": "towns" if "towns" in sized.group(1) else "greatest"})
                effects = _effects_in(effect_part)
                adapting = re.fullmatch(r"adapt (\d+)\.?", effect_part.strip())
                if adapting and is_creature:  # counters, once: only while it has none
                    effects["counters"], effects["adapt"] = {"self": int(adapting.group(1)), "each": None, "target": 0, "proliferate": 0, "amass": None}, True
                if re.fullmatch(r"you may put a land card from your hand onto the battlefield\.?", effect_part.strip()):  # Llanowar Scout, PuPu UFO
                    effects["put_land"] = 1
                if _BURDEN_DRAW_RE.match(effect_part.strip()):
                    effects["draw"], effects["burden"] = 0, True
                raised = _RAISE_RE.match(effect_part.strip())
                if raised:
                    effects["raise"] = {"power": int(raised.group(1)), "type": raised.group(2).capitalize()}
                if "each creature you control becomes prepared" in effect_part:
                    effects["prepare_all"] = True
                elif re.search(r"target creature(?: that attacked this turn)? becomes prepared", effect_part):  # Hexhaven Dueling Arena
                    effects["prepare_one"] = True
                if _PUMP_PER_ARTIFACT_RE.search(effect_part):
                    effects["pump"] = "artifacts"
                if _WALKER_PROLIFERATE_RE.search(effect_part):
                    effects["counters"] = {"self": 0, "each": None, "target": 0, "proliferate": "walker_types", "amass": None}
                limited = re.search(r"target creature that entered this turn|target (legendary|nonlegendary) creature", effect_part)
                if limited:
                    effects["only_target"] = limited.group(1) or "entered"
                known_x = _WALKER_PROLIFERATE_RE.search(effect_part) or _PUMP_PER_ARTIFACT_RE.search(effect_part) or effects.get("token_scale")
                if _has_effect(effects) and (known_x or not re.search(r"\bx\b", effect_part)):
                    # Exhaust and Power-up abilities work once a game; others may say once, or once each turn
                    once = "turn" if "only once each turn" in raw_line or raw_line.startswith("boast") else "game" if "only once" in raw_line or raw_line.startswith(("exhaust", "power-up")) else None
                    profile["activated"].append({"boast": raw_line.startswith("boast"), "sorcery": "only as a sorcery" in raw_line, "mana": mana, "pips": pips, "tap": "{t}" in cost_part, "once": once, "life": life_cost, "self_sac": self_sac, "rummage": rummage, "land_sac": land_sac, "life_colors": life_colors, "story_cost": story_cost, "page_cost": page_cost, "yard_cost": yard_cost, "tap_two": tap_two,
                                                 "min_dead": _num(dead_gate.group(1)) if dead_gate else 0, "less_per": cheaper.group(1) if cheaper else None,
                                                 "min_lands": _num(lands_gate.group(1)) if lands_gate else 0, "min_toughness": int(tough_gate.group(1)) if tough_gate else 0, **_boosted(effects, red)})
        triggered = ln.startswith(("when", "whenever", "at the beginning"))
        activated = ":" in ln.split(".")[0] and not triggered
        if _ADDITIONAL_COMBAT_RE.search(ln) and not is_equipment:  # Equipment is read with its wearer, below
            found = _extra_combat(ln, activated, triggered, is_permanent)
            profile["extra_combat"] = found or profile["extra_combat"]
        if is_creature and _FLOOR_RE.search(ln):
            profile["floor"] = True
            continue
        punish = _DRAW_PUNISH_RE.search(ln)
        if punish and is_permanent:
            profile["draw_punish"].append({"amount": int(punish.group(2) or punish.group(3)), "extra_only": bool(punish.group("extra")),
                                           "red": red and bool(punish.group(2))})
        theirs = _THEIR_DRAW_STEP_RE.match(ln)
        if theirs and is_permanent:
            profile["their_draw_step"] += _num(theirs.group(1))
            continue
        extra_draw = _EXTRA_DRAW_RE.match(ln)
        if extra_draw and is_permanent:
            profile["extra_draws"] += _num(extra_draw.group(1))
            continue
        if punish and is_permanent and not punish.group("extra"):  # Bowmasters also does something on entering
            continue
        self_cast = _SELF_CAST_RE.match(ln)
        if self_cast and is_permanent:  # Abundant Maw, Desolation Twin, Kozilek: what casting it does, before it resolves
            said = self_cast.group(1).split(". ")[0]
            effects = _effects_in(said)
            if _has_effect(effects) and not said.startswith(("you may", "if ")) or effects.get("fill_hand"):
                profile["cast_self"].append(_boosted(effects, red))
                continue
        gate = _NONCREATURE_MV_RE.match(ln)
        if gate:  # "a noncreature spell with mana value 3 or greater": the same trigger with a floor
            ln = "whenever you cast a noncreature spell, " + ln[gate.end():]
        distinct = _DISTINCT_LANDS_RE.match(ln)
        if distinct and is_permanent:
            effects = _effects_in(distinct.group(2).split(". ")[0].rstrip("."))
            if _has_effect(effects) or _tokens_in(distinct.group(2)):
                profile["landfall"].append({"distinct": _NUMBER_WORDS.get(distinct.group(1), 7), **_boosted(effects, red)})
                continue
        if is_permanent and re.match(r"^whenever you play a land or cast a spell, draw a card\.?$", ln):  # The Endstone: a card for each land and each spell
            both = _boosted(_effects_in("draw a card"), red)
            profile["landfall"].append(both)
            profile["on_cast"].append({"spell": "a spell", "once": False, **both})
            continue
        cast = _CAST_TRIGGER_RE.match(ln)
        land = _LANDFALL_RE.match(ln)
        typed_land = re.match(r"^whenever a (plains|island|swamp|mountain|forest) you control enters, (put a \+1/\+1 counter on target creature(?: you control)?)\.?$", ln) if is_permanent else None
        if typed_land:  # Koth of the Homestead
            profile["landfall"].append({**_boosted(_effects_in(typed_land.group(2)), red), "land_type": typed_land.group(1)})
            continue
        canopy = re.match(r"^whenever a forest you control enters, if you control at least five other forests, target creature you control gets \+(\d+)/\+\d+ until end of turn\.?$", ln) if is_permanent else None
        if canopy:  # Roiling Canopy
            profile["landfall"].append({**_boosted(_effects_in(""), red), "land_type": "forest", "land_count": 6, "team_one": int(canopy.group(1))})
            continue
        both = re.match(r"^whenever you cast a green spell and whenever a forest you control enters, (put a \+1/\+1 counter on target creature you control)\.?$", ln) if is_permanent else None
        if both:  # Necklace of Girion
            profile["on_cast"].append({"spell": "a green spell", **_boosted(_effects_in(both.group(1)), red)})
            profile["landfall"].append({**_boosted(_effects_in(both.group(1)), red), "land_type": "forest"})
            continue
        by_color = re.match(r"^whenever you cast a noncreature spell with one or more (white|blue|black|red|green) mana symbols in its mana cost, create that many 1/1 [a-z ]*?([a-z]+) creature tokens\.?$", ln) if is_permanent else None
        if by_color:  # Namor
            profile["on_cast"].append({"spell": "a noncreature spell", **_boosted(_effects_in(""), red), "pip_tokens": (_COLOR_WORDS[by_color.group(1)], by_color.group(2).capitalize())})
            continue
        if is_creature and re.match(r"^whenever you cast a spell, put a \+1/\+1 counter on ~ for each of that spell's colors\.?$", ln):  # Ramos
            profile["on_cast"].append({"spell": "a spell", **_boosted(_effects_in(""), red), "color_counters": True})
            continue
        if is_creature and re.match(r"^whenever you cast a spell, if the amount of mana spent to cast that spell is greater than ~'s power, put a \+1/\+1 counter on ~\.?$", ln):  # Liberator
            profile["on_cast"].append({"spell": "a spell", **_boosted(_effects_in(""), red), "if_bigger": True})
            continue
        if is_permanent and re.match(r"^whenever you cast an instant or sorcery spell, creatures you control get \+1/\+0 until end of turn for each color of mana spent to cast that spell\.?$", ln):  # Magmablood Archaic
            profile["on_cast"].append({"spell": "an instant or sorcery spell", **_boosted(_effects_in(""), red), "color_pump": True})
            continue
        kicked = re.match(r"^whenever you cast a spell, if that spell was kicked, put a \+1/\+1 counter on ~, then ~ deals damage equal to the number of \+1/\+1 counters on it to each opponent\.?$", ln) if is_creature else None
        if kicked:  # Hallar
            profile["on_cast"].append({"spell": "a spell", **_boosted(_effects_in(""), red), "if_kicked": True})
            continue
        handed = re.match(r"^whenever you cast a (white|blue|black|red|green) spell from your hand, ~ connives\.?$", ln) if is_creature else None
        if handed:  # Baron Helmut Zemo
            profile["on_cast"].append({"spell": f"a {handed.group(1)} spell", **_boosted({**_effects_in(""), "connive": 1}, red)})
            continue
        arrival = {"copy_power": False, "other": True, "min_power": None, "max_power": None, "kind": None, "nontoken": False, "legend": False}
        if is_permanent and re.match(r"^whenever another colorless creature you control enters, ~ deals 1 damage to each opponent\.?$", ln):  # Glaring Fleshraker
            profile["creature_arrivals"].append({**arrival, **_boosted({**_effects_in(""), "each": 1, "each_damage": True}, red), "colorless": True})
            continue
        if is_permanent and re.match(r"^whenever another villain and/or artifact you control enters, ~ deals 1 damage to target opponent\.?$", ln):  # HYDRA Assault Robot
            ping = _boosted({**_effects_in(""), "one": 1, "one_damage": True}, red)
            profile["creature_arrivals"].append({**arrival, "kind": "Villain", "not_type": "Artifact", **ping})
            profile["art_arrivals"].append({"once": False, **ping})
            continue
        if is_permanent and re.match(r"^whenever another creature you control with power 2 or less enters, you may pay \{1\}\. if you do, draw a card\.?$", ln):  # Mentor of the Meek
            profile["creature_arrivals"].append({**arrival, "max_power": 2, **_boosted({**_effects_in(""), "draw": 1}, red), "price": 1})
            continue
        if is_permanent and re.match(r"^whenever another artifact you control enters, you may pay \{1\}\. if you do, put a \+1/\+1 counter on ~\.?$", ln):  # Oreplate Pangolin
            profile["art_arrivals"].append({"once": False, **_boosted(_effects_in("put a +1/+1 counter on ~."), red), "price": 1})
            continue
        if is_permanent and re.match(r"^whenever you scry or surveil, you may pay \{2\}\. if you do, put a \+1/\+1 counter on ~ and draw a card\.?$", ln):  # Proft
            profile["on_scry"].append({"once": False, **_boosted({**_effects_in("put a +1/+1 counter on ~."), "draw": 1}, red), "price": 2})
            continue
        if is_permanent and re.match(r"^whenever you draw a card, if you control another hero, ~ deals 1 damage to target opponent\.?$", ln):  # Human Torch
            profile["draw_trigger"].append({"when": "each", **_boosted({**_effects_in(""), "one": 1, "one_damage": True}, red), "needs_other": "Hero"})
            continue
        if is_permanent and re.match(r"^whenever a creature you control without flying dies, return it to the battlefield under its owner's control with a flying counter on it\.?$", ln):  # Luminous Broodmoth
            profile["winged_return"] = True
            continue
        if is_permanent and re.match(r"^whenever you activate an ability of a creature, draw a card\. this ability triggers only once each turn\.?$", ln):  # Elrond
            profile["ability_draw"] = True
            continue
        if is_permanent and re.match(r"^whenever you attack, you may remove a \+1/\+1 counter from each of two creatures you control\. if you do, draw a card and create a 2/2 colorless robot artifact creature token\.?$", ln):  # Dyadrine
            profile["you_attack"].append({**_boosted(_effects_in(""), red), "counter_trade": True})
            continue
        if is_permanent and re.match(r"^whenever you discard a land card, create a tapped treasure token\.?$", ln):  # Green Goblin
            profile["discard_land"] = True
            continue
        if is_permanent and re.match(r"^whenever you discard a nonland card, put a \+1/\+1 counter on target goblin you control\.?$", ln):
            profile["discard_other"] = "Goblin"
            continue
        if is_permanent and re.match(r"^whenever a dragon you control attacks, it gains double strike until end of turn\.?$", ln):  # Atarka
            profile["attack_ds"] = "Dragon"
            continue
        small_death = re.match(r"^whenever a creature you control with power or toughness 1 or less dies, target opponent loses (\d+) life and you gain (\d+) life\.?$", ln) if is_permanent else None
        if small_death:  # Arnyn
            profile["death"].append({"whose": "mine", "self": True, "nontoken": False, "type": "creature", "nondecayed": False, "min_power": 0, "hit_power": False, "max_small": 1,
                                     **_boosted({**_effects_in(""), "one": int(small_death.group(1)), "gain": int(small_death.group(2))}, red)})
            continue
        kind = None if cast else _KIND_CAST_RE.match(ln)
        if kind and is_permanent:
            effect = kind.group(3).split(". ")[0]
            effects = _effects_in(effect)
            if _has_effect(effects) and not effect.startswith(("if ", "you may pay")):
                kinds = [w.capitalize() for w in re.findall(r"[a-z]+", kind.group(1)) if w != "or"]
                profile["on_cast"].append({"spell": "kind:" + "|".join(kinds), "eminence": bool(kind.group(2)), **_boosted(effects, red)})
            continue
        sized = _MV_TOKENS_RE.match(cast.group(2)) if cast else None
        if sized and is_permanent:
            types = tuple(w.capitalize() for w in sized.group(3).split() if w not in _NOT_TOKEN_TYPES)
            profile["on_cast"].append({"spell": cast.group(1), **_boosted(_effects_in(""), red),
                                       "mv_tokens": {"power": int(sized.group(1)), "types": types, "haste": bool(sized.group("haste"))}})
            continue
        if (cast or land) and is_permanent:
            said = (cast.group(2) if cast else land.group(1)).split(". ")
            effect = said[0]
            if len(said) > 1 and said[1].startswith("then discard "):  # Muse Seeker: the card goes straight back
                effect += ". " + said[1].split(" unless ")[0].rstrip(".")
            big = _BIG_SPELL_RE.match(effect) if cast else None
            if big and big.group(1) in _NUMBER_WORDS:  # "...a noncreature spell, if at least four mana was spent to cast it, ..."
                effect = big.group(2)
            effects = _effects_in(effect)
            team = _TEAM_TEMP_RE.search(effect) if (cast or land) else None  # a cast or landfall trigger's team pump; an activated one is the mana sink's
            scaled_mv = None
            if cast and _MV_X_RE.search(effect):  # "put X +1/+1 counters ... where X is that spell's mana value" and its kin
                counters_on, shark, mass, pumped_x = (_MV_COUNTERS_RE.match(effect), _MV_SHARK_RE.match(effect), _MV_AMASS_RE.match(effect), _MV_PUMP_RE.match(effect))
                draw_at = re.search(r"if x is (\w+) or more, draw a card", " ".join(said[1:3]))
                scaled_mv = {"counters": ("self" if counters_on.group(1) == "~" else "target") if counters_on else None,
                             "token": (frozenset(w.capitalize() for w in shark.group(1).split() if w not in _NOT_TOKEN_TYPES), frozenset(k.strip() for k in (shark.group(2) or "").split(",") if k.strip())) if shark else None,
                             "amass": mass.group(1).capitalize() if mass else None, "pump": bool(pumped_x),
                             "draw_at": _NUMBER_WORDS.get(draw_at.group(1), int(draw_at.group(1)) if draw_at.group(1).isdigit() else None) if draw_at else None}
                if not any(scaled_mv.values()):
                    scaled_mv = None
            untaps = bool(cast and re.match(r"^untap ~\.?$", effect))  # Thermo-Alchemist: another ping for each spell
            if (_has_effect(effects) or team or scaled_mv or untaps) and not effect.startswith(("if ", "you may pay")):
                trigger = _boosted(effects, red)
                if scaled_mv:
                    trigger["mv_scaled"] = scaled_mv
                if untaps:
                    trigger["untap_ping"] = True
                if cast and len(said) > 1:
                    after = said[1].rstrip(".")
                    instead = re.match(r"^if five or more mana was spent to cast that spell, (.*) instead$", after)
                    if instead:  # Opus: the bigger result replaces the plain one
                        trigger["big"] = _boosted(_effects_in(instead.group(1)), red)
                        trigger["big_pump"] = bool(_PUMP_SELF_RE.search(instead.group(1)))
                    if after.startswith("then discard ") and after.endswith("unless five or more mana was spent to cast that spell"):
                        trigger["free_at"] = 5  # Muse Seeker: no discard once five mana went in
                if gate:
                    trigger["min_mv"] = int(gate.group(1))
                if team:
                    trigger["team_temp"] = int(team.group(1))
                if big and big.group(1) in _NUMBER_WORDS:
                    trigger["min_mv"] = _NUMBER_WORDS[big.group(1)]
                if cast:
                    profile["on_cast"].append({"spell": cast.group(1), "once": "only once each turn" in ln, **trigger})
                else:
                    profile["landfall"].append(trigger)
            continue
        etb = _ETB_PING_RE.match(ln)
        if etb:
            said_kind = ln.split(" enters")[0]
            if "creature" in said_kind:  # Impact Tremors: a creature of yours; Weftstalker Ardent: or an artifact (the noncreature ones are counted apart)
                profile["etb_ping"] += int(etb.group(1) or etb.group(2))
            if "artifact" in said_kind:
                profile["art_ping"] += int(etb.group(1) or etb.group(2))
            profile["etb_red"] = red and bool(etb.group(1))
        ping = _PING_RE.match(ln)
        if ping:
            profile["ping"] += int(ping.group(1))
            profile["ping_red"] = red
        attacker = _ATTACKER_HIT_RE.match(ln)
        if attacker and is_permanent and not ping:
            power, side, alone, damage, who, loser, life = attacker.groups()
            profile["attack_hits"].append({
                "amount": int(damage or life), "each": (who or loser) == "each opponent", "alone": bool(alone),
                "max_power": int(power) if side == "less" else None, "min_power": int(power) if side == "greater" else None,
                "by_attacker": ln.split(", ", 1)[1].startswith(("that creature", "it ")), "damage": bool(damage)})
            continue
        tapped = _TAP_HIT_RE.match(ln)
        if tapped and is_permanent:
            profile["tap_hits"].append({"amount": int(tapped.group(1)), "each": tapped.group(2) == "each opponent", "cost": 0})
            continue
        bite = _ENTER_BITE_RE.match(ln)
        if bite and is_permanent:
            profile["enter_bite"] = {"other": bite.group(1) == "another", "type": None if bite.group(2) == "creature" else bite.group(2).capitalize(),
                                     "by_entering": " it deals" in bite.group(0)}
            continue
        punished = _PUNISHER_RE.match(ln)
        if punished and is_creature:  # Vexing Devil: an opponent takes the damage to be rid of it
            profile["punisher"] = int(punished.group(1))
            continue
        counted_bite = _COUNT_BITE_RE.match(ln)
        if counted_bite and is_permanent:
            kind = counted_bite.group(1).capitalize()
            profile["enter_bite"] = {"other": False, "type": kind, "by_entering": False, "count": kind}
            continue
        if is_aura and _AURA_BITE_RE.match(ln):
            profile["aura_bite"] = True
            continue
        reflect = _REFLECT_RE.match(ln)
        if reflect and is_permanent:
            profile["reflect"] = "each" if reflect.group(1) == "each opponent" else "one"
            continue
        fling = _FLING_RE.match(ln)
        if fling and is_creature:
            profile["fling"] = sum(int(x) if x.isdigit() else 1 for x in re.findall(r"\{([^}]+)\}", fling.group(1)))
            continue
        if not is_permanent:
            pinged, swept = _CREATURE_BURN_RE.search(ln), _SWEEP_RE.search(ln)
            if pinged and not profile["creature_burn"]:  # tiers and modes: the first is the cheapest
                profile["creature_burn"] = int(pinged.group(1))
            if swept:
                profile["sweep"] = {"amount": int(swept.group(1)), "spares": (swept.group(2) or "").capitalize() or None,
                                    "ground": bool(swept.group(3))}
            if ln.startswith(_PER_CREATURE_LESS):
                profile["per_creature_less"] = True
        if is_equipment or is_aura:
            equip = _EQUIP_RE.match(_ABILITY_WORD_RE.sub("", ln))  # "Krishna — Equip {3}"
            if equip:
                price = sum(int(sym) if sym.isdigit() else 1 for sym in re.findall(r"\{([^}]+)\}", equip.group(1)))
                if ln.startswith("equip legendary"):
                    equip_legend = price
                elif ln.startswith("equip {") or equip_cost is None:  # the plain cost beats "equip Hero {3}" and the like
                    equip_cost = price
                equip_less_power = equip_less_power or "less to activate, where x is the power of the creature" in ln
            base = _EQUIP_BASE_RE.search(ln)
            if base:
                equip_base = (int(base.group(1)), int(base.group(2)))
            if ln.startswith("whenever equipped creature attacks") and "there is an additional combat phase" in ln:
                equip_combat = "all" if "untap each attacking creature" in ln else "equipped"
            struck = re.match(r"^whenever equipped creature deals combat damage to a player, (.*)$", ln) if is_equipment else None
            cut = struck.group(1).replace("this equipment", "~").split(". when ")[0] if struck else ""  # what comes before a later "when you next cast"
            if struck and "choose" not in cut:  # Sword of Fire and Ice: 2 damage and a card; Sword of Wealth and Power: a Treasure
                made = _effects_in(cut)
                if _has_effect(made):
                    equip_hits.append(_boosted(made, red))
            swung = re.match(r"^whenever equipped creature attacks( alone)?, (.*)$", ln) if is_equipment else None
            if swung and not re.search(r"choose|\bsacrifice\b|\btap\b|additional combat", swung.group(2)):  # Sword of the Animist: a basic land onto the battlefield
                made = _effects_in(swung.group(2))
                if _has_effect(made) or made["gain"]:
                    equip_swings.append({**_boosted(made, red), "alone": bool(swung.group(1))})  # Reaper's Talisman: only when it swings by itself
            bonus = _EQUIP_BONUS_RE.search(ln)
            if bonus:
                equip_bonus += int(bonus.group(1))
                equip_tough += int(bonus.group(2)) - int(bonus.group(1))
            if re.search(r"(?:equipped|enchanted) creature [^.]*\bhaste\b", ln):
                equip_haste = 1
            if re.search(r"(?:equipped|enchanted) creature [^.]*double strike", ln):
                equip_double = True
        if ln.startswith("living weapon"):
            living_weapon = True
        if is_equipment and re.match(r"^if a triggered ability of equipped creature triggers, that ability triggers an additional time\.?$", ln):
            trigger_double = True
        if is_equipment and re.match(r"^when (?:this equipment|~) enters, (?:you may )?attach it to (?:up to one )?target creature you control\.?(?: (?:that creature gains [a-z ]+ until end of turn|untap that creature)\.?)?$", ln):
            attach_free = True
        if is_equipment and re.match(r"^when (?:this equipment|~) enters, manifest dread, then attach (?:this equipment|~|it) to that creature\.?$", ln):
            attach_free = True  # Conductive Machete, Killer's Mask: the face-down creature it makes carries it
        typed = re.match(r"^when (?:this equipment|~) enters, attach it to target ([a-z]+) you control\.?$", ln) if is_equipment else None
        if typed and typed.group(1) != "creature":
            attach_free = typed.group(1).capitalize()  # Dwarven Mattock: only a Dwarf will do
        tapped_in = _ENTERS_TAPPED_RE.match(ln) if is_creature else None
        if tapped_in:
            profile["enters_tapped"] = True
            profile["stun"] = _NUMBER_WORDS.get(tapped_in.group(1) or "", 0) if tapped_in.group(1) else (99 if "doesn't untap" in ln else 0)
        if is_creature and profile["enters_tapped"] and _STAYS_TAPPED_RE.match(ln):
            profile["stun"] = 99  # an untap ability (Grimgrin, Leviathan) isn't followed, which reads it low rather than high
        if _LEVEL_RE.match(ln):
            leveled = True  # a Class: what is printed below has to be paid for first
        if activated:
            continue
        shared = _TEAM_KEYWORDS_RE.match(ln)
        if shared and is_permanent and not triggered and "until end of turn" not in ln:
            profile["team_kw"] = profile["team_kw"] | {k for k in _COMBAT_KEYWORDS if k in shared.group(1)}
        if is_permanent and not triggered and ln.startswith("all creatures have haste") and "until end of turn" not in ln:
            profile["global_haste"] = profile["all_haste"] = True  # theirs too, which only the Duel has to care about
        if is_permanent and re.match(r"^each other creature you control with a \+1/\+1 counter on it has haste\.?$", ln):
            profile["haste_who"] = ("counter",)  # Gallia
            continue
        tribe_haste = re.match(r"^(?!creature)([a-z]+?)s you control have haste\.?$", ln) if is_permanent else None  # Saheeli, Jewel of Avishkar's Thopters
        if tribe_haste:
            profile["haste_who"] = ("subtype", frozenset({tribe_haste.group(1).capitalize()}))
            continue
        if is_permanent and re.match(r"^whenever a creature you control with flying enters, it gains haste until end of turn\.?$", ln):
            profile["haste_who"] = ("flying",)  # Dragon Tempest
            continue
        given = _TEAM_HAS_RE.search(ln)
        if given and not triggered and "until end of turn" not in ln and "as long as" not in ln:
            who, _other = _which_creatures(ln[:given.start()])
            if "lifelink" in given.group(1) and who is None:
                profile["global_lifelink"] = True
            if "haste" in given.group(1):
                if who is None:
                    profile["global_haste"] = profile["global_haste"] or not leveled
                else:
                    profile["haste_who"] = who
        if re.match(r"^(?:this artifact|~) enters with a page counter on it\.?$|^whenever your commander enters or attacks, put a page counter on ~\.?$", ln):  # Tome of Legends
            profile["pages"] = "commander"
            continue
        if re.match(r"^when there are four or more page counters on ~, exile it\. if you do, you gain 4 life\.?$", ln):  # Mazemind Tome
            profile["pages"] = "tome"
            continue
        if is_creature and re.match(r"^when ~ enters?, if (?:they're|it's) not a token, create two tokens that are copies of (?:them|it), except the tokens aren't legendary\.?$", ln):  # The Notary Hobbits
            profile["copy_self"] = 2
            continue
        if is_permanent and re.match(r"^you may cast spells from your hand without paying their mana costs\.?$", ln):  # Omniscience
            profile["free_spells"] = True
            continue
        if is_permanent and re.match(r"^you can spend mana of any type to cast creature spells\.?$", ln):  # Vizier of the Menagerie
            profile["any_creature_mana"] = True
            continue
        arrives_bigger = re.match(r"^each ([a-z]+) you control enters with an additional \+1/\+1 counter on it\.?$", ln) if is_permanent else None
        if arrives_bigger:  # Dragonstorm Globe
            profile["enter_counter"] = arrives_bigger.group(1).capitalize()
            continue
        if is_permanent and re.match(r"^as long as you control another elf, you may play an additional land on each of your turns\.?$", ln):  # Thranduil's Company
            profile["tribe_drop"] = "Elf"
            continue
        if is_permanent and re.match(r"^whenever you attack while you control a creature with power 4 or greater, you draw a card and lose 1 life\.?$", ln):  # The Chief Warg
            profile["you_attack"].append({**_boosted({**_effects_in(""), "draw": 1, "lose": 1}, red), "big_needed": 4})
            continue
        if is_permanent and re.match(r"^at the beginning of combat on your turn, if creatures you control have total power 8 or greater, target creature you control gains haste until end of turn\.?$", ln):  # Surrak
            profile["end_if"].append({"cond": ("total", 8), "when": "combat", "boost": 0, **_boosted(_effects_in(""), red), "haste_one": True})
            continue
        if re.match(r"^(?:[a-z' ]{3,24} \u2014 )?when ~ enters(?: from a graveyard|, if it was kicked),", ln):  # Triarch Praetorian, Verix: not a plain cast
            continue
        dredged = re.match(r"^(?:when ~ enters, )?mill (\w+) cards, then (?:you may )?return an? (creature or land|creature or spacecraft|permanent) card from your graveyard to your hand\.?$", ln)
        if dredged:  # Grapple with the Past, Vanille, Fell Gravship
            profile["mill"] += _num(dredged.group(1))
            profile["etb_special"].append({**_boosted(_effects_in(""), red), "regrow": dredged.group(2)})
            continue
        if re.match(r"^whenever ~ attacks, play one of the faces at random\.$", ln):  # Typhoid Mary
            profile["on_attack"].append({**_boosted(_effects_in(""), red), "mary": True, "scaling": None, "cost": 0, "needs": None})
            continue
        technomancy = re.match(r"^when ~ enters, mill three cards, then return any number of artifact creature cards with total mana value (\d+) or less from your graveyard to the battlefield\.?$", ln)
        if technomancy:  # Technomancer
            profile["mill"] += 3
            profile["etb_special"].append({**_boosted(_effects_in(""), red), "raise_artifacts": int(technomancy.group(1))})
            continue
        if re.match(r"^when ~ enters, sacrifice another creature\. you gain x life and draw x cards, where x is that creature's power\.?$", ln):  # Disciple of Bolas
            profile["etb_special"].append({**_boosted(_effects_in(""), red), "bolas": True})
            continue
        if re.match(r"^target opponent mills eight cards\. you may put an artifact card from that player's graveyard onto the battlefield under your control\.?$", ln):  # Grasping Tentacles
            profile["etb_special"].append({**_boosted(_effects_in(""), red), "take_rock": True})
            continue
        if is_permanent and re.match(r"^at the beginning of your end step, assimilate target creature card from a graveyard\.?$", ln):  # Death Is Irrelevant
            profile["end_if"].append({"cond": ("always", 0), "when": "end", "boost": 0, **_boosted(_effects_in(ln.split(", ", 1)[1]), red)})
            continue
        if is_permanent and re.match(r"^whenever ~ enters or attacks, assimilate a creature card exiled with it\. if you can't, exile up to one target creature\.?$", ln):  # Borg Cube
            profile["etb_special"].append({**_boosted(_effects_in(""), red), "cube": True})
            profile["on_attack"].append({**_boosted(_effects_in(""), red), "cube": True, "scaling": None, "cost": 0, "needs": None})
            continue
        if is_permanent and re.match(r"^whenever another nontoken artifact you control enters, you may pay \{2\}\. if you do, create a token that's a copy of it\. if the token isn't a creature, it becomes a 2/2 robot villain creature in addition to its other types\.?$", ln):  # Ultron
            profile["art_copy"] = 2
            continue
        if is_creature and _GEAR_DRAIN_RE.match(ln):  # Whiplash
            profile["gear_drain"] = True
            continue
        if is_creature and ln.startswith("whenever ~ becomes tapped to pay a teamwork cost, "):
            profile["teamwork_tap"] = _effects_in(ln.split(", ", 1)[1])  # Agent Maria Hill: tapped for another card's teamwork cost, not by attacking
            continue
        if is_creature and re.match(r"^~ can't be blocked if you've cast a historic spell this turn\.?$", ln):
            profile["evade_historic"] = True  # Relic Runner
            continue
        if ln.startswith(("whenever ~ attacks", "whenever ~ and at least", "whenever ~ enters or attacks", "whenever ~ becomes tapped")):
            cheat = _CHEAT_RE.search(ln)
            if cheat:
                profile["cheat"] = {w.strip() for w in re.split(r",| or | and ", cheat.group(1)) if w.strip()}
            body = ln.split(", ", 1)[1] if ln.startswith(("whenever ~ enters or attacks, ", "whenever ~ becomes tapped, ", "whenever ~ attacks, ")) else ln  # its own "whenever" is no condition
            if _attack_needs(ln) is not None and body.startswith("if ") and ", " in body:
                body = body.split(", ", 1)[1]  # the gate is `needs`: what is left is the effect
            effects = _effects_in(body, condition_checked=_attack_needs(ln) is not None)
            team = _TEAM_TEMP_RE.search(ln)
            if team:
                effects["team_temp"] = int(team.group(1))  # Syr Vondam: the rest of the team gets +1/+0 until end of turn
            scaled = _find_scaling(ln, red)
            equipped = bool(_EQUIPPED_DRAW_RE.search(ln))
            if equipped:
                effects["draw"] = 0
            _board_reading(effects, ln)
            hoard = _POWER_TREASURE_RE.search(ln)
            if hoard:
                effects["treasure"] = 0
            price = re.search(r"you may pay ((?:\{[^}]+\})+)\. (?:if|when) you do", ln)
            cost = sum(int(x) if x.isdigit() else 1 for x in re.findall(r"\{([^}]+)\}", price.group(1))) if price else 0
            if (_has_effect(effects) or scaled or equipped or team) and (price or (not re.search(r"\bif you do\b", ln) and "you may pay" not in ln)
                                                                          or _LOOT_AWAY_RE.search(ln) or effects.get("trade")):
                profile["on_attack"].append({**_boosted(effects, red), "scaling": scaled, "cost": cost, "equipped_draw": equipped,
                                             "needs": None if effects.get("only_without") else _attack_needs(ln),
                                             "passing": bool(effects["tokens"] and "attacking" in ln and _PASSING_RE.search(ln)),
                                             "treasures": (int(hoard.group(1)), _num(hoard.group(2))) if hoard else None})
            if not ln.startswith("whenever ~ enters or attacks"):
                continue
            if effects.get("trade") or effects.get("gain_per"):  # the same on entering
                profile["etb_special"].append(_boosted({**_effects_in(""), **{k: effects[k] for k in ("trade", "gain_per") if effects.get(k)}}, red))
            # "target opponent ... loses 3 life" happens on entering too (damage worded as burn is picked up below)
            if effects["one"] and not _BURN_RE.search(ln):
                profile["etb_special"].append(_boosted({**_effects_in(""), "one": effects["one"], "one_damage": effects["one_damage"],
                                                        "draw": effects["draw"], "gain": effects["gain"]}, red))
        if _BURDEN_LOSE_RE.match(ln):
            profile["burden_lose"] = True
            continue
        if _EACH_TURN_RE.match(ln):
            sacrifice = _SACRIFICE_RE.search(ln)
            if sacrifice:
                profile["sacrifice"] = {"type": sacrifice.group(1), **_boosted(_effects_in(sacrifice.group(2)), red)}
                continue
            # a condition, or a one-time payoff that takes the permanent with it (Eye of Jace)
            conditional = bool(re.match(r"at [^,]*, if (?!~ is)", ln) or re.search(r"\bthen if\b|\bsacrifice (?:~|this \w+)", ln))
            if re.match(r"at the beginning of your upkeep, discard a card\b", ln):  # the price comes with it
                profile["each_turn_discard"] += 1
            tok = None if conditional else _tokens_in(ln)
            if tok:
                profile["each_turn_tokens"].append(tok)
                if ln.startswith("at the beginning of each player's upkeep, you "):  # Verdant Kraken: the opponents' upkeeps come round too
                    profile["each_turn_tokens"].append(tok)
            drain = None if conditional else _DRAIN_RE.search(ln)
            if drain:
                profile["each_turn_drain"] += int(next(g for g in drain.groups() if g))
                profile["each_turn_red"] = red and "damage" in drain.group(0)
            else:
                profile["each_turn_scaling"] = _find_scaling(ln, red) or profile["each_turn_scaling"]
            profile["each_turn_mill"] += _effects_in(ln)["mill"]
            profile["each_turn_gain"] += _effects_in(ln)["gain"]
            if not conditional:
                profile["each_turn_lose"] += _effects_in(ln)["lose"]  # Deadpool, Trading Card: you lose 3 life
            if not re.match(r"at [^,]*, if ", ln):
                profile["each_turn_treasure"] += _effects_in(ln)["treasure"]
                profile["each_turn_tempt"] += _effects_in(ln)["tempt"]
            counters = _counters_in(ln)
            if counters and not re.match(r"at [^,]*, if ", ln):
                when = "end" if "end step" in ln else "combat" if "of combat" in ln else "start"
                profile["each_turn_counters"].append({"when": when, **counters})
            continue
        if triggered and not re.match(r"when(?:ever)? ~ enters", ln):  # not "whenever a creature enters", which happens many times
            continue
        # a spell's own effect line, or an enters-the-battlefield trigger
        here = _effects_in(ln)
        tutor = _TUTOR_HAND_RE.search(ln) if is_creature and re.match(r"when ~ enters", ln) else None  # Fierce Empath, Goblin Matron
        here["tutor_hand"] = (tutor.group(1) or "", int(tutor.group(2)) if tutor.group(2) else None, tutor.group(3) or "exact") if tutor else None
        profile["mill"] += here["mill"]
        profile["gain"] += here["gain"]
        profile["lose"] += here["lose"]
        extras = {k: here[k] for k in ("heartwood", "treasure", "junk", "blood_made", "art_deathtouch", "hand_pump", "no_block", "fire", "art_discount", "siege", "villain_loot", "add_red", "drain_yard", "swarm", "land_fetch", "tutor_hand", "spawn", "tempt", "discover", "monarch", "extra_turn", "poison", "investigate",
                                       "connive", "explore", "scry", "surveil", "land_hand", "land_top", "yard_top", "blink", "dig", "sac_draw", "mirror", "entomb_one", "team_temp", "reveal_top", "discard_random", "target_pump", "target_pump_n", "token_scale", "dig", "sac_draw")}
        if (here["polymorph"] or here["assimilate"] or here["group_draw"] or here["counters"] or any(v for k, v in extras.items() if k != "target_pump_n")) and not profile["mass_polymorph"]:
            profile["etb_special"].append(_boosted({**_effects_in(""), "polymorph": here["polymorph"], "assimilate": here["assimilate"], "assimilate_own": here.get("assimilate_own"),
                                                    "group_draw": here["group_draw"], "counters": here["counters"], **extras}, red))
        tok = _tokens_in(" ".join(x for x in re.split(r"(?<=\.) |, then (?=artifact creatures you control gain)", ln) if "until end of turn" not in x))  # Heroic Reinforcements: the pump is another sentence
        if tok:
            profile["tokens"].append(tok)
            gated = re.match(r"when ~ enters, if you control another ([a-z]+), ", ln)
            if gated and is_creature:
                profile["etb_gate"] = gated.group(1).capitalize()  # Dwynen's Elite: only with another Elf already out
        drain = _DRAIN_RE.search(ln)
        if drain and (not triggered or re.match(r"when(?:ever)? ~ enters", ln)):
            profile["drain"] += int(next(g for g in drain.groups() if g))
            profile["drain_red"] = red and "damage" in drain.group(0)
        burn = _BURN_RE.search(ln)  # a spell's own line or an enters trigger: aimed at a player
        if burn and not (is_permanent and not triggered):
            profile["burn"] = max(profile["burn"], int(burn.group(1)))  # modes and kickers: one use, the plain amount
            profile["burn_any"] = "target (" not in burn.group(0) and not re.search(r"to target (?:player|opponent)", burn.group(0))
            profile["burn_red"] = red
        for rx in _SCALING_RES:
            scaled = rx.search(ln)
            if scaled and _scaling(scaled.group(1)):
                profile["scaling"] = _scaling(scaled.group(1))
                profile["scaling_red"] = red and "damage" in scaled.group(0)
                profile["scaling_one"] = _one_target(scaled.group(0))
                profile["scaling_gain"] = bool(re.search(r"you gain (?:life equal to the life lost|that much life)", ln))  # Gray Merchant
                break
        token_anthem = _TOKEN_ANTHEM_RE.search(ln)
        anthem = token_anthem or _ANTHEM_RE.search(ln)
        # "as long as you have 7 life more than you started with" (Leyline of Hope) isn't a bonus you simply have
        lasting = is_permanent and "until end of turn" not in ln and "as long as" not in ln
        shrink = re.match(r"(?:other )?creatures you control get -(\d)/-\d", ln) if is_permanent else None
        if shrink:
            profile["anthem"] -= int(shrink.group(1))
        who, other = (("token",), False) if token_anthem else _which_creatures(ln[:anthem.start()]) if anthem else (None, False)
        if anthem and not triggered and lasting:
            if who is None and "with flying get" in anthem.group(0).lower():
                who = ("flying",)  # Empyrean Eagle: the others that fly
            if who is None:
                profile["anthem"] += int(anthem.group(1))
            elif profile["type_anthem"] is None:  # only some creatures (colorless, legendary, one color or type ...)
                profile["type_anthem"] = (who, int(anthem.group(1)))
            else:  # a second kind (Wilt-Leaf Liege: green and white)
                profile["type_anthem_more"].append((who, int(anthem.group(1))))
            profile["anthem_other"] = profile["anthem_other"] or other
            profile["anthem_gap"] = int(anthem.group(2)) - int(anthem.group(1))
        elif anthem and "until end of turn" in ln and not is_permanent and (who is None or who[0].startswith("not_")):
            profile["pump"] += int(anthem.group(1))
        elif not is_permanent and (one_pump := _PUMP_ONE_RE.match(ln)):  # a trick: +N/+N on one attacker
            profile["pump_one"] += int(one_pump.group(1))
        if is_creature and re.match(r"~ is the chosen type in addition to its other types\.?$", ln):
            profile["is_chosen_type"] = True
            continue
        chosen = re.match(r"(?:other )?creatures you control of the chosen type get \+(\d+)/\+\d+\.?(?P<vigil> as long as you have the city's blessing, they also have vigilance\.?)?$", ln)
        if chosen and is_permanent:
            if chosen.group("vigil"):
                profile["hive"]["blessed_vigil"] = True  # Adaptive Automaton: the type the deck has most of, picked as it enters
            profile["chosen_anthem"] = int(chosen.group(1))
            continue
        tribe = _TRIBE_ANTHEM_RE.search(ln)
        if tribe and not triggered and lasting:
            kind = tribe.group(1)
            if kind.endswith("ve") and ln[tribe.end(1):tribe.end(1) + 1] == "s":
                kind = kind[:-2] + "f"  # Elves, Wolves, Dwarves are Elf, Wolf, Dwarf
            profile["tribe_anthem"] = (kind.capitalize(), int(tribe.group(2)))
    if any(_has_effect(a) for a in loyalty_abilities):  # at least one ability the clock understands
        raw = (stats.get(normalize_name(name)) or {}).get("l")
        profile["loyalty"] = {"start": int(raw) if raw is not None and str(raw).isdigit() else 4, "abilities": loyalty_abilities}
    gear_rules = {"walls": walls["gear_walls"], "toughness_hits": walls["gear_toughness"], "tough": equip_tough}
    if is_equipment and (equip_bonus or equip_tough or equip_haste or equip_double or living_weapon or equip_base or equip_combat or profile["tap_hits"] or equip_hits or equip_swings
                         or any(t.get("special") == "helm" for t in profile["end_if"])
                         or trigger_double or "prowess" in _granted_keywords(lines)
                         or walls["gear_walls"] or walls["gear_toughness"] or profile["hive"].get("planisphere") or profile["hive"].get("soul_size")
                         or profile["hive"].get("bloodchief") or profile["hive"].get("heirloom")
                         or any(profile["hive"].get(k) for k in ("materia", "shuriken", "per_color", "scope", "boots", "plating", "orb", "chopper", "microsizer", "torch", "cudgels"))):
        plain = equip_cost if equip_cost is not None else equip_legend if equip_legend is not None else 3
        profile["equipment"] = {"bonus": equip_bonus, "haste": bool(equip_haste), "double": equip_double,
                                "equip": plain, "legend": equip_legend, "less_power": equip_less_power, "base": equip_base,
                                "combat": equip_combat or None, "living_weapon": living_weapon, "attach_free": attach_free, "trigger_double": trigger_double, "kw": _granted_keywords(lines),
                                "tap_hits": profile["tap_hits"], "hits": equip_hits, "swings": equip_swings, **gear_rules}
    if is_equipment and clamp_effects and _has_effect(clamp_effects) and clamp_shrinks:
        profile["clamp"] = {"equip": equip_cost if equip_cost is not None else 3, "shrinks": clamp_shrinks, "effects": _boosted(clamp_effects, red)}
    if is_aura and (equip_bonus or equip_haste or equip_double or walls["gear_toughness"] or profile["global_haste"]):
        profile["aura"] = {"bonus": equip_bonus, "haste": bool(equip_haste), "double": equip_double, "kw": _granted_keywords(lines),
                           **gear_rules}
    if profile["shrunk"]:  # Patched Plaything cast from hand
        profile["power"] = max(0, profile["power"] - profile["shrunk"])
        profile["toughness"] = max(0, profile["toughness"] - profile["shrunk"])
    if saga:
        profile["chapters"], profile["hoard_saga"] = _chapters(entry, info, stats)
        for key in ("tokens", "etb_special"):
            profile[key] = []
    if "0/2 red dragon egg creature token with defender" in low:  # Nesting Dragon: the Egg hatches when it dies
        profile["landfall"] = [{**t, "tokens": [(n, power, types | {"Hatchling"}, d, tough, kw | {"defender"}) for n, power, types, d, tough, kw in t["tokens"]]}
                               for t in profile["landfall"]]
    return profile if keep or _useful(profile) or profile["fleeting"] else None


def _chapters(entry: CardEntry, info: dict, stats: dict) -> tuple[list, tuple | None]:
    """A Saga's chapters in order, each read like a spell of its own (None when it does nothing the clock follows), and
    ("Treasures needed", tokens made) when it gives itself up for something once you hold enough (The Misty Mountains Cold)."""
    found: dict[int, str] = {}
    for line in (info.get("oracle_text") or "").split("\n"):
        chapter = _CHAPTER_RE.match(line.strip())
        if chapter:
            for numeral in chapter.group(1).split(", "):
                if numeral in _ROMAN:
                    found[_ROMAN[numeral]] = chapter.group(2)
    hoard = None
    out: list = []
    for number in range(1, max(found, default=0) + 1):
        text = found.get(number, "")
        gate = _HOARD_SAGA_RE.search(text)
        if gate:
            made = _tokens_in(gate.group(2).lower())
            hoard = (_num(gate.group(1).lower()), made) if made else hoard
            text = text.replace(gate.group(0), "")
        if text.lower().startswith("you may sacrifice"):
            text = ""
        if text.lower().startswith("for each opponent, tap up to one target creature that player controls. goad those creatures."):
            text = ""  # Kang Dynasty: the card is drawn when an opponent's goaded creature connects, and they have none
        text = re.sub(r"\b[Tt]his Saga\b", entry.name, text)
        text = re.sub(r"^[A-Z][\w'\u2019]*(?: [\w'\u2019!]+){0,4} \u2014 ", "", text)  # a chapter's name (Wark, Judgment Bolt) is not rules text
        spell = replace(entry, type_line="Sorcery")
        profile = _profile(spell, {**info, "oracle_text": text, "type_line": "Sorcery", "layout": None}, stats, keep=True)
        draws = _draw_info(spell, text) if re.search(r"\bdraws?\b|search your library for (?:a|an|up to one) (?:basic )?land card", text.lower()) else None
        extra = _extra_drops_of(text)[1]  # Azusa's Many Journeys: "You may play an additional land this turn"
        out.append({"profile": profile, "draw": draws, "extra_now": extra} if draws or extra or _useful(profile) or profile["gain"] else None)
    return (out if any(out) or hoard else []), hoard


def _granted_keywords(lines: list[str]) -> frozenset:
    """The combat keywords an Equipment or Aura gives its creature."""
    out: set[str] = set()
    for ln in lines:
        granted = re.search(r"(?:equipped|enchanted) creature (?:gets [^.]*?(?: and |, ))?(?:has|gains) ([^.\"]+)", ln)
        if granted:
            out |= {k for k in _COMBAT_KEYWORDS if k in granted.group(1)}
            out |= {f"annihilator {n}" for n in re.findall(r"annihilator (\d+)", granted.group(1))}  # the Duel makes the other side sacrifice
    return frozenset(out)


def _search_ability(text: str) -> int | None:
    """For a permanent whose only search is an activated ability: the mana that activation costs (0 for one it can't be
    paid with mana alone: None). Wishclaw Talisman's search is {1} on top of casting it."""
    lines = [ln for ln in re.sub(r"\([^)]*\)", "", text).lower().split("\n") if "search your library" in ln]
    costs = [re.match(r'([^:."]*\{[^}]+\}[^:."]*):', ln) for ln in lines]
    if not lines or not all(costs):
        return 0  # searches as it is cast or enters
    cost = costs[0].group(1)
    if re.search(r"\bsacrifice (?!this )|\bdiscard\b|\btap \w+ untapped|three clues|100 charge|\{x\}", cost):
        return None  # paid with things the game doesn't give up
    return sum(int(x) if x.isdigit() else 1 for x in re.findall(r"\{([^}]+)\}", cost) if x not in ("t", "q"))


# -- what makes a spell cheaper ----------------------------------------------------------------------------------------

# "for each ..." and "where X is ..." phrases, as the thing counted (see `count_cut` in _game)
_CUT_COUNTS = [
    (r"creature that died this turn|permanent sacrificed this turn", "died"), (r"creature in your party", "party"),
    (r"card type among cards in your graveyard", "yard_types"), (r"instant and sorcery card in your graveyard", "yard_spells"),
    (r"creature you control with power 4 or greater", "power4"), (r"greatest power among creatures you control", "top_power"),
    (r"greatest toughness among creatures you control", "top_toughness"),
    (r"total power of creatures you control with flying", "flying_power"), (r"differently named lands you control", "land_names"),
    (r"(?:attacking creature|creature your opponents control|artifacts an opponent controls)", "never"),
    (r"1 life your opponents have lost this turn", "opp_life"),
]
# "if ..." and "as long as ..." phrases
_CUT_CONDS = [
    (r"you control an? (legendary creature)$", "legendary"), (r"you control a creature with power 4 or greater", "power4"),
    (r"you control a permanent with mana value 4 or greater", "mv4"), (r"you've cast another spell this turn", "another_spell"),
    (r"you've cast a noncreature spell this turn", "noncreature_spell"), (r"you've drawn two or more cards this turn", "drew_two"),
    (r"you've gained 3 or more life this turn", "gained3"), (r"(?:a creature died this turn|a creature card was put into your graveyard)", "died"),
    (r"there are four or more card types among cards in your graveyard", "delirium"),
    (r"creatures you control have total toughness 10 or greater", "toughness10"),
    (r"a nonland permanent left the battlefield this turn", "died"), (r"it targets", "never"), (r"one or more cards left your graveyard", "never"),
    (r"you control an? ([a-z]+)$", "type"),
]
_SELF_LESS_RE = re.compile(r"^~ costs ((?:\{[^}]+\})+) less to cast(?:,? where x is (.+?)| for each (.+?)| if (.+?)| as long as (.+?)| during your turn)?\.?$")
_AFFINITY_RE = re.compile(r"^affinity for ([a-z ]+?)(?: \(|$)")


def _cut_key(phrase: str, table: list) -> tuple[str, str] | None:
    for pattern, key in table:
        found = re.search(pattern, phrase)
        if found:
            return key, (found.group(1) if found.groups() else "")
    return None


def _cost_rules_of(text: str, name: str = "") -> list[dict]:
    """What makes the card itself cheaper: [{"less": N | None, "count": key, "cond": key}] for "costs {1} less ... for each / if",
    plus {"affinity": what}, {"delve"}, {"convoke"} and {"improvise"}. A condition about the opponents' board never holds in a
    goldfish ("never")."""
    low = re.sub(r"\([^)]*\)", "", text.lower())
    for alias in {name.split(" // ")[0].lower(), name.split(",")[0].lower()} - {""}:
        low = low.replace(alias, "~")
    out = []
    for raw in low.split("\n"):
        ln = re.sub(r"^[^\u2014{}]{2,30} \u2014 ", "", raw.strip())
        found = _SELF_LESS_RE.match(ln)
        if found:
            cost = re.findall(r"\{([^}]+)\}", found.group(1))
            less = sum(int(x) for x in cost if x.isdigit())
            rule: dict = {"less": less or None}
            if "{x}" in found.group(1):
                key = _cut_key(found.group(2) or "", _CUT_COUNTS)
                rule = {"less": None, "count": key[0]} if key else {}
            elif found.group(3):
                key = _cut_key(found.group(3), _CUT_COUNTS)
                rule = {"less": less or 1, "count": key[0]} if key else {}
            elif found.group(4) or found.group(5):
                key = _cut_key(found.group(4) or found.group(5), _CUT_CONDS)
                rule = {"less": less, "cond": key[0], "word": key[1]} if key else {}
            if rule:
                out.append(rule)
            continue
        if m := _AFFINITY_RE.match(ln):
            out.append({"affinity": m.group(1)})
        elif ln in ("delve", "convoke", "improvise"):
            out.append({ln: True})
    return out


_GLOBAL_CUTS = [
    (re.compile(r"^the first (legendary )?creature spell you cast each turn costs \{(\d+)\} less to cast"), lambda m: {"less": int(m.group(2)), "first": "legendary creature" if m.group(1) else "creature"}),
    (re.compile(r"^the second spell you cast each turn costs \{(\d+)\} less to cast"), lambda m: {"less": int(m.group(1)), "nth": 2}),
    (re.compile(r"^spells you cast from your graveyard cost \{(\d+)\} less to cast"), lambda m: {"less": int(m.group(1)), "from_yard": True}),
    (re.compile(r"^colorless spells you cast with mana value (\d+) or greater cost \{(\d+)\} less to cast"), lambda m: {"less": int(m.group(2)), "colorless": True, "mv_min": int(m.group(1))}),
    (re.compile(r"^creature spells you cast cost \{(\d+)\} less to cast for each 1 life your opponents have lost this turn"), lambda m: {"less": int(m.group(1)), "per_life": True, "creature": True}),
    (re.compile(r"^spells you cast of the chosen type cost \{(\d+)\} less to cast"), lambda m: {"less": int(m.group(1)), "chosen": "type"}),
    (re.compile(r"^creature spells (?:you cast )?of the chosen type cost \{(\d+)\} less to cast"), lambda m: {"less": int(m.group(1)), "chosen": "creature_type"}),
]


def _global_cuts_of(lines: list[str]) -> list[dict]:
    out = []
    for ln in lines:
        for rx, make in _GLOBAL_CUTS:
            if m := rx.match(ln):
                out.append(make(m))
    return out


# land drops and the hand limit
_DROPS_RE = re.compile(r"you may play (an|one|two|three|any number of) (?:additional )?lands?(?: on each of your turns| this turn)?")
# cards that look at the opponents' lands
_LAND_TAX_RE = re.compile(r"at the beginning of your upkeep, if an opponent controls more lands than you, you may search your library for up to (\w+) basic land cards[^.]*put them into your hand")
_BEHIND_FETCH_RE = re.compile(r"when ~ enters, if an opponent controls more lands than you, (?:search your library for an? basic [a-z ]*card, put it onto the battlefield tapped|create a lander token)")
OPPONENT_LAND_CHANCE = 0.85  # how often an opponent makes a land drop
_HAND_NONE_RE = re.compile(r"(?:^|\. |\n)you have no maximum hand size(?:\.|$| for the rest)")
_HAND_IS_RE = re.compile(r"(?:^|\. |\n)your maximum hand size is (?!increased)(\w+)")
_HAND_PLUS_RE = re.compile(r"your maximum hand size is increased by (\w+)")
_HAND_OPP_RE = re.compile(r"each opponent's maximum hand size is reduced by (\w+)")


def _extra_drops_of(text: str) -> tuple[int, int]:
    """(extra land drops every turn, extra land drops this turn only) a card's text gives: "You may play an additional land
    on each of your turns", "You may play two additional lands...", "You may play an additional land this turn"."""
    always = now = 0
    for line in re.sub(r"\([^)]*\)", "", text.lower()).split("\n") if "\n" in text else re.split(r"(?<=\.) ", re.sub(r"\([^)]*\)", "", text.lower())):
        found = re.search(r"you may play (an|one|two|three) additional lands?( on each of your turns| this turn)", line.strip())
        if found:
            n = _NUMBER_WORDS.get(found.group(1), 1)
            if "each of your turns" in found.group(2):
                always += n
            else:
                now += n
        elif re.search(r"you may play any number of lands on each of your turns", line):
            always += 7
    return always, now


def _hand_rule(text: str) -> dict | None:
    """What a permanent does to the maximum hand size: {"none": True} (Reliquary Tower), {"is": 8} (Doctor Octopus), {"plus": N},
    {"opp_minus": N} (Jin-Gitaxias: each opponent's is reduced; only a Duel has opponents holding cards)."""
    low = re.sub(r"\([^)]*\)", "", text.lower())
    if "as long as" in low.split("hand size")[0].split("\n")[-1]:
        return None
    rule: dict = {}
    if _HAND_NONE_RE.search(low):
        rule["none"] = True
    if m := _HAND_IS_RE.search(low):
        rule["is"] = _NUMBER_WORDS.get(m.group(1), int(m.group(1)) if m.group(1).isdigit() else 7)
    if m := _HAND_PLUS_RE.search(low):
        rule["plus"] = _NUMBER_WORDS.get(m.group(1), int(m.group(1)) if m.group(1).isdigit() else 1)
    if m := _HAND_OPP_RE.search(low):
        rule["opp_minus"] = _NUMBER_WORDS.get(m.group(1), int(m.group(1)) if m.group(1).isdigit() else 1)
    return rule or None


_CYCLING_RE = re.compile(r"^(basic land|plains|island|swamp|mountain|forest|land|[a-z]+)?cycling ((?:\{[^}]+\})+)", re.M)  # a card type or subtype in front: Halflingcycling, Wizardcycling
_LAND_WORDS = {"basic land", "plains", "island", "swamp", "mountain", "forest", "land", "basic"}


def _cycling_of(text: str) -> dict | None:
    """{"cost": mana, "land": None | "basic" | "plains"...}: "Cycling {2}", "Basic landcycling {1}", "Mountaincycling {1}"."""
    found = _CYCLING_RE.search(re.sub(r"\([^)]*\)", "", text.lower()))
    if not found:
        return None
    symbols = re.findall(r"\{([^}]+)\}", found.group(2))
    word = (found.group(1) or "").strip()
    typed = word if word and word not in _LAND_WORDS and word != "basic" else None  # Halflingcycling: a Halfling card, not a land
    land = None if typed else (word.replace(" land", "").strip() or None)
    x = "x" in symbols  # Cycling {X}{1}{U}: the X is up to the one who cycles it
    token = bool(re.search(r"when you cycle (?:this card|~), create an x/x [a-z ]*creature token with flying", re.sub(r"\([^)]*\)", "", text.lower()))) if x else False
    return {"cost": sum(int(x) if x.isdigit() else 1 for x in symbols if x != "x"), "land": land, "x": x and token,
            "pips": {col.upper(): symbols.count(col) for col in "wubrg" if col in symbols}, **({"type": typed} if typed else {})}


@functools.lru_cache(maxsize=1)
def _creature_types() -> frozenset:
    """Every creature type in the card index, for a changeling."""
    types: set[str] = set()
    for info in gameplay_data_in_index().values():
        line = (info.get("type_line") or "").split("//")[0]
        if "\u2014" in line and ("Creature" in line or "Kindred" in line):
            types.update(w for w in line.split("\u2014", 1)[1].split() if w[:1].isupper())
    return frozenset(types)


def _useful(profile: dict) -> bool:
    """Whether a profile holds anything the game acts on."""
    keys = ("on_cast", "landfall", "burn", "floor", "loyalty", "activated", "scaling", "extra_combat", "ping", "etb_ping", "art_ping", "art_grow", "harness", "color_anthem", "sac_grow", "braids", "yard_haste", "skip_draw", "top_play", "token_drain", "story", "no_lands", "teamwork_tap", "evade_historic", "gain_plus", "gain_twice", "life_anthem", "lands_untapped", "double_draws", "charge_count", "charge_mana", "ozolith", "ozolith_move", "sac_ten", "sac_ten_cost", "exile_discards", "life_draw", "loyalty_tokens", "artifact_dragons", "artifact_trio", "token_draw", "gain_draw", "equipment",
            "aura", "tokens", "drain", "each_turn_tokens", "each_turn_drain", "each_turn_lose", "pump_one", "evolve", "anthem", "chosen_anthem", "is_chosen_type", "tribe_anthem", "pump", "cheat", "on_attack",
            "type_anthem", "mill", "etb_special", "mass_polymorph", "death", "sacrifice", "recast", "yard_lands", "transform",
            "each_turn_scaling", "each_turn_mill", "self_scaling", "cast_milled", "return_lands", "doubles", "chosen_doubles", "stifle", "outlet", "draw_punish",
            "extra_draws", "extra_drops", "hand_size", "land_tax", "behind_fetch", "discounts", "enters_counters", "enters_scaled", "increment", "each_turn_counters", "counter_boost", "token_boost", "on_counters", "creature_enters",
            "discount", "life_pips", "mana", "dies_to", "revive", "returns_dead", "copies", "attach_equipment", "global_lifelink", "creature_gain",
            "grants", "empower", "devotion_gate", "walls_attack", "toughness_hits", "unwall", "wall_enters", "creature_arrivals", "enchant_arrivals", "on_scry", "art_arrivals", "you_attack",
            "on_gain", "end_step_life", "opp_upkeep", "opp_lost", "attack_sacrifice", "emblem", "pact", "draw_on_loss", "tribe_mill_cast",
            "opp_cast", "army_tempts", "tempt_wheel", "cascade", "copy_prepared", "turns_back", "each_turn_treasure", "each_turn_tempt", "connect_treasure", "ring_draw", "connect_draw", "yard_leave", "team_hit_draw", "team_hits", "hit_draw", "hit_effects", "on_tempt", "has_cascade", "storm", "extort", "mobilize", "annihilator",
            "attack_hits", "tap_hits", "enter_bite", "aura_bite", "reflect", "creature_burn", "sweep", "fling", "gear_drain",
            "haste_who", "global_haste", "clamp", "punisher", "chapters", "hoard_saga", "art_lender", "art_flyer", "art_mimic", "flesh", "cast_crews", "food_ping", "food_burn", "food_untap", "flesh_weak", "hive", "art_copy", "free_spells", "any_creature_mana", "enter_counter", "tribe_drop", "winged_return", "ability_draw", "discard_land", "discard_other", "attack_ds", "drawn_army", "plan", "yard_arrive", "blood", "copy_self", "pages", "yard_use", "x_use", "end_double", "cda", "self_boost", "combat_pump", "combat_counters", "regenerate", "yard_return", "end_if", "team_pump", "draw_trigger", "their_draw_step", "cast_self", "on_self_counters")
    return bool(((profile["creature"] or profile["crew"] or profile["station"]) and profile["power"] > 0) or any(profile[k] for k in keys))


def _without_group_draw(profile: dict) -> dict | None:
    """The profile with wheels and shared extra draws removed: with nothing punishing the opponents for drawing they are
    card draw, not a way to win, and stay with the mana table."""
    def solo(a: dict):  # Hex Magic draws only for you: nothing about it is shared
        return a["group_draw"] if (a.get("group_draw") or {}).get("cards") == -1 else None

    def strip(effects: list) -> list:
        return [e for e in ({**e, "group_draw": solo(e)} for e in effects) if _has_effect(e)]

    out = {**profile, "extra_draws": 0, "etb_special": strip(profile["etb_special"]), "activated": [
        {**a, "group_draw": solo(a)} for a in profile["activated"] if _has_effect({**a, "group_draw": solo(a)})]}
    return out if _useful(out) else None


# -- what a commander does that the clock can't read -----------------------------------------------------------------

# keywords that change nothing against opponents who never block, attack or remove anything
_DEFENCE_RE = re.compile(r"^ward\b|can't attack (?:you\b|jaces\b|~s\b)|^(?:your )?opponents can't (?:cast|gain|attack|activate)\b|^[^.:]* you control have (?:(?:vigilance|lifelink|flying|trample|menace|reach|"
                         r"deathtouch|first strike|hexproof|indestructible)(?:,? and |, )?)+\.$", re.I)
_NO_EFFECT_RE = re.compile(r"^(?:flying|first strike|vigilance|trample|lifelink|deathtouch|menace|reach|indestructible|hexproof|shroud|"
                           r"flash|defender|fear|intimidate|skulk|shadow|horsemanship|\w*walk|ward\b.*|protection from .*|"
                           r"partner\b.*|friends forever|choose a background|doctor's companion|~ can be your commander|"
                           r"~ can't be countered|~ can't be blocked(?! if you've cast a historic spell).*)\.?$", re.I)


def _unread_lines(entry: CardEntry, info: dict, stats: dict) -> list[str]:
    """The lines of a card's text that change nothing in its profile, so the simulation plays as if they weren't
    printed. Keywords that can't matter in a goldfish are left out. A line that is only partly understood counts
    as read."""
    lines = [ln.strip() for ln in (info.get("oracle_text") or "").split("\n") if ln.strip()]
    whole = _profile(entry, info, stats)
    unread = []
    for i, line in enumerate(lines):
        shown = re.sub(r"\s*\([^)]*\)", "", line).strip()
        if not shown:  # reminder text only
            continue
        plain = shown
        for alias in (entry.name.split(" // ")[0], entry.name.split(",")[0]):
            plain = re.sub(re.escape(alias), "~", plain, flags=re.I)
        plain = re.sub(r"\bthis (?:creature|spell)\b", "~", plain, flags=re.I)
        if _DEFENCE_RE.search(plain) or all(_NO_EFFECT_RE.match(part.strip()) for part in re.split(r"[,;] ", plain)):
            continue
        loyal = _LOYALTY_RE.match(line.lower()) if "Planeswalker" in (entry.type_line or "") else None
        # a loyalty ability whose effect isn't read still builds loyalty, so removing it would look like a change
        if (loyal and not _has_effect(_effects_in(loyal.group(2)))) or \
                _profile(entry, {**info, "oracle_text": "\n".join(lines[:i] + lines[i + 1:])}, stats) == whole:
            unread.append(shown)
    return unread


def _not_counted(entry: CardEntry, info: dict, stats: dict, profile: dict | None) -> list[dict]:
    """[{"card", "text"}] for what the commander does that neither goldfish reads, front face then back."""
    front = entry.name.split(" // ")[0]
    out = [{"card": front, "text": t} for t in _unread_lines(entry, info, stats)]
    back = (stats.get(normalize_name(entry.name)) or {}).get("b")
    if back and back.get("x") and profile and profile.get("dies_to") == "land":  # its mana and its way back are counted
        out += [{"card": back["n"], "text": t.strip()} for t in re.sub(r"\([^)]*\)", "", back["x"]).split("\n")
                if t.strip() and not t.strip().startswith("{T}: Add") and not _TEMPLE_BACK_RE.search(t.strip().lower())]
    elif back and back.get("x") and not (profile and profile.get("back")):
        out.append({"card": back["n"], "text": "The other side of the card is never played."})
    elif back and back.get("x"):
        face = SimpleNamespace(name=back["n"], type_line=back["tl"], cmc=entry.cmc, mana_cost=entry.mana_cost or info.get("mana_cost"))
        out += [{"card": back["n"], "text": t}
                for t in _unread_lines(face, {"oracle_text": back["x"]}, {normalize_name(back["n"]): {"p": back.get("p")}})]
    return out


# -- paying costs ----------------------------------------------------------------------------------------------------

class _NoncreatureMana(RestrictedMana):
    """A source whose mana may only be spent on noncreature spells (The Emperor of Palamecia)."""
    only = frozenset({"noncreature"})


ABILITY = frozenset({"ability"})


def _types_of(card: dict) -> frozenset:
    """The words a spell is known by for mana that can only be spent on some of them: its types, supertypes and subtypes, lower
    case, with "noncreature" for what isn't one."""
    words = {w.lower() for w in re.findall(r"[A-Za-z]+", (card.get("type_line") or "").split("//")[0])}
    words |= {w.lower() for w in card.get("subtypes") or ()}
    if "creature" not in words:
        words.add("noncreature")
    if "artifact" not in words:
        words.add("nonartifact")
    return frozenset(words)


def _pay(sources: list[set], pips: dict[str, int], mv: int, noncreature: bool = False, types: frozenset | None = None) -> list[set] | None:
    """Mana sources left after paying a spell (colored pips from distinct sources that make the color, the rest
    generic from the least flexible sources), or None when it can't be paid. `types`: what is being paid for (see _types_of);
    mana that can only be spent on some things (a Delighted Halfling's, The Emperor's) is left alone otherwise. Without it a
    payment is an ability."""
    if types is None:
        types = frozenset({"noncreature"}) if noncreature else ABILITY
    off_limits = [x for x in sources if isinstance(x, RestrictedMana) and not (x.only & types)]
    if off_limits:
        sources = [x for x in sources if not any(x is y for y in off_limits)]
    if mv > len(sources):
        return None
    needed = [col for col, n in pips.items() for _ in range(n)]

    def makes(x: set) -> set:
        return x | x.upgrade_makes if isinstance(x, UpgradedMana) and x.upgrade_only & types else x
    # restricted mana goes first, then the sources that can do the least
    order = sorted(range(len(sources)), key=lambda j: (not isinstance(sources[j], RestrictedMana), isinstance(sources[j], PainMana), len(sources[j])))
    used: set[int] = set()

    def assign(i: int) -> bool:
        if i == len(needed):
            return True
        for j in order:
            if j not in used and needed[i] in makes(sources[j]):
                used.add(j)
                if assign(i + 1):
                    return True
                used.discard(j)
        return False

    if not assign(0):
        return None
    rest = [sources[j] for j in order if j not in used]
    generic = mv - len(needed)
    return (rest[generic:] if generic > 0 else rest) + off_limits


def free_mana(sources: list) -> int:
    """The mana that can be spent on anything: a source that only pays for some spells isn't counted by the card-draw routines."""
    return sum(1 for x in sources if not isinstance(x, RestrictedMana))


def pain_paid(pool: list, left: list, cast: list) -> int:
    """Life paid this turn for pain lands: each spent pain land that had to pay a colored pip the other spent sources couldn't."""
    gone = [x for x in pool if not any(x is y for y in left)]
    hurt = [x for x in gone if isinstance(x, PainMana)]
    if not hurt:
        return 0
    free = [x for x in gone if not isinstance(x, PainMana)]
    paid = 0
    for card in cast:
        for col, n in sorted((card.get("pips") or {}).items(), key=lambda kv: sum(1 for x in free if kv[0] in x)):
            for _ in range(n):
                match = next((x for x in free if col in x), None)
                if match is not None:
                    free.remove(match)
                    continue
                match = next((x for x in hurt if col in x), None)
                if match is not None:
                    hurt.remove(match)
                    paid += match.price
    return paid


# -- kicker, warp and teamwork: a second version of the card for the turns it can pay for it ------------------------------

_KICKER_RE = re.compile(r"^kicker ((?:\{[^}]+\})+)\s*$", re.I | re.M)
_WARP_RE = re.compile(r"^warp(?:\u2014| )((?:\{[^}]+\})+)(?:, pay (\d+) life)?\.?\s*$", re.I | re.M)
_TEAMWORK_RE = re.compile(r"^teamwork (\d+)\s*$", re.I | re.M)
_OVERLOAD_RE = re.compile(r"^overload ((?:\{[^}]+\})+)\s*$", re.I | re.M)
_UNEARTH_RE = re.compile(r"^unearth ((?:\{[^}]+\})+)\s*$", re.I | re.M)
_ENCORE_RE = re.compile(r"^encore ((?:\{[^}]+\})+)\s*$", re.I | re.M)
_EVOKE_RE = re.compile(r"^evoke ((?:\{[^}]+\})+)\s*$", re.I | re.M)
_FORETELL_RE = re.compile(r"^foretell ((?:\{[^}]+\})+)\s*$", re.I | re.M)
_IF_PAID_RE = r"(?:if|when) (?:this spell|this creature|this permanent|this artifact|this enchantment|it|~) (?:was kicked|was cast using teamwork|was cast from exile)"
_NUMBERISH_RE = re.compile(r"\d|^(?:an?|one|two|three|four|five|six|seven|eight|nine|ten|twice|double)$|^[+-]")


def _swap_numbers(base: str, kicked: str) -> str | None:
    """`base` with the numbers (and counts like "two") that `kicked` changes: "deals 2 damage to any target" and "it deals 4 damage"
    give "deals 4 damage to any target"; None when they differ in more than numbers."""
    import difflib
    a, b = base.split(), kicked.split()
    out, changed = [], False
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, [w.lower() for w in a], [w.lower() for w in b], autojunk=False).get_opcodes():
        if op == "equal":
            out += a[i1:i2]
        elif op == "replace" and any(_NUMBERISH_RE.match(w.rstrip(".,")) for w in b[j1:j2]):
            out += b[j1:j2]
            changed = True
        elif op in ("replace", "delete"):
            out += a[i1:i2]
        # an insert is words only the kicked text has ("it", "that creature"): not wanted
    return " ".join(out) if changed else None


def _paid_text(text: str) -> str:
    """The card's text as it reads when its optional cost (kicker, teamwork) has been paid: the conditions come off, and a
    sentence that says "instead" takes the place of the one before it."""
    text = re.sub(r"\s*\([^)]*\)", "", text)
    lines = []
    for ln in text.split("\n"):
        if re.match(r"^(?:kicker|teamwork)\b", ln, re.I):
            continue
        ln = re.sub(r", " + _IF_PAID_RE + r"(?: with its [^,]+)?, ", ", ", ln, flags=re.I)
        sentences = re.split(r"(?<=[.!?])\s+", ln.strip())
        out: list[str] = []
        for sent in sentences:
            m = re.match(r"^(?:\u2022 )?" + _IF_PAID_RE + r",? (?P<rest>.*?)\.?$", sent, re.I)
            if not m and not re.search(r" if (?:this spell|it) was cast using teamwork\.?$", sent, re.I):
                out.append(sent)
                continue
            if not m:  # "...unless its controller pays {4} instead if this spell was cast using teamwork": the stronger price stands
                out.append(sent)
                continue
            rest = m.group("rest")
            instead = bool(re.search(r"\binstead\b", rest, re.I))
            rest = re.sub(r"\s*\binstead(?: of \w+)?\b\s*", " ", rest, flags=re.I).strip()
            merged = _swap_numbers(out[-1].rstrip("."), rest) if instead and out else None
            if merged:
                out[-1] = merged + "."
            elif instead and out:
                out[-1] = rest[:1].upper() + rest[1:] + "."
            else:
                out.append(rest[:1].upper() + rest[1:] + ".")
        lines.append(" ".join(out))
    result = "\n".join(lines)
    result = re.sub(r"(?i)\bthat (?:creature|permanent|player)'s controller\b", "target opponent", result)  # Repulsor Blast's 2 damage
    result = re.sub(r"(?im)^it also deals\b", "This spell deals", result)
    result = re.sub(r"(?im)^it enters\b", "This creature enters", result)
    result = re.sub(r"(?i)\b(two|three|four|five|six) ((?:[a-z+/\-0-9]+ ){0,3}?)(card|counter|token|creature)\b(?!s)", r"\1 \2\3s", result)
    if re.search(r"(?i)\b(?:two|three|four|five|six) basic land cards", result):
        result = re.sub(r"(?i)\b(reveal|put) it\b", r"\1 them", result)
    return result


# -- one game --------------------------------------------------------------------------------------------------------

def _name_keys(name: str) -> set[str]:
    return {normalize_name(name), normalize_name(name.split(" // ")[0])}


def _play(deck: list[dict], commander: dict | None, deck_colors: set[str], combos: list[dict], rng: random.Random,
          scenario: str | dict | None = None) -> dict:
    """One goldfish game, start to finish (see _game)."""
    game = _game(deck, commander, deck_colors, combos, rng, scenario)
    while True:
        try:
            next(game)
        except StopIteration as done:
            return done.value


class _Yard(list):
    """The graveyard: a list that tells `leave` (set by the game) when a card is taken out, for "whenever cards leave your graveyard",
    and `arrive` when cards are put in."""
    leave = None
    arrive = None

    def append(self, card) -> None:
        if isinstance(card, dict):
            card = card.get("printed", card)  # an assimilated creature is its own card again
        super().append(card)
        if self.arrive is not None:
            self.arrive([card])

    def extend(self, cards) -> None:
        cards = list(cards)
        super().extend(cards)
        if self.arrive is not None and cards:
            self.arrive(cards)

    def remove(self, card) -> None:
        super().remove(card)
        if self.leave is not None:
            self.leave(card)


def _game(deck: list[dict], commander: dict | None, deck_colors: set[str], combos: list[dict], rng: random.Random,
          scenario: str | dict | None = None, link=None):
    """One game, a turn at a time: yields after each of your turns and returns the result. With `link` (duel.py) there is
    one opponent with a board: it hears about this side, picks attackers, resolves blocks and casts removal.
    `scenario` is None or a dict of what the opponents do: {"wipe": turn} (every creature dies at the
    start of that turn unless a protection spell is in hand), {"spot": p} (from turn 3, each turn with chance p your best
    creature is removed), {"cmd": n} (the commander is removed at the end of each of the first n turns it is cast).
    "wipe" and "commander" are shorthand for the first and third."""
    plan = {"wipe": WIPE_TURN} if scenario == "wipe" else {"cmd": 2} if scenario == "commander" else dict(scenario or {})
    wipe_turn, spot_chance = plan.get("wipe"), plan.get("spot", 0.0)
    table = Table(deck, deck_colors, rng)
    table.auto_draw = False  # the clock spends mana on damage first and card draw with what is left
    creatures: list[dict] = []     # {"power", "subtypes", "ready", "ds", "bonus", "counters", "token", "decayed"}
    equipment: list[dict] = []     # {"bonus", "haste", "double", "equip", "on"}
    on_battlefield: set[str] = set()
    vehicles: list[dict] = []      # Vehicles on the battlefield, in the same shape as a creature, but only a creature when crewed
    permanents: list[dict] = []    # {"card", "profile", "creature": its creature dict or None, "commander"}
    cast_kinds: set[str] = set()   # "noncreature" / "instant": what has been cast this turn
    gaps: list[tuple] = []         # (toughness minus power, which creatures, source to skip) of the anthems out
    entered = 0                    # lands that came in this turn
    yard: _Yard = _Yard()          # your graveyard: spells cast, permanents that were destroyed, cards milled
    milled: list[dict] = []        # the cards milled this turn
    commander_tax = 0
    pw_loyalty: dict[int, int] = {}
    life_paid = 0  # spent instead of black mana (K'rrik)
    necro_life = 0  # paid to Necropotence
    citadel_life = 0  # paid to Bolas's Citadel
    ozolith_bank = 0  # counters from creatures that died, waiting on The Ozolith
    spent_abilities: set[tuple[int, int]] = set()  # once-a-game abilities already used
    counter_depth = 0
    turn_now = 0
    wiped = False
    removals_left = plan.get("cmd", 0)
    opponents = 1 if link else OPPONENTS
    life_banked = LIFE             # your own life, before this turn's gains and payments (only a duel reads it)
    last_sources: list = []        # mana left open at the end of your last turn
    poison = table_poison = 0      # poison counters on one opponent, and across all of them
    spells_this_turn = 0
    instants_turn = [0]  # instants and sorceries cast this turn
    cast_this_turn: list[dict] = []   # what was cast so far this turn, for "the first creature spell each turn costs less"
    deaths_turn = 0                   # creatures that died this turn
    damage_turn_start = 0             # damage dealt before this turn, for "for each 1 life your opponents have lost this turn"
    monarch = False
    clues = 0
    junk_artifacts = 0             # Food, Blood and the like: they only count as artifacts
    extra_turns = 0                # extra turns waiting, played as another untap, card and attack
    returning: list[dict] = []     # cards coming back at the next end step (Avacyn)
    came_back: dict[int, int] = {}   # how many times a card that returns by itself (persist) has already come back
    commander_in_hand = False      # no commander tax from there (The Scarab God)
    gained = lost = 0              # your life gained and lost this turn
    history: list = []             # TRACE only: what the game looked like at the start of each turn
    foretold: dict[int, int] = {}  # id of a card exiled face down -> the turn it was foretold
    warped_once: set[int] = set()  # id of each card that has been warped this game: from exile it is cast for its full price
    gain_depth = 0
    tempted = 0                    # times the Ring has tempted you
    red_noncombat = 0              # red noncombat damage this turn (what turns Temple of Power back)
    held_emblems: list[dict] = []   # the rules of each emblem in the game, yours and the ones you gave
    emblem_ds = False               # an emblem gives your creatures double strike
    frozen: list | None = None      # duel: the death watchers as they stood, while creatures die together
    flip_deaths: dict[int, int] = {}  # death triggers resolved this turn, for cards that turn over on the fourth
    used_this_turn: set[tuple[int, int]] = set()  # "only once each turn" life triggers
    chapter_pump: list[int] = []    # team pumps from Saga chapters this turn
    boosts: list[tuple] = []        # (+N, which creatures, the permanent left out of its own "other creatures")
    hasty: list[tuple] = []         # haste for only some creatures
    global_haste = False
    global_lifelink = False
    each_turn_drains: list[tuple[int, bool]] = []  # (amount, damage from a red source) per permanent
    each_turn_tokens: list[tuple] = []
    attack_pings: list[tuple[int, bool]] = []
    etb_pings: list[tuple[int, bool]] = []
    art_pings: list[tuple[int, bool]] = []
    draw_punishers: list[dict] = []
    extra_draws = 0
    extra_combat_once = 0
    extra_combat_costs: list[int] = []
    cheat = None
    damage_before = [0]  # what had been dealt when the turn began
    damage = 0          # dealt to one opponent
    table_damage = 0    # dealt across all three (an each-opponent effect hits every one of them)
    combat_life = 0     # the part of it that came from attacking
    combo_won = False   # a combo went off
    cmd_damage = 0      # combat damage the commander has dealt to one opponent
    # Each opponent for the whole-table figure: what is left of their life, of the 21 commander damage and of the 10 poison.
    # The commander (and its poison) goes at the first one standing, other single-target damage at the last, so they
    # don't waste each other's work.
    pod = [{"life": LIFE, "cmd": COMMANDER_DAMAGE, "poison": POISON_KILL} for _ in range(1 if link else OPPONENTS)]
    voltron = sum(1 for c in deck if c.get("profile") and (c["profile"]["equipment"] or c["profile"]["aura"])) >= VOLTRON_PIECES
    kill_turn = None
    table_turn = None
    combo_turn = None
    combo_fired = False
    combo_used = [None]            # the pieces of the combo that went off
    combo_waiting = [None]         # the pieces of a combo cast this turn that goes off next turn, once its creatures can act
    combo_whole = [False]          # ...and it took out the whole table, not one opponent
    combo_one = [False]            # whether the combo waiting to go off only takes out one opponent
    commander_cast = None
    cast_count = 0
    mono_red = deck_colors == {"R"}
    turn_card_red = [mono_red]     # whether what is entering now is a red source

    def creature_red(c: dict) -> bool:
        """Whether a creature is a red source: its card, or for a token the only color the deck has."""
        profile = (c.get("card") or {}).get("profile")
        return bool(profile["red"]) if profile else mono_red

    suspended: list = []      # [card, time counters]
    fleeting_copies: list = []  # attacking token copies to be exiled at the end step
    tossed_count = [0]        # cards discarded this turn
    bots_owed = [0]
    loki_card: list = [None]  # the spell Lady Loki is about to replace

    def doom_tossed(card: dict) -> None:
        tossed_count[0] += 1
        card["tossed_on"] = turn_now
        if card not in yard:
            return
        converter = next(iter(hive("converter_keep")), None)
        later = next(iter(hive("discard_play")), None)
        if later is not None and not card.get("mayhem"):  # play it from exile
            yard.remove(card)
            table.hand.append({**card, "until": turn_now + (later["profile"]["hive"]["discard_play"] == "next")})
        elif converter is not None and not card.get("mayhem"):
            yard.remove(card)
            converter.setdefault("exiled", []).append(card)

    def connive(creature: dict | None) -> None:
        """Draw, discard; a nonland discard is a +1/+1 counter. Then what watches a creature connive."""
        table.draw(1)
        if any(c.get("kind") != "land" for c in discard(1)):
            add_counters(creature, 1)
        for _ in hive("monger"):
            for c in [c for c in creatures if "Villain" in c["subtypes"]]:
                add_counters(c, 1)
        bots_owed[0] += len(hive("connive_bot"))
        for perm in hive("purpose"):
            add_counters(creature, 1)
            perm["plans"] = perm.get("plans", 0) + 1
            if perm["plans"] >= 6 and perm["profile"]["hive"].get("purpose_six"):
                kill_permanent(perm, turn_now)
                top = table.library[:4]
                del table.library[:4]
                for card in top:
                    if card.get("kind") == "land":
                        table.hand.append(card)
                    else:
                        free_cast(card, turn_now)

    def villain_enters(c: dict) -> None:
        for perm in hive("strucker"):
            if "Villain" in c["subtypes"] and "strucker" not in used_this_turn and perm["creature"] is not c and not (
                    perm["creature"] is None and entering_card[0] is perm["card"]):
                used_this_turn.add("strucker")
                connive(c)

    def suspend(card: dict) -> None:
        suspended.append([card, 2])

    def exile_until_nonland() -> dict | None:
        over: list = []
        while table.library and table.library[0].get("kind") == "land":
            over.append(table.library.pop(0))
        found = table.library.pop(0) if table.library else None
        table.library.extend(over)
        return found

    def titan_draw(body: dict) -> None:
        shared = sum(1 for c in creatures if c is not body and c["subtypes"] & body["subtypes"])
        if shared:
            table.draw(shared)
            discard(1)

    def copy_attacker(card: dict, turn: int, attackers: list, sacrificed: bool) -> None:
        """A tapped and attacking token copy, gone at the end step."""
        front = (card.get("type_line") or "").replace("Legendary ", "")
        deal_each(resolve({**card, "is_token": True, "permanent": True, "draw": None, "type_line": front}, turn))
        perm = permanents[-1] if permanents else None
        if perm is None or perm["creature"] is None or perm["card"].get("name") != card.get("name"):
            return
        body = perm["creature"]
        body["ready"], body["swung"] = turn, turn
        if sacrificed:
            body["subtypes"] = set(body["subtypes"]) | {"Illusion"}
        attackers.append(body)
        fleeting_copies.append((perm, sacrificed))

    def villain_upkeep(turn: int, first: dict | None) -> None:
        tossed_count[0] = 0
        if first is not None and first.get("kind") != "land" and any(c is first for c in table.hand):  # Molecule Man's miracle
            table.hand.remove(first)
            free_cast(first, turn)
        for held in list(suspended):
            held[1] -= 1
            if held[1] <= 0:
                suspended.remove(held)
                free_cast(held[0], turn)
                if permanents and permanents[-1]["card"] is held[0] and permanents[-1]["creature"] is not None:
                    permanents[-1]["creature"]["ready"] = turn
        for perm in hive("market"):  # Black Market Connections: while the life is there
            for mode in perm["profile"]["hive"]["market"]:
                if lost >= (35 if mode == "gold" else 25):
                    continue
                if mode == "gold":
                    treasure(turn, 1)
                    nonlocal_lost(1)
                elif mode == "card":
                    table.draw(1)
                    nonlocal_lost(2)
                else:
                    make_tokens([(1, 3, frozenset({"Shapeshifter", "Villain", popular("creature").capitalize()}), False, 2, frozenset())], turn)
                    nonlocal_lost(3)

    def villain_attack(turn: int, attackers: list, sources: list) -> list:
        for perm in hive("doom_connive"):
            chosen = max((c for c in creatures if "Villain" in c["subtypes"]), key=power_of, default=None)
            if chosen is not None:
                chosen["menaced"] = turn
                connive(chosen)
        if not attackers:
            return sources
        in_attack = lambda body: body is not None and any(c is body for c in attackers)
        if hive("self_melee") or hive("team_melee"):  # one opponent attacked: +1/+1
            for c in attackers:
                gives = len(hive("team_melee")) - sum(1 for p in hive("team_melee") if p["creature"] is c)
                gives += sum(1 for p in hive("self_melee") if p["creature"] is c)
                c["temp"] = c.get("temp", 0) + gives
        for _ in hive("archnemesis"):
            deal_one(2)
            table.draw(1)
            gain_life(2)
        for _ in hive("time_platform"):
            found = max((c for c in yard if c.get("kind") != "land" and c.get("mv", 0) >= 2), key=lambda c: c.get("mv", 0), default=None)
            if found is not None:
                yard.remove(found)
                suspend(found)
        for perm in hive("kang_prime"):
            if in_attack(perm["creature"]) and (found := exile_until_nonland()) is not None:
                suspend(found)
        for perm in hive("titan"):
            if in_attack(perm["creature"]):
                titan_draw(perm["creature"])
        for perm in hive("zemo"):
            body = perm["creature"]
            if not in_attack(body):
                continue
            spell = max((c for c in yard if not c.get("permanent") and c.get("kind") != "land" and c.get("mv", 0) <= power_of(body)),
                        key=lambda c: c.get("mv", 0), default=None)
            if spell is not None and (paid := pay_for(spell, sources)) is not None:
                sources = paid
                yard.remove(spell)
                free_cast(spell, turn)
                if spell in yard:
                    yard.remove(spell)
                add_counters(body, 1)
        for perm in hive("laser"):
            if in_attack(perm["creature"]):
                for _ in range(min(tossed_count[0], 6)):
                    copy_attacker(perm["card"], turn, attackers, False)
        for perm in hive("loki_copy"):
            if in_attack(perm["creature"]):
                other = max((p for p in permanents if p is not perm and p["creature"] is not None and "Villain" in p["creature"]["subtypes"]
                             and p["card"].get("profile")), key=lambda p: power_of(p["creature"]), default=None)
                if other is not None:
                    copy_attacker(other["card"], turn, attackers, True)
        return sources

    def villain_moves(turn: int, sources: list) -> list:
        for perm in hive("converter_make"):
            if perm.get("exiled") and perm.get("used_at") != turn:
                perm["used_at"] = turn
                card = perm["exiled"].pop()
                yard.append(card)
                if card.get("kind") == "land":
                    treasure(turn, 1)
                else:
                    make_tokens([(1, 2, frozenset({"Rogue"}), False, 2, frozenset())], turn)
        for card in [c for c in yard if c.get("mayhem") and c.get("tossed_on") == turn]:
            if card in yard and (paid := _pay(sources, card["mayhem"]["pips"], card["mayhem"]["mana"])) is not None:
                sources = paid
                yard.remove(card)
                free_cast(card, turn)
        return sources

    def villain_end(turn: int, sources: list) -> list:
        while bots_owed[0] and (paid := _pay(sources, {}, 1)) is not None:
            sources, bots_owed[0] = paid, bots_owed[0] - 1
            make_tokens([(1, 2, frozenset({"Robot", "Villain", "Artifact"}), False, 2, frozenset())], turn)
        bots_owed[0] = 0
        for perm, sacrificed in fleeting_copies:
            if perm in permanents:
                if sacrificed:
                    give_up_permanent(perm, turn)
                else:
                    kill_permanent(perm, turn, exiled=True)
        fleeting_copies.clear()
        called = any(c.get("cmd") and (c.get("swung") == turn or c.get("born") == turn) for c in creatures)
        for card in [c for c in yard if hive_of(c).get("endless")]:
            if called and (paid := _pay(sources, {"B": 1}, 2)) is not None:
                sources = paid
                yard.remove(card)
                table.hand.append(card)
        return sources

    no_block = [0, 0]        # [turn, how many of their creatures can't block]
    pending_gear: list = []  # (card, every piece) to attach once its creature is down

    def spill(amount: int) -> None:
        """Damage to the other opponents: only the whole table's total grows."""
        nonlocal table_damage
        table_damage += 2 * amount

    def gear_onto(body: dict, turn: int, every: bool) -> None:
        loose = sorted((item for item in equipment if item["on"] is not body and not item.get("living_weapon")), key=lambda i: -i["bonus"])
        for item in loose if every else loose[:1]:
            attach(item, body, turn)

    def exile_to_play(turn: int, sources: list, perm: dict | None = None) -> list:
        """The top card, playable now: cast it if the mana is there, else it waits until the permission ends."""
        if not table.library:
            return sources
        top = table.library.pop(0)
        if top.get("kind") != "land" and (paid := pay_for(top, sources)) is not None:
            free_cast(top, turn)
            return paid
        held = {**top, "until": turn if perm is None else 999}
        if perm is not None:
            table.hand[:] = [c for c in table.hand if c is not perm.get("rise_card")]
            perm["rise_card"] = held
        table.hand.append(held)
        return sources

    def gear_attack(turn: int, attackers: list, sources: list) -> list:
        for _ in hive("barret"):
            rebel = max((c for c in creatures if "Rebel" in c["subtypes"]), key=power_of, default=None)
            if rebel is not None:
                gear_onto(rebel, turn, False)
        for _ in hive("slots"):
            table.scry(1)
            if table.library:
                size = table.library[0].get("mv", 0)
                sources = exile_to_play(turn, sources)
                if attackers:
                    best = max(attackers, key=power_of)
                    best["temp"] = best.get("temp", 0) + size
        if not attackers:
            return sources
        for _ in hive("soldiers"):
            best = max(attackers, key=power_of)
            best["temp"] = best.get("temp", 0) + sum(1 for c in creatures if "Soldier" in c["subtypes"])
        for perm in hive("automaton_gear"):
            if any(c is perm["creature"] for c in attackers):
                gear_onto(perm["creature"], turn, True)
        for perm in hive("jenova"):
            if any(c is perm["creature"] for c in attackers):
                target = max((c for c in attackers if not modified(c)), key=lambda c: -power_of(c), default=perm["creature"])
                target["cells"] = target.get("cells", 0) + 1  # a cell counter adds no size, but the creature is modified
                for c in creatures:
                    if modified(c) and "base_was" not in c:
                        c["base_was"], c["base"] = c.get("base"), (7, 5)
        size = _blockers_at(turn)[2] if BLOCKS else 0
        colors = len({col for p in permanents for col, n in (p["card"].get("devo") or {}).items() if n and col in "WUBRG"})
        for item in equipment:
            wearer = item["on"]
            if wearer is None or not any(c is wearer for c in attackers):
                continue
            if item.get("shuriken") and size > power_of(wearer):
                add_counters(wearer, size - power_of(wearer))
            if item.get("per_color"):
                wearer["temp"] = wearer.get("temp", 0) + colors - item["bonus"]
            if item.get("boots"):  # a commander deck always has a nonbasic land
                wearer["slips"] = turn
            if item.get("scope") and table.library and table.library[0].get("kind") == "land":
                land = table.library.pop(0)
                table.battlefield.append(table.land_entry(land, turn, True))
                land_arrived(land, turn)
                land_entered(turn)
        return sources

    def ninja_in(turn: int, attackers: list, blocked: dict, sources: list) -> list:
        """Ninjutsu: an unblocked attacker goes back and the Ninja comes in attacking."""
        card = next((c for c in table.hand if c.get("ninjutsu") and c.get("profile")), None)
        if card is None:
            return sources
        free = [c for c in attackers if id(c) not in blocked and not c.get("cmd") and power_of(c) < card["profile"]["power"]]
        if not free:
            return sources
        cost = card["ninjutsu"]
        paid = _pay(sources, cost["pips"], cost["mana"])
        if paid is None:
            return sources
        weakest = min(free, key=power_of)
        attackers.remove(weakest)
        perm = next((p for p in permanents if p["creature"] is weakest), None)
        creatures[:] = [c for c in creatures if c is not weakest]
        if perm is not None:
            permanents.remove(perm)
            if not perm["card"].get("is_token"):
                table.hand.append(perm["card"])
        table.hand.remove(card)
        deal_each(resolve(card, turn))
        if permanents and permanents[-1]["card"] is card and permanents[-1]["creature"] is not None:
            body = permanents[-1]["creature"]
            body["ready"], body["swung"] = turn, turn
            attackers.append(body)
        return paid

    def gear_moves(turn: int, sources: list) -> list:
        for perm in hive("gear_back"):
            found = max((c for c in yard if "Equipment" in (c.get("type_line") or "") or "Vehicle" in (c.get("type_line") or "")), key=lambda c: c.get("mv", 0), default=None)
            body = perm["creature"]
            if found is not None and body is not None and body["ready"] <= turn and body.get("tapped") != turn and (paid := _pay(sources, {}, 2)) is not None:
                sources, body["tapped"] = paid, turn
                yard.remove(found)
                table.hand.append(found)
        for card in [c for c in yard if hive_of(c).get("reunion")]:
            victim = min((c for c in creatures if modified(c) and not c.get("cmd")), key=power_of, default=None)
            if victim is not None and power_of(victim) < 3 and (paid := _pay(sources, {}, 3)) is not None:
                sources = paid
                give_up(victim, turn)
                return_to_play(card, turn)
        for _ in hive("breaker"):
            treasure_entry = next((e for e in table.battlefield if e.get("treasure")), None)
            if treasure_entry is not None and len(sources) >= 3 and table.library:
                table.battlefield.remove(treasure_entry)
                gave_up(turn, token=True)
                sources = exile_to_play(turn, sources)
        if any(item.get("materia") and item["on"] is not None for item in equipment):
            while table.library and table.library[0].get("creature") and (paid := pay_for(table.library[0], sources)) is not None:
                sources = paid
                free_cast(table.library.pop(0), turn)
        for perm in hive("enclave"):
            if perm.get("used_at") != turn and any(power_of(c) >= 4 for c in creatures) and (paid := _pay(sources, {}, 3)) is not None:
                sources, perm["used_at"] = paid, turn
                table.draw(1)
        for perm in hive("stronghold"):
            sick = max((c for c in creatures if c["ready"] > turn), key=power_of, default=None)
            if sick is not None and perm.get("used_at") != turn and (paid := _pay(sources, {"R": 1, "W": 1}, 0)) is not None:
                sources, perm["used_at"] = paid, turn
                sick["ready"], sick["temp"] = turn, sick.get("temp", 0) + 2
        return sources

    def gear_end(turn: int, sources: list) -> list:
        for c in creatures:
            if "base_was" in c:
                c["base"] = c.pop("base_was")
        if hive("recruits") and BLOCKS and sum(_blockers_at(turn)[:2]) > len(creatures):  # each opponent has the same blockers
            make_tokens([(len(hive("recruits")) * (len(standing()) or 3), 1, frozenset({"Soldier"}), False, 1, frozenset())], turn)
        for _ in hive("aerith"):
            had = gained - gained_before[0]
            found = max((c for c in yard if c.get("creature")), key=lambda c: c.get("mv", 0), default=None)
            if had > 0 and found is not None:
                if had >= 7 and found.get("profile"):
                    return_to_play(found, turn)
                else:
                    yard.remove(found)
                    table.hand.append(found)
        for perm in hive("furious"):
            if any(power_of(c) >= 4 for c in creatures):
                sources = exile_to_play(turn, sources, perm)
        return sources

    mutagens = [0]
    donating = [False]
    vigor_grown: list = []      # Vigor: (creature, damage prevented)
    shell: list = []      # Mutants, Ninjas and Turtles that connected this combat
    fallen: list = []     # (turn, card) creature cards that left the battlefield

    def mutagen(turn: int, n: int = 1) -> None:
        for _ in range(min(n, 12)):
            mutagens[0] += 1
            artifact_entered(turn)
        if n > 0:
            made_tokens(n)

    def food_mana(ready: int) -> None:
        """Ninja Pizza: a Food is also one mana, once."""
        table.battlefield.append({"makes": set("WUBRG"), "amount": 1, "ready_turn": ready, "land": False, "once": True, "artifact": True})

    def food(turn: int) -> None:
        nonlocal junk_artifacts
        foods_made[0] += 1
        if hive("pizza_mana"):
            food_mana(turn + 1)
        else:
            junk_artifacts += 1
        artifact_entered(turn)
        made_tokens(1)

    def turtle_enters(c: dict) -> None:
        nonlocal clues
        batch_enters(c)
        if hive("april") and set(c["subtypes"]) & {"Mutant", "Ninja", "Turtle"}:
            for _ in hive("april"):
                clues += 1
                artifact_entered(turn_now)
                made_tokens(1)
        for perm in hive("lita"):
            if perm["creature"] is c or (not c["token"] and perm["card"] is entering_card[0]):
                continue
            when, used = perm.get("alliance", (0, 0))
            used = used if when == turn_now else 0
            if used < 3:
                perm["alliance"] = (turn_now, used + 1)
                if used == 0:
                    add_counters(perm["creature"], 1)
                elif used == 1:
                    food(turn_now)
                else:
                    table.scry(1)

    discounted = [0]     # Armor Wars II: the turn artifact spells are cheaper
    floating = [0]       # mana made by a trigger, spent at the next chance
    winged = [None]      # Brilliant Wings: (who wears it, what it grants)
    story = [False]
    quests = [0, 0]      # Bloodchief Ascension's counters, and the opponents' graveyard cards already answered
    at_upkeep = {"damage": 0, "lost": 0}
    morphs: list = []    # (face-down creature, its card)
    arana_hits = [0]
    legend_hit = [0]     # the turn a legendary creature connected

    burned = [0]         # the last turn an opponent took noncombat damage
    gifted = [0]         # power of the creatures Dack Fayden handed round
    dots: list = []      # cards under Connecting the Dots
    treasure_count = [0]
    at_leaving = [0]     # Experimental Synthesizer leaving: a card to play
    scried_before = [0]
    blinked: list = []   # exiled by Charming Prince until the next end step

    def treasures_out() -> int:
        return sum(1 for e in table.battlefield if e.get("treasure"))

    def second_upkeep(turn: int) -> None:
        nonlocal table_damage
        for perm in hive("demonic"):  # its three good modes, one each upkeep
            step = perm.get("pact_step", 0)
            perm["pact_step"] = step + 1
            if step == 0:
                deal_one(4)
                gain_life(4)
            elif step == 1:
                table.draw(2)
        treasure_count[0] = treasures_out()
        scried_before[0] = table.scried
        table_damage += gifted[0]  # goaded: they attack the opponents
        if doom_clock[0] == turn:
            deal_each(LIFE)
        if burned[0] == turn - 1:
            for card in [c for c in yard if c.get("comes_back")]:
                yard.remove(card)
                table.hand.append(card)

    def second_attack(turn: int, attackers: list, sources: list) -> list:
        for perm in hive("warg_pack"):
            if sum(1 for c in creatures if "Wolf" in c["subtypes"] and c is not perm["creature"]) < 2:
                attackers[:] = [c for c in attackers if c is not perm["creature"]]
        for perm in hive("futurescribe"):
            friend = max((c for c in attackers if c is not perm["creature"]), key=power_of, default=None)
            if friend is not None:
                if table.scried > scried_before[0]:
                    add_counters(friend, 1)
                else:
                    friend["temp"] = friend.get("temp", 0) + 1
        for card in [c for c in yard if hive_of(c).get("phoenix_back")]:
            if deaths_turn >= 2 and card in yard:
                return_to_play(card, turn)
        for perm in hive("kirk"):
            body = perm["creature"]
            entered = perm["drew_at"][0] == turn
            if not entered and not any(c is body for c in attackers):
                continue
            every = not table.hand
            if every:
                discard(1)
                table.draw(1)
            if every or len(attackers) < 3:
                make_tokens([(1, 1, frozenset({"Officer"}), False, 1, frozenset())], turn)
            if every or len(attackers) >= 3:
                for c in attackers:
                    c["temp"] = c.get("temp", 0) + 1
        if not attackers:
            return sources
        for perm in hive("gateway_solved"):
            if perm.get("solved"):
                for c in attackers:
                    c["temp"] = c.get("temp", 0) + 1
        for perm in hive("gateway"):
            if len(attackers) >= 3:
                perm["solved"] = True
        for perm in hive("lannery"):
            spent = max(0, treasure_count[0] - treasures_out())
            if perm["creature"] is not None:
                perm["creature"]["temp"] = perm["creature"].get("temp", 0) + spent
        for perm in hive("storm_mana"):
            if any(c is perm["creature"] for c in attackers):
                floating[0] += 1
        birds = [c for c in attackers if "Bird" in c["subtypes"]]
        for _ in hive("choco") if birds else []:
            seen = table.library[:len(birds)]
            del table.library[:len(seen)]
            pick = max((c for c in seen if c.get("kind") != "land"), key=lambda c: c.get("mv", 0), default=None)
            for card in seen:
                if card is pick:
                    table.hand.append(card)
                elif card.get("kind") == "land":
                    table.battlefield.append(table.land_entry(card, turn, True))
                    land_arrived(card, turn)
                    land_entered(turn)
                else:
                    yard.append(card)
        for _ in hive("dots"):
            for _ in attackers:
                if table.library:
                    dots.append(table.library.pop(0))
        for perm in hive("corsairs"):
            sneak = max((c for c in attackers if set(c["subtypes"]) & {"Goblin", "Orc", "Pirate"} and c.get("slips") != turn), key=power_of, default=None)
            if sneak is not None and their_creatures(turn) and (paid := _pay(sources, {"U": 1}, 3)) is not None:
                sources, sneak["slips"] = paid, turn
        if len(attackers) == 1:
            for perm in hive("believers"):
                body = perm["creature"]
                if body is not None and body is not attackers[0] and body["ready"] <= turn and body.get("tapped") != turn:
                    body["tapped"] = turn
                    attackers[0]["temp"] = attackers[0].get("temp", 0) + 1
                    gain_life(1)
        for perm in hive("daredevil"):
            if table.library:
                if "Hero" in (table.library[0].get("type_line") or "") and perm["creature"] is not None:
                    perm["creature"]["temp"] = perm["creature"].get("temp", 0) + 2
                sources = exile_to_play(turn, sources)
        card, ready = waiting("onslaught", sources)
        if card is not None:
            model = max((p for p in permanents if p["creature"] is not None), key=lambda p: power_of(p["creature"]), default=None)
            x = len(ready) // 2
            if model is not None and x >= 2 and (paid := _pay(ready, {}, 2 * x)) is not None:
                sources = paid
                spend(card, turn)
                for _ in range(min(x, 8)):
                    copy_attacker(model["card"], turn, attackers, True)
        return sources

    def second_hits(turn: int, c: dict, damage_done: int) -> None:
        for card in list(c.get("cipher", ())):
            free_cast({**card, "is_token": True, "cipher": False}, turn)
        for _ in range(c.get("curious", 0)):
            table.draw(1)
        perm = next((p for p in permanents if p["creature"] is c), None)
        if perm is None:
            return
        if c.get("frenzy"):  # Carnage's gift: it is sacrificed once it connects
            give_up_permanent(perm, turn)
        elif perm["profile"]["hive"].get("cecil"):
            nonlocal_lost(damage_done)
            if life_banked + gained - lost <= -LIFE // 2 and perm["profile"]["back"]:
                transform(perm)

    def second_moves(turn: int, sources: list) -> list:
        for perm in hive("picard"):
            officers = [c for c in creatures if "Officer" in c["subtypes"] and c.get("tapped") != turn]
            ship = next((x for x in table.library if "Spacecraft" in (x.get("type_line") or "") and x.get("profile")), None)
            if len(officers) >= 7 and ship is not None:
                for c in officers[:7]:
                    c["tapped"] = turn
                table.library.remove(ship)
                deal_each(resolve(ship, turn))
                put_charge(permanents[-1], 7)
        for perm in hive("marvel_up"):
            if not perm.get("powered") and perm["creature"] is not None and (paid := _pay(sources, {"W": 2}, 7)) is not None:
                sources, perm["powered"] = paid, True
                add_counters(perm["creature"], 1)
                perm["creature"]["kw"] = frozenset(perm["creature"]["kw"]) | {"indestructible"}
        for perm in hive("dion"):
            body = perm["creature"]
            if body is not None and body["ready"] <= turn and (paid := _pay(sources, {"W": 2}, 6)) is not None:
                sources = paid
                transform(perm)
        for perm in hive("dance_wake"):
            body = perm.get("danced")
            if body is not None and body["ready"] <= turn + 1:
                if (paid := _pay(sources, {"B": 1}, 2)) is not None and power_of(body) >= 3:
                    sources, body["ready"] = paid, turn
                else:
                    body["ready"] = turn + 1
        for perm in hive("skull_top"):
            while table.library and table.library[0].get("kind") != "land" and any(w in (table.library[0].get("type_line") or "") for w in ("Artifact", "Legendary", "Saga")) and (
                    paid := pay_for(table.library[0], sources)) is not None:
                sources = paid
                free_cast(table.library.pop(0), turn)
        for card in [c for c in table.hand if c.get("transmute")]:
            if card in table.hand and pay_for(card, sources) is None and not any(c.get("kind") != "land" and c is not card and pay_for(c, sources) is not None for c in table.hand):
                found = next((x for x in table.library if x.get("mv") == card.get("mv") and x.get("kind") != "land" and x.get("name") != card.get("name")), None)
                if found is not None and (paid := _pay(sources, card["transmute"]["pips"], card["transmute"]["mana"])) is not None:
                    sources = paid
                    table.hand.remove(card)
                    yard.append(card)
                    table.library.remove(found)
                    table.hand.append(found)
        return sources

    def second_end(turn: int, sources: list) -> list:
        returning = blinked[:]
        blinked.clear()
        for card in returning:
            if any(card is x for x in yard):
                yard.remove(card)
            deal_each(resolve(card, turn))
        for perm in hive("entomb_second"):
            body = perm["creature"]
            if body is not None and body.get("swung") == turn:
                target = max((c for c in table.library if c.get("creature")), key=lambda c: c.get("mv", 0), default=None)
                if target is not None:
                    table.library.remove(target)
                    yard.append(target)
        for perm in hive("dots_cash"):
            if len(dots) >= len(table.hand) + 3 and perm in permanents and (paid := _pay(sources, {"R": 1}, 2)) is not None:
                sources = paid
                discard(len(table.hand))
                give_up_permanent(perm, turn)
                table.hand.extend(dots)
                dots.clear()
        if table.scried > scried_before[0] and any(e["land"] and "island" in e.get("types", ()) for e in table.battlefield):
            for card in [c for c in yard if c.get("scry_return")]:
                yard.remove(card)
                table.draw(1)
        card, ready = waiting("scheme", sources)
        if card is not None:
            x = min(len(ready), len(creatures))
            if x >= 2 and (paid := _pay(ready, {}, x)) is not None:
                sources = paid
                spend(card, turn)
                for c in sorted(creatures, key=power_of, reverse=True)[:x]:
                    connive(c)
        return sources

    owed_edgar = [0]
    foods_made = [0]
    life_paid_up = [0]      # life spent casting from the top with Gwenom
    doom_clock = [0]        # Doomsday Excruciator: the turn the opponents draw from an empty library
    dungeon = [0, 0]        # rooms entered in the current dungeon, dungeons completed
    boosting: list = []     # cards exiled from hand that make a land tap for two more
    ring_count = [0, 0]     # turn, creatures seen by Elrond that turn
    cast_big: set = set()

    def delirious() -> bool:
        return len({w for c in yard for w in (c.get("type_line") or "").split("//")[0].split("\u2014")[0].split() if w not in ("Legendary", "Basic", "Snow")}) >= 4

    def venture(turn: int) -> None:
        """Lost Mine of Phandelver: Cave Entrance, Goblin Lair, Dark Pool, Temple of Dumathoin."""
        room = dungeon[0]
        dungeon[0] = (room + 1) % 4
        if room == 0:
            table.scry(1)
        elif room == 1:
            make_tokens([(1, 1, frozenset({"Goblin"}), False, 1, frozenset())], turn)
        elif room == 2:
            deal_each(1)
            gain_life(1)
        else:
            table.draw(1)
            dungeon[1] += 1

    def cube_up(turn: int, sources: list) -> list:
        for perm in hive("evendo"):
            if perm.get("station_charge", 0) >= 12:  # {G}, tap it: a green mana for each creature, in place of its own one
                sources = sources + [{"G"} for _ in range(max(0, min(len(creatures), 20) - 2))]
        for perm in hive("cube"):
            if len(sources) >= 7 and any(c.get("kind") != "land" and c.get("mv", 0) > len(sources) for c in table.hand):
                spare = sources[3:]
                sources = spare + spare
        return sources + [set() for c in boosting for _ in range(2) if any(c is x for x in table.hand)]

    def third_cast(card: dict, turn: int) -> None:
        if card.get("hunt"):
            table.draw(1)
            discard(1)
        if card.get("targets_creature") and _types_of(card) & {"instant", "sorcery"}:
            for _ in hive("necroscribe"):
                found = best_in_yard(lambda c: c.get("creature") and c.get("profile"))
                if found is not None:
                    return_to_play(found, turn)
        if card.get("targets_own_creature"):
            for _ in hive("rhino"):
                table.draw(1)
        if card.get("untap_cast"):
            floating[0] += sum(1 for e in table.battlefield if e["land"])
        if card.get("spawn_cast") and any(e["land"] and not set(e.get("colors") or ()) for e in table.battlefield):
            make_tokens([(2, 0, frozenset({"Eldrazi", "Spawn"}), False, 1, frozenset())], turn)
        if card.get("flow_extra") and any("Instant" in (c.get("type_line") or "") for c in yard) and any("Sorcery" in (c.get("type_line") or "") for c in yard):
            table.draw(1)
        if card.get("infusion_dig") and gained > 0:
            table.draw(1)
        if (card.get("profile") or {}).get("hive", {}).get("farideh") and rng.random() < 0.45:
            nonlocal_lost(2)
        if card.get("mv", 0) >= 4:
            for _ in hive("cinder"):
                table.draw(1)
                discard(1)
        if _types_of(card) & {"instant", "sorcery"}:
            for perm in hive("firedancer"):
                if perm["creature"] is not None:
                    if card.get("mv", 0) >= 5:
                        perm["creature"]["claws"] = turn_now

    def third_enters(c: dict) -> None:
        for _ in hive("elrond_ring"):
            table.scry(1)
            if ring_count[0] != turn_now:
                ring_count[0], ring_count[1] = turn_now, 0
            ring_count[1] += 1
            if ring_count[1] == 2:
                tempt(turn_now)

    def third_leaves(perm: dict, turn: int) -> None:
        mine = perm["profile"]["hive"]
        body = perm["creature"]
        if body is not None or "Artifact" in (perm["card"].get("type_line") or ""):
            for watcher in hive("tia"):
                if watcher is not perm and watcher.get("saw") != turn:
                    watcher["saw"] = turn
                    table.draw(1)
        if body is not None and body.get("counters", 0) > 0:
            for watcher in hive("grakmaw"):
                if watcher is not perm:
                    add_counters(watcher["creature"], 1)
        if mine.get("dead_driver"):
            card = best_in_yard(lambda c: c.get("creature") and c.get("mv", 0) <= 2 and c is not perm["card"])
            if card is not None:
                return_to_play(card, turn)
        if mine.get("dreadlord"):
            if their_creatures(turn):
                clear_the_way(turn, their_creatures(turn))
        if mine.get("synth"):
            at_leaving[0] += 1
        if perm["creature"] is not None and perm["creature"].get("comes_again"):
            perm["creature"]["comes_again"] -= 1
            blinked.append(perm["card"])
        if mine.get("stays_enchantment") and perm["creature"] is not None:
            permanents.append({**perm, "creature": None, "profile": {**perm["profile"], "creature": False, "hive": {}}})

    def third_attack(turn: int, attackers: list, sources: list) -> list:
        for perm in hive("bird_maker"):
            small = next((c for c in attackers if power_of(c) <= 1), None)
            if dungeon[1] and small is not None:
                small["kw"] = frozenset(small["kw"]) | {"flying"}
        for perm in hive("hone"):
            if any(c is perm["creature"] for c in attackers) or perm["drew_at"][0] == turn:
                for item in equipment:
                    item["bonus"] += 1
                    if item["on"] is not None:
                        item["on"]["bonus"] += 1
        if hive("dain_ds"):
            worn = [item["on"] for item in equipment if item["on"] is not None]
            for c in attackers:
                if any(c is x for x in worn) and any(p["creature"] is not None and any(p["creature"] is a for a in attackers) for p in hive("dain_ds")):
                    c["claws"] = turn
        for perm in hive("licid"):
            best = max((c for c in attackers if c is not perm["creature"]), key=power_of, default=None)
            if best is not None and their_creatures(turn):
                best["temp"] = best.get("temp", 0) + 1  # flanking: whatever blocks it is one smaller
        if attackers:
            card, paid = waiting("claw", sources)
            if card is not None:
                sources = paid
                spend(card, turn)
                best = max(attackers, key=power_of)
                best["temp"] = best.get("temp", 0) + power_of(best)
                if their_creatures(turn):
                    clear_the_way(turn, 1)
            for card in [c for c in table.hand if c.get("splice_goad")]:
                if instants_turn[0] and their_creatures(turn) and (paid := _pay(sources, {"U": 1, "R": 1}, 4)) is not None:
                    sources = paid
                    clear_the_way(turn, 1)
        return sources

    def third_hits(turn: int, c: dict) -> None:
        for _ in range(c.get("ventures", 0)):
            venture(turn)

    def third_moves(turn: int, sources: list) -> list:
        for perm in hive("ugin_search"):
            found = max((c for c in table.library if c.get("creature") and not c.get("devo")), key=lambda c: c.get("mv", 0), default=None)
            if found is not None and (paid := _pay(sources, {}, 7)) is not None:
                sources = paid
                table.library.remove(found)
                rng.shuffle(table.library)
                table.hand.append(found)
        for perm in hive("planet_station"):
            for c in creatures:
                if perm.get("station_charge", 0) < 12 and c["ready"] > turn and c.get("tapped") != turn:
                    c["tapped"] = turn
                    perm["station_charge"] = perm.get("station_charge", 0) + power_of(c)
        for perm in hive("cinder"):
            if not perm.get("cindered"):
                perm["cindered"] = True
                table.draw(1)
                discard(1)
        for perm in hive("synth"):
            if not perm.get("synthed"):
                perm["synthed"] = True
                sources = exile_to_play(turn, sources)
        while at_leaving[0]:
            at_leaving[0] -= 1
            sources = exile_to_play(turn, sources)
        for perm in hive("forecaster"):
            body = perm["creature"]
            found = next((c for c in table.library if c.get("name") in ("Dragonstorm Globe", "Boulderborn Dragon")), None)
            if body is not None and found is not None and body["ready"] <= turn and (paid := _pay(sources, {}, 2)) is not None:
                sources, body["tapped"] = paid, turn
                table.library.remove(found)
                rng.shuffle(table.library)
                table.hand.append(found)
        for card in [c for c in yard if c.get("scavenge")]:
            if creatures and card in yard and (paid := _pay(sources, card["scavenge"]["pips"], card["scavenge"]["mana"])) is not None:
                sources = paid
                yard.remove(card)
                add_counters(max(creatures, key=power_of), (card.get("profile") or {}).get("power") or 0)
        card, paid = waiting("drill", sources)
        if card is not None:
            ship = next((p for p in permanents if "Spacecraft" in (p["card"].get("type_line") or "")), None)
            if ship is not None:
                sources = paid
                spend(card, turn)
                put_charge(ship, 5)
        card, paid = waiting("evolve", sources)
        if card is not None and creatures:
            offered = min((p for p in permanents if p["creature"] is not None and not p["commander"]), key=lambda p: (power_of(p["creature"]), -p["card"].get("mv", 0)), default=None)
            if offered is not None:
                limit = offered["card"].get("mv", 0) + 2
                found = max((c for c in table.library if c.get("creature") and c.get("profile") and offered["card"].get("mv", 0) < c.get("mv", 0) <= limit), key=lambda c: c.get("mv", 0), default=None)
                if found is not None:
                    sources = paid
                    spend(card, turn)
                    give_up_permanent(offered, turn)
                    table.library.remove(found)
                    rng.shuffle(table.library)
                    deal_each(resolve(found, turn))
        for perm in hive("norn_turn"):
            others = sorted((c for c in creatures if c is not perm["creature"] and c["token"]), key=power_of)
            if len(others) >= 3 and perm["profile"]["back"] and (paid := _pay(sources, {"W": 1}, 3)) is not None:
                sources = paid
                for c in others[:3]:
                    give_up(c, turn)
                transform(perm)
        for perm in hive("elrond_moon"):
            targets = sorted((p for p in permanents if p is not perm and not p["commander"] and not p["card"].get("is_token") and (p["profile"]["etb_special"] or p["profile"]["tokens"])),
                             key=lambda p: castable_value(p["card"]), reverse=True)[:2]
            if len(targets) == 2 and (paid := _pay(sources, {"U": 2}, 7)) is not None:
                sources = paid
                for gone in targets:
                    permanents.remove(gone)
                    creatures[:] = [c for c in creatures if c is not gone["creature"]]
                    blinked.append(gone["card"])
        for perm in hive("basin"):
            if perm.get("basin_on") != turn:
                target = max((c for c in creatures if power_of(c) <= len(sources) and power_of(c) <= 3), key=power_of, default=None)
                if target is not None and (paid := _pay(sources, {}, power_of(target))) is not None:
                    sources, perm["basin_on"] = paid, turn
                    add_counters(target, 1)
        for perm in hive("leap"):
            fodder = next((c for c in creatures if c["token"]), None)
            if fodder is not None and len(table.hand) <= 2 and (paid := _pay(sources, {"G": 1}, 1)) is not None:
                sources = paid
                give_up(fodder, turn)
                found = next((c for c in table.library if c.get("creature")), None)
                if found is not None:
                    table.library.remove(found)
                    table.hand.append(found)
        for card in [c for c in table.hand if c.get("land_booster")]:
            if card in table.hand and not any(card is x for x in boosting) and cost_of(card)[1] > len(sources) and (paid := _pay(sources, {}, 3)) is not None:
                sources = paid
                boosting.append(card)
        for card in [c for c in yard if c.get("eldrazi_back")]:
            fodder = [c for c in creatures if "Eldrazi" in c["subtypes"] and c["token"]]
            if len(fodder) >= 2 and card in yard:
                for c in fodder[:2]:
                    give_up(c, turn)
                yard.remove(card)
                table.hand.append(card)
        for card in [c for c in yard if c.get("rescue")]:
            small = next((c for c in creatures if power_of(c) <= 1 and "flying" not in keywords_of(c)), None)
            if small is not None and card in yard and (paid := _pay(sources, card["rescue"]["pips"], card["rescue"]["mana"])) is not None:
                sources = paid
                yard.remove(card)
                small["bonus"] += 2
                small["kw"] = frozenset(small["kw"]) | {"flying"}
        for card in [c for c in yard if c.get("beam")]:
            back = min((p for p in permanents if p["creature"] is not None and not p["commander"] and (p["card"].get("is_token") or p["profile"]["etb_special"])),
                       key=lambda p: power_of(p["creature"]), default=None)
            land = next((c for c in table.library if c.get("kind") == "land" and ("Basic" in (c.get("type_line") or "") or "Planet" in (c.get("type_line") or ""))), None)
            if back is not None and land is not None and card in yard and (paid := _pay(sources, card["beam"]["pips"], card["beam"]["mana"])) is not None:
                sources = paid
                yard.remove(card)
                permanents.remove(back)
                creatures[:] = [c for c in creatures if c is not back["creature"]]
                if not back["card"].get("is_token"):
                    table.hand.append(back["card"])
                table.library.remove(land)
                rng.shuffle(table.library)
                table.battlefield.append(table.land_entry(land, turn, True))
                land_arrived(land, turn)
                land_entered(turn)
        return sources

    def third_end(turn: int, sources: list) -> list:
        for perm in permanents:
            if hive("echo") and perm["creature"] is not None and perm["drew_at"][0] == turn and perm["profile"]["etb_special"]:
                if any(p["creature"] is not None and p["creature"]["ready"] <= turn for p in hive("echo")) and (paid := _pay(sources, {}, 1)) is not None:
                    sources = paid
                    for a in list(perm["profile"]["etb_special"]):
                        apply_effects(a, turn, perm["creature"])
                break
        while owed_edgar[0]:
            owed_edgar[0] -= 1
            found = best_in_yard(lambda c: c.get("creature"))
            if found is not None and (paid := _pay(sources, {"B": 1}, 1)) is not None:
                sources = paid
                yard.remove(found)
                table.hand.append(found)
        for perm in hive("exdeath"):
            if perm["profile"]["back"] and sum(1 for c in yard if not _types_of(c) & {"instant", "sorcery"}) >= 6:
                transform(perm)
        card, paid = waiting("summons", sources)
        if card is not None and len(paid) >= 2:
            x = len(paid)
            sources = []
            spend(card, turn)
            seen = table.library[:x]
            share = sum(1 for c in table.library if c.get("creature")) / max(1, len(table.library))
            mill(x)
            zombies = sum(1 for c in seen if c.get("creature")) + int(share * x * (len(standing()) or 3))  # their libraries run creatures like yours
            make_tokens([(zombies, 2, frozenset({"Zombie"}), False, 2, frozenset())], turn)
        card, paid = waiting("populate", sources)
        if card is not None:
            model = max((c for c in creatures if c["token"] and power_of(c) >= 3), key=power_of, default=None)
            if model is not None:
                sources = paid
                spend(card, turn)
                make_tokens([(1, model["power"], frozenset(model["subtypes"]), False, model["power"], frozenset(model["kw"]))], turn)
        card, paid = waiting("duty", sources)
        if card is not None and len(creatures) >= 4:
            fodder = min(creatures, key=lambda c: (not c["token"], power_of(c)))
            sources = paid
            spend(card, turn)
            give_up(fodder, turn)
            for c in list(creatures):
                add_counters(c, 1)
        return sources

    initiative = [0, 0]     # [you have it, the next Undercity room]
    riddled = [0]
    vacuumed: list = []

    def undercity(turn: int) -> None:
        """Secret Entrance, Forge, Trap!, Archives, Throne of the Dead Three."""
        room = initiative[1]
        initiative[1] = (room + 1) % 5
        if room == 0:
            land = next((c for c in table.library if c.get("kind") == "land" and "Basic" in (c.get("type_line") or "")), None)
            if land is not None:
                table.library.remove(land)
                table.hand.append(land)
        elif room == 1:
            if creatures:
                add_counters(max(creatures, key=power_of), 2)
        elif room == 2:
            deal_one(5)
        elif room == 3:
            table.draw(1)
        else:
            seen = table.library[:10]
            found = max((c for c in seen if c.get("creature") and c.get("profile")), key=lambda c: c.get("mv", 0), default=None)
            if found is not None:
                table.library.remove(found)
                deal_each(resolve(found, turn))
                if permanents and permanents[-1]["card"] is found:
                    add_counters(permanents[-1]["creature"], 3)
            rng.shuffle(table.library)

    def fourth_upkeep(turn: int) -> None:
        if initiative[0]:
            undercity(turn)
        for _ in hive("gingerbrutes"):
            if monarch:
                make_tokens([((len(standing()) or 3) + 1, 1, frozenset({"Food", "Golem", "Artifact"}), False, 1, frozenset({"haste"}))], turn)
        for _ in hive("gloin"):
            fresh_red[0] += 2
        for _ in hive("gutsplitter"):
            nonlocal_lost(3)
        for perm in hive("riddles"):  # one spell from each opponent a turn cycle, half of them the chosen quality
            modes = perm["profile"]["hive"]["riddles"]
            step = perm.get("riddle", 0)
            perm["riddle"] = step + 1
            mode = modes[step] if step < len(modes) else None
            if mode == "drain":
                deal_each(2)
                gain_life(2)
            elif mode == "draw":
                table.draw(1)
            elif mode == "counter":
                add_counters(perm["creature"], 1)
        if hive("future_sight") and table.library and table.library[0].get("kind") == "land" and not any(c.get("kind") == "land" for c in table.hand):
            table.hand.append(table.library.pop(0))

    def fourth_attack(turn: int, attackers: list, sources: list) -> list:
        for perm in hive("galion"):
            lead = perm["creature"]
            if any(c is lead for c in attackers):
                friend = min((c for c in attackers if c is not lead), key=power_of, default=None)
                if friend is not None and power_of(lead) > power_of(friend):
                    friend["temp"] = friend.get("temp", 0) + power_of(lead) - power_of(friend)
        for perm in hive("javelineer"):
            if their_creatures(turn) and any(c is perm["creature"] for c in attackers):
                perm["creature"]["temp"] = perm["creature"].get("temp", 0) + 1  # its blocker is one smaller
        for perm in hive("gilgamesh"):
            if any(c is perm["creature"] for c in attackers) or perm["drew_at"][0] == turn:
                seen = table.library[:6]
                del table.library[:len(seen)]
                for card in seen:
                    if "Equipment" in (card.get("type_line") or "") and card.get("profile"):
                        deal_each(resolve(card, turn))
                        if equipment and perm["creature"] is not None:
                            attach(equipment[-1], perm["creature"], turn)
                    else:
                        table.library.append(card)
        for perm in hive("revenant"):
            if any(c is perm["creature"] for c in attackers):
                discard(1)
                table.draw(max(1, tossed_count[0]))
        for perm in hive("reaper"):
            if any(c is perm["creature"] for c in attackers):
                card = best_in_yard(lambda c: c.get("creature") and c.get("profile") and c.get("mv", 0) >= 3)
                if card is not None and (paid := _pay(sources, {"B": 1}, 4)) is not None:
                    sources = paid
                    return_to_play(card, turn)
                    if permanents and permanents[-1]["card"] is card and permanents[-1]["creature"] is not None:
                        body = permanents[-1]["creature"]
                        body["ready"], body["swung"], body["finality"] = turn, turn, True
                        attackers.append(body)
        for perm in hive("ochu"):
            grows = sum(1 for c in yard if not _types_of(c) & {"instant", "sorcery"})
            if grows >= 3 and any(c is perm["creature"] for c in attackers) and (paid := _pay(sources, {}, 8)) is not None:
                sources = paid
                perm["creature"]["temp"] = perm["creature"].get("temp", 0) + grows
        for perm in hive("gwenom"):
            if any(c is perm["creature"] for c in attackers):
                while table.library and table.library[0].get("kind") != "land" and life_paid_up[0] + table.library[0].get("mv", 0) <= 20:
                    card = table.library.pop(0)
                    life_paid_up[0] += card.get("mv", 0)
                    nonlocal_lost(card.get("mv", 0))
                    free_cast(card, turn)
        if attackers:
            card, paid = waiting("fractal", sources)
            if card is not None and len(paid) >= 3:
                small = min(attackers, key=power_of)
                if len(paid) + 1 > power_of(small):
                    sources = []
                    spend(card, turn)
                    small["temp"] = small.get("temp", 0) + len(paid) + 1 - power_of(small)
        return sources

    def fourth_moves(turn: int, sources: list) -> list:
        for perm in hive("wanderer"):
            if len(table.hand) <= 2 and perm in permanents and (paid := _pay(sources, {}, 6)) is not None:
                sources = paid
                permanents.remove(perm)
                creatures[:] = [c for c in creatures if c is not perm["creature"]]
                table.library.append(perm["card"])
                rng.shuffle(table.library)
                table.draw(3)
        for card in [c for c in table.hand if c.get("suspend_n")]:
            wait = card["suspend_n"]
            if card in table.hand and pay_for(card, sources) is None and (paid := _pay(sources, wait["pips"], wait["mana"])) is not None:
                sources = paid
                table.hand.remove(card)
                suspended.append([card, wait["counters"]])
        for card in [c for c in table.hand if c.get("waits") == "from_yard"]:
            discard_this = len(table.hand) > 4  # it can only be cast once it is in the graveyard
            if discard_this:
                table.hand.remove(card)
                yard.append(card)
        for card in [c for c in yard if c.get("waits") == "from_yard"]:
            pips, mv = cost_of(card)
            if card in yard and (paid := _pay(sources, pips, mv)) is not None:
                sources = paid
                return_to_play(card, turn)
        for perm in hive("haakon"):
            for card in [c for c in yard if c.get("creature") and "Knight" in (c.get("type_line") or "")]:
                pips, mv = cost_of(card)
                if card in yard and (paid := _pay(sources, pips, mv)) is not None:
                    sources = paid
                    return_to_play(card, turn)
        for field, entering in (("gallia_back", "counter"), ("chaos_back", "turned"), ("repriser", "finality")):
            for card in [c for c in yard if c.get(field)]:
                price = card[field]
                fodder = next((c for c in yard if c.get("creature") and c is not card), None)
                if field == "gallia_back" and fodder is None or field == "repriser" and burned[0] != turn or card not in yard:
                    continue
                if (paid := _pay(sources, price["pips"], price["mana"])) is not None:
                    sources = paid
                    if field == "gallia_back":
                        yard.remove(fodder)
                    return_to_play(card, turn)
                    if permanents and permanents[-1]["card"] is card and permanents[-1]["creature"] is not None:
                        if entering == "counter":
                            add_counters(permanents[-1]["creature"], 1)
                        elif entering == "turned":
                            transform(permanents[-1])
                        else:
                            permanents[-1]["creature"]["finality"] = True
        for card in [c for c in yard if c.get("gollum_back")]:
            fodder = next((c for c in creatures if c["token"]), None)
            if fodder is not None and card in yard and (paid := _pay(sources, card["gollum_back"]["pips"], card["gollum_back"]["mana"])) is not None:
                sources = paid
                give_up(fodder, turn)
                yard.remove(card)
                table.hand.append(card)
        for card in [c for c in yard if c.get("convoke_back")]:
            idle = [c for c in creatures if c["ready"] > turn and c.get("tapped") != turn]
            if len(idle) >= 3 and card in yard:
                for c in idle[:3]:
                    c["tapped"] = turn
                yard.remove(card)
                deal_each(resolve({**card, "is_token": True}, turn))
        for card in [c for c in yard if c.get("glimpse")]:
            if any("Giant" in c["subtypes"] for c in creatures) and card in yard and (paid := _pay(sources, {"U": 1}, 1)) is not None:
                sources = paid
                yard.remove(card)
                free_cast({**card, "is_token": True}, turn)
        for perm in hive("vacuum"):
            if perm.get("sucked") != turn:
                found = max((c for c in yard if c.get("creature") and c.get("profile")), key=lambda c: c.get("mv", 0), default=None)
                if found is not None:
                    perm["sucked"] = turn
                    yard.remove(found)
                    vacuumed.append(found)
        for perm in hive("vacuum_back"):
            if len(vacuumed) >= 3 and perm in permanents and (paid := _pay(sources, {}, 6)) is not None:
                sources = paid
                give_up_permanent(perm, turn)
                for card in vacuumed[:]:
                    vacuumed.remove(card)
                    deal_each(resolve(card, turn))
                    if permanents and permanents[-1]["card"] is card and permanents[-1]["creature"] is not None:
                        body = permanents[-1]["creature"]
                        body["base"], body["kw"] = (1, 1), frozenset(body["kw"]) | {"flying"}
        for perm in hive("future_sight"):
            while table.library and table.library[0].get("kind") != "land" and (paid := pay_for(table.library[0], sources)) is not None:
                sources = paid
                free_cast(table.library.pop(0), turn)
        for perm in hive("goblin_town"):
            target = next((c for c in creatures if set(c["subtypes"]) & {"Goblin", "Orc"}), None)
            if target is not None and sum(1 for e in table.battlefield if e["land"]) >= 6 and (paid := _pay(sources, {"B": 1, "R": 1}, 4)) is not None:
                sources = paid
                add_counters(target, 2)
                hive_land_gone(perm, turn)
        for perm in hive("starnheim"):
            fodder = next((c for c in creatures if c["token"] and power_of(c) <= 2), None)
            if fodder is not None and (paid := _pay(sources, {"W": 2, "B": 1}, 3)) is not None:
                sources = paid
                give_up(fodder, turn)
                make_tokens([(1, 4, frozenset({"Angel", "Warrior"}), False, 4, frozenset({"flying", "vigilance"}))], turn)
                hive_land_gone(perm, turn)
        for perm in hive("chair"):
            body = perm["creature"]
            spider = next((c for c in creatures if "Spider" in c["subtypes"]), None)
            if body is not None and spider is not None and body["ready"] <= turn and (paid := _pay(sources, {"G": 1}, 3)) is not None:
                sources, body["tapped"] = paid, turn
                add_counters(spider, 1)
        for car in vehicles:
            if car["card"].get("name") == "Grond, the Gatebreaker" and any("Army" in c["subtypes"] for c in creatures):
                car["vehicle"] = 0
        card, paid = waiting("get_out", sources)
        if card is not None:
            again = sorted((p for p in permanents if not p["commander"] and not p["card"].get("is_token") and p["profile"]["etb_special"]), key=lambda p: castable_value(p["card"]), reverse=True)[:2]
            if len(again) == 2:
                sources = paid
                spend(card, turn)
                for gone in again:
                    permanents.remove(gone)
                    creatures[:] = [c for c in creatures if c is not gone["creature"]]
                    table.hand.append(gone["card"])
        return sources

    def hive_land_gone(perm: dict, turn: int) -> None:
        if perm in permanents:
            permanents.remove(perm)
        entry = next((e for e in table.battlefield if e["land"] and e.get("card") is perm["card"]), None)
        if entry is not None:
            give_up_land(entry, turn)

    def fourth_end(turn: int, sources: list) -> list:
        for perm in hive("glimmer"):
            body = perm["creature"]
            if body is not None and body.get("swung") == turn:
                if any("Glimmer" in c["subtypes"] for c in creatures):
                    table.draw(1)
                else:
                    make_tokens([(1, 1, frozenset({"Glimmer"}), False, 1, frozenset())], turn)
        for c in [c for c in creatures if c.get("decayed") and c.get("swung") == turn]:
            give_up(c, turn)
        card, paid = waiting("germinate", sources)
        if card is not None and gained >= 2:
            sources = paid
            spend(card, turn)
            make_tokens([(min(gained, 20), 2, frozenset({"Wizard", "Soldier"}), False, 2, frozenset())], turn)
        return sources

    def has_story() -> bool:
        if not story[0]:
            worth = sum(1 for p in permanents if any(w in (p["card"].get("type_line") or "") for w in ("Artifact", "Legendary", "Saga")))
            worth += junk_artifacts + sum(1 for e in table.battlefield if e.get("artifact") or e.get("treasure"))
            story[0] = worth >= 3
        return story[0]

    def gates() -> int:
        return sum(1 for e in table.battlefield if e["land"] and "gate" in e.get("types", ()))

    def batch_enters(c: dict) -> None:
        third_enters(c)
        for perm in hive("crossbones"):
            if "Villain" in c["subtypes"] and perm["creature"] is not None and perm["creature"] is not c and perm.get("crossed") != turn_now:
                perm["crossed"] = turn_now
                add_counters(perm["creature"], 1)
                deal_each(2)
        if not c["token"]:
            for perm in hive("arni"):
                if perm["creature"] is not None and perm["creature"] is not c:
                    perm["creature"]["tapped"] = 0
                    perm.pop("used_at", None)
            if hive("ashaya"):
                land_entered(turn_now)
        if "Demon" in c["subtypes"] and hive("demon_lord"):
            wake(c, turn_now)
        for perm in hive("balin"):
            if "Dwarf" in c["subtypes"] or perm["creature"] is c:
                held = len(table.hand)
                if held and (has_story() or held <= 2):
                    discard(held)
                    table.draw(held)
                    if has_story():
                        deal_each(held)

    def amass(n: int, kind: str, turn: int) -> None:
        apply_counters({"self": 0, "each": None, "target": 0, "proliferate": 0, "amass": (n, kind)}, turn, None)

    def batch_upkeep(turn: int) -> None:
        at_upkeep["damage"], at_upkeep["lost"] = damage, lost
        for perm in list(permanents):
            if perm.pop("turning", False) and perm["profile"]["back"]:
                transform(perm)
        for perm in hive("slumber"):
            body = perm["creature"]
            if body is not None and perm.get("slept") and not has_story():
                body["ready"] = turn + 1

    def batch_attack(turn: int, attackers: list, sources: list) -> list:
        for perm in hive("starscourge"):
            card = best_in_yard(lambda c: c.get("creature") and c.get("profile"))
            if card is not None:
                yard.remove(card)
                kinds = frozenset(card["profile"]["subtypes"]) | {"Demon"}
                deal_each(resolve({**card, "is_token": True, "profile": {**card["profile"], "power": 5, "toughness": 5, "subtypes": kinds}}, turn))
                made = permanents[-1]["creature"] if permanents and permanents[-1]["card"].get("name") == card.get("name") else None
                if made is not None and hive("demon_lord"):
                    made["ready"] = made["swung"] = turn
                    attackers.append(made)
        for perm in hive("slumber"):
            if any(c is perm["creature"] for c in attackers):
                perm["slept"] = True
        if not attackers:
            return sources
        card, paid = waiting("barrage", sources)
        if card is not None:  # a bite: bigger when another instant or sorcery went first
            more = int(instants_turn[0] > 0)
            biter = max(attackers, key=power_of)
            if their_creatures(turn) and power_of(biter) + more >= _blockers_at(turn)[2]:
                sources = paid
                spend(card, turn)
                biter["temp"] = biter.get("temp", 0) + more
                clear_the_way(turn, 1)
        card, paid = waiting("beastie", sources)
        if card is not None:
            if len({w for c in yard for w in (c.get("type_line") or "").split("//")[0].split("\u2014")[0].split() if w not in ("Legendary", "Basic", "Snow")}) >= 4:
                sources = paid
                spend(card, turn)
                add_counters(max(attackers, key=power_of), 2)
                if their_creatures(turn):
                    clear_the_way(turn, 1)
            elif their_creatures(turn) and max(power_of(c) for c in attackers) >= _blockers_at(turn)[2]:
                sources = paid
                spend(card, turn)
                clear_the_way(turn, 1)
        if len(attackers) == 1 and hive("alone_edge"):
            attackers[0]["menaced"] = attackers[0]["first"] = turn
        for perm in hive("zemo"):
            if any(c is perm["creature"] for c in attackers) and sum((c.get("devo") or {}).get("B", 0) for c in yard) >= 15:
                black = [c for c in yard if (c.get("devo") or {}).get("B", 0)]
                picks = sorted((c for c in black if c.get("kind") != "land"), key=lambda c: -c.get("mv", 0))[:3]
                for c in black:
                    yard.remove(c)
                for c in picks:
                    free_cast({**c, "is_token": True}, turn)
        for perm in hive("pony"):
            tough = max((c for c in attackers if toughness_of(c) > power_of(c)), key=lambda c: toughness_of(c) - power_of(c), default=None)
            if tough is not None and junk_artifacts:
                gain = toughness_of(tough) - power_of(tough)
                take_food()
                tough["temp"] = tough.get("temp", 0) + gain
        for item in equipment:
            wearer = item["on"]
            if wearer is None or not any(c is wearer for c in attackers):
                continue
            if item.get("microsizer"):
                small = max((c for c in attackers if power_of(c) <= 2), key=power_of, default=None)
                if small is not None:
                    small["slips"] = turn
            if item.get("cudgels"):
                times = 0
                while times < 8 and (paid := _pay(sources, {}, 2)) is not None:
                    sources, times = paid, times + 1
                wearer["temp"] = wearer.get("temp", 0) + times * (times + 1) // 2
        for c in attackers:
            if c.get("born_to"):
                c["temp"] = c.get("temp", 0) + len(creatures) + len(vehicles)
        return sources

    def batch_hits(turn: int, c: dict) -> None:
        if hive("arana") and modified(c):
            arana_hits[0] += len(hive("arana"))
        perm = next((p for p in permanents if p["creature"] is c), None)
        if perm is not None:
            if "Legendary" in (perm["card"].get("type_line") or ""):
                legend_hit[0] = turn
            if perm["profile"]["hive"].get("spy"):
                add_counters(c, 1)

    def batch_moves(turn: int, sources: list) -> list:
        for body, card in list(morphs):
            if not any(body is c for c in creatures):
                morphs.remove((body, card))
            elif (paid := _pay(sources, card["morph"]["pips"], card["morph"]["mana"])) is not None:
                sources = paid
                morphs.remove((body, card))
                creatures[:] = [c for c in creatures if c is not body]
                deal_each(resolve(card, turn))
                if permanents and permanents[-1]["card"] is card and permanents[-1]["creature"] is not None:
                    permanents[-1]["creature"]["ready"] = body["ready"]
                if card.get("faceup_tap") and their_creatures(turn):
                    clear_the_way(turn, 1)
                if card.get("faceup_dogs"):
                    make_tokens([(2, 1, frozenset({"Dog"}), False, 1, frozenset())], turn)
                if card.get("faceup_attach") and equipment and creatures:
                    attach(equipment[-1], gear_carrier(turn), turn)
                for perm in hive("inspector"):
                    add_counters(perm["creature"], 1)
        for card in [c for c in table.hand if c.get("morph")]:
            if pay_for(card, sources) is None and (paid := _pay(sources, {}, 3)) is not None:
                sources = paid
                table.hand.remove(card)
                morphs.append((new_creature(2, set(), False, turn + 1, token=False), card))
                for perm in hive("inspector"):
                    add_counters(perm["creature"], 1)
        for card in [c for c in table.hand if c.get("emerge")]:
            if card not in table.hand or pay_for(card, sources) is not None:
                continue
            for victim in sorted((p for p in permanents if p["creature"] is not None and not p["commander"] and p["card"].get("mv", 0) >= 2), key=lambda p: -p["card"]["mv"]):
                price = max(sum(card["emerge"]["pips"].values()), card["emerge"]["mana"] - victim["card"]["mv"])
                if (paid := _pay(sources, card["emerge"]["pips"], price)) is not None:
                    sources = paid
                    give_up_permanent(victim, turn)
                    table.hand.remove(card)
                    free_cast(card, turn)
                    break
        for card in [c for c in table.hand if c.get("land_back")]:
            land = next((c for c in yard if c.get("kind") == "land"), None)
            if land is not None and len(sources) < card.get("mv", 0) - 1 and (paid := _pay(sources, card["land_back"]["pips"], card["land_back"]["mana"])) is not None:
                sources = paid
                table.hand.remove(card)
                yard.append(card)
                yard.remove(land)
                table.battlefield.append(table.land_entry(land, turn, True))
                land_arrived(land, turn)
                land_entered(turn)
        for card in [c for c in table.hand if c.get("pilots")]:
            if not creatures and (paid := _pay(sources, card["pilots"]["pips"], card["pilots"]["mana"])) is not None:
                sources = paid
                table.hand.remove(card)
                yard.append(card)
                make_tokens([(2, 1, frozenset({"Pilot"}), False, 1, frozenset())], turn)
        for card in [c for c in yard if c.get("renew")]:
            renew = card["renew"]
            target = max((c for c in creatures if renew["counters"] or not renew["kw"] <= keywords_of(c)), key=power_of, default=None)
            if target is not None and card in yard and (paid := _pay(sources, renew["pips"], renew["mana"])) is not None:
                sources = paid
                yard.remove(card)
                if renew["counters"]:
                    add_counters(target, renew["counters"])
                target["kw"] = frozenset(target["kw"]) | renew["kw"]
        if winged[0] is not None:
            wearer, grants = winged[0]
            quick = max((c for c in creatures if c["born"] == turn and c["ready"] <= turn and power_of(c) > power_of(wearer)), key=power_of, default=None)
            if quick is not None and (paid := _pay(sources, {}, 1)) is not None:
                sources, winged[0] = paid, (quick, grants)
                quick["kw"] = frozenset(quick["kw"]) | grants
        for perm in hive("beorn"):
            if not perm.get("bear") and (paid := _pay(sources, {"G": 2}, 7)) is not None:
                sources, perm["bear"] = paid, True
                new_creature(0, {"Bear"}, False, turn, token=False)["cda"] = "lands"
        for perm in hive("broodspin"):
            kinds = {w for c in yard for w in (c.get("type_line") or "").split("//")[0].split("\u2014")[0].split() if w not in ("Legendary", "Basic", "Snow")}
            if len(kinds) >= 4 and perm in permanents and (paid := _pay(sources, {"B": 1, "G": 1}, 6)) is not None:
                sources = paid
                give_up_permanent(perm, turn)
                make_tokens([(len(kinds), 1, frozenset({"Insect"}), False, 1, frozenset({"flying"}))], turn)
        return sources

    def batch_end(turn: int, sources: list) -> list:
        for perm in hive("survival_fly"):
            body = perm["creature"]
            if body is not None and body.get("swung") == turn:
                body["kw"] = frozenset(body["kw"]) | {"flying"}
        while arana_hits[0]:
            arana_hits[0] -= 1
            sources = exile_to_play(turn, sources)
        for card in [c for c in yard if c.get("mayhem") and c.get("tossed_on") == turn]:
            if card in yard and (paid := _pay(sources, card["mayhem"]["pips"], card["mayhem"]["mana"])) is not None:
                sources = paid
                yard.remove(card)
                free_cast(card, turn)
        for item in [i for i in equipment if i.get("torch")]:
            holder = item["on"]
            if holder is not None and holder["ready"] <= turn and holder.get("swung") != turn and holder.get("tapped") != turn:
                holder["tapped"] = turn
                deal_one(2)
                equipment.remove(item)
                yard.append(item["card"])
        if legend_hit[0] == turn and len(table.hand) <= 2:
            entry = next((e for e in table.battlefield if e.get("blitz")), None)
            if entry is not None:
                table.battlefield.remove(entry)
                gave_up(turn)
                table.draw(2)
        for perm in hive("bullseye"):
            body = perm["creature"]
            spare = junk_artifacts or sum(1 for c in table.hand if c.get("kind") != "land") >= 4
            if body is not None and body["ready"] <= turn and body.get("swung") != turn and spare and (paid := _pay(sources, {}, 3)) is not None:
                sources, body["tapped"] = paid, turn
                take_food() if junk_artifacts else discard(1)
                deal_one(2)
        for perm in hive("barad"):
            x = (len(sources) - 1) // 2
            if deaths_turn and x >= 1 and (paid := _pay(sources, {"B": 1}, 2 * x + 1)) is not None:
                sources = paid
                amass(x, "Orc", turn)
        for perm in hive("fractal_x"):
            body = perm["creature"]
            x = len(sources)
            if body is not None and body["ready"] <= turn and body.get("swung") != turn and x >= 2 and (paid := _pay(sources, {}, x)) is not None:
                sources, body["tapped"] = paid, turn
                make_tokens([(1, 0, frozenset({"Fractal"}), False, 0, frozenset())], turn)
                add_counters(creatures[-1], x)
        for perm in hive("ascension"):
            if damage - at_upkeep["damage"] >= 2:
                quests[0] += 1
        fresh, quests[1] = foe_yard[0] - quests[1], foe_yard[0]
        if hive("ascension_drain") and quests[0] >= 3 and fresh > 0:
            deal_one(2 * fresh)
            gain_life(2 * fresh)
        return sources

    def turtle_left(perm: dict) -> None:
        """A creature of yours left the battlefield."""
        mine = perm["profile"]["hive"]
        third_leaves(perm, turn)
        if mine.get("colossus"):
            spare = max(0, sum(1 for c in table.hand if c.get("kind") == "land") - 1)
            discard(spare)
            table.draw(spare + 1)
        for card in perm["creature"].get("destinies", ()):
            aura = next((p for p in permanents if p["card"] is card), None)
            if aura is not None:
                permanents.remove(aura)
                table.hand.append(card)
        if "Angel" not in perm["creature"]["subtypes"]:
            for other in hive("avacyn_falls"):
                other["turning"] = True
        if mine.get("mouser") and perm["creature"]["counters"]:
            make_tokens([(perm["creature"]["counters"], 1, frozenset({"Artifact", "Robot"}), False, 1, frozenset())], turn_now)
        if not perm["card"].get("is_token"):
            fallen.append((turn_now, perm["card"], perm["creature"]))
            for _ in range(len(hive("ratking")) + int(bool(mine.get("ratking")))):
                make_tokens([(1, 1, frozenset({"Rat"}), False, 1, frozenset())], turn_now)
            for _ in range(len(hive("splinter")) + int(bool(mine.get("splinter")))):
                mutagen(turn_now)
            for other in hive("tokka"):
                if other.get("tokka_at") != turn_now:
                    other["tokka_at"] = turn_now
                    add_counters(other["creature"], 1)
                    treasures(turn_now, 1)

    def their_creatures(turn: int) -> int:
        return sum(_blockers_at(turn)[:2]) if BLOCKS else 0

    def clear_the_way(turn: int, n: int) -> None:
        no_block[:] = [turn, no_block[1] + n if no_block[0] == turn else n]

    def waiting(kind: str, sources: list, extra: int = 0):
        """A spell held for its moment: (card, the sources left) when it can be paid now."""
        card = next((c for c in table.hand if c.get("waits") == kind), None)
        if card is None:
            return None, sources
        pips, mv = cost_of(card)
        paid = _pay(sources, pips, max(0, mv + extra))
        return (card, paid) if paid is not None else (None, sources)

    def spend(card: dict, turn: int) -> None:
        nonlocal cast_count
        table.hand.remove(card)
        cast_count += 1
        on_spell_cast(card, turn)
        yard.append(card)

    def turtle_attack(turn: int, attackers: list, sources: list) -> list:
        for perm in hive("baxter"):
            if any(c is perm["creature"] for c in attackers) or perm["drew_at"][0] == turn:
                for c in attackers:
                    if c["counters"]:
                        c["flies"] = turn
        if not attackers:
            return sources
        for c in list(attackers):
            perm = next((p for p in permanents if p["creature"] is c), None)
            for _ in range(int(bool(perm and perm["profile"]["hive"].get("double_attack"))) + int(bool(c.get("leveled")))):
                add_counters(c, c["counters"])
            if c.get("leveled") and power_of(c) >= 10:
                table.draw(1)
        for perm in hive("shredder_copies"):
            if any(c is perm["creature"] for c in attackers):
                spill(power_of(perm["creature"]) + LIFE // 2)
                made_tokens(2, creature=True)
        for perm in hive("tempestra"):
            body = perm["creature"]
            if body is None or body["ready"] > turn or body.get("tapped") == turn or not (junk_artifacts or mutagens[0] or any(e.get("treasure") for e in table.battlefield)):
                continue
            model = max((p for p in permanents if p["creature"] is not None and p is not perm and power_of(p["creature"]) > power_of(body)), key=lambda p: power_of(p["creature"]), default=None)
            if model is not None and (paid := _pay(sources, {"R": 1}, 3)) is not None:
                sources, body["tapped"] = paid, turn
                attackers[:] = [c for c in attackers if c is not body]
                if junk_artifacts:
                    take_food()
                elif mutagens[0]:
                    mutagens[0] -= 1
                    gave_up(turn, token=True)
                else:
                    table.battlefield.remove(next(e for e in table.battlefield if e.get("treasure")))
                    gave_up(turn, token=True)
                copy_attacker(model["card"], turn, attackers, False)
        for perm in hive("hideout"):
            friend = max((c for c in attackers if c["counters"]), key=power_of, default=None)
            if friend is not None and perm.get("used_at") != turn and (paid := _pay(sources, {}, 2)) is not None:
                sources, perm["used_at"], friend["linked"] = paid, turn, turn
        for perm in hive("lair_slip"):
            sneak = max((c for c in attackers if set(c["subtypes"]) & {"Ninja", "Turtle"} and c.get("slips") != turn), key=power_of, default=None)
            if sneak is not None and their_creatures(turn) and perm.get("used_at") != turn and (paid := _pay(sources, {}, 3)) is not None:
                sources, perm["used_at"], sneak["slips"] = paid, turn, turn
        if attackers:
            small = min(attackers, key=power_of)
            if power_of(small) < 4:
                card, sources = waiting("jump", sources)
                if card is not None:
                    spend(card, turn)
                    small["kw"] = frozenset(small["kw"]) | {"flying"}
                    if "base_was" not in small:
                        small["base_was"], small["base"] = small.get("base"), (5, 5)
        if attackers and their_creatures(turn):
            size = _blockers_at(turn)[2]
            card, sources = waiting("shellshock", sources, max(0, size))
            if card is not None:
                spend(card, turn)
                clear_the_way(turn, 1)
                mutagen(turn, len(standing()) or 3)
            if max(power_of(c) for c in attackers) >= size:
                card, sources = waiting("combo", sources)
                if card is not None:
                    times = 1
                    while times < their_creatures(turn) and (paid := _pay(sources, {}, 2)) is not None:
                        sources, times = paid, times + 1
                    spend(card, turn)
                    clear_the_way(turn, times)
        return sources

    def turtle_hits(turn: int, c: dict) -> None:
        if hive("half_shell") and set(c["subtypes"]) & {"Mutant", "Ninja", "Turtle"}:
            shell.append(c)
        perm = next((p for p in permanents if p["creature"] is c), None)
        if perm is not None and perm["profile"]["hive"].get("bebop"):
            held = c["counters"]
            if 0 < held and lost + held < 30:
                table.draw(held)
                nonlocal_lost(held)
        if perm is not None and perm["profile"]["hive"].get("rodney"):
            mutagen(turn)
        for other in hive("mole"):
            if other.get("vehicle") is c or other["creature"] is c:
                seen = table.library[:4]
                mill(4)
                found = max((x for x in seen if x.get("permanent") and (x.get("profile") or x.get("kind") == "land") and any(x is y for y in yard)), key=lambda x: x.get("mv", 0), default=None)
                if found is not None and found.get("profile"):
                    return_to_play(found, turn)
        for item in equipment:
            if item.get("chopper") and item["on"] is c and c["token"] and (power_of(c) >= 3 or len(table.hand) <= 2):
                table.draw(power_of(c))
                give_up(c, turn)
                break

    def turtle_moves(turn: int, sources: list) -> list:
        nonlocal junk_artifacts
        while junk_artifacts and hive("pizza_mana"):  # the Foods already out
            junk_artifacts -= 1
            food_mana(turn + 1)
        for card in [c for c in yard if hive_of(c).get("vigor_back")]:
            yard.remove(card)
            table.library.insert(rng.randrange(len(table.library) + 1), card)
        while mutagens[0] and creatures and (paid := _pay(sources, {}, 1)) is not None:
            sources = paid
            mutagens[0] -= 1
            gave_up(turn, token=True)
            add_counters(max(creatures, key=lambda c: (c["ready"] <= turn, power_of(c))), 1)
        for perm in hive("arcade"):
            best = max(creatures, key=lambda c: c["counters"], default=None)
            spare = min((c for c in creatures if c["token"] and c is not best and power_of(c) <= 1), key=power_of, default=None)
            if best is not None and best["counters"] >= 3 and perm.get("used_at") != turn and (spare is not None or junk_artifacts) and (paid := _pay(sources, {}, 2)) is not None:
                sources, perm["used_at"] = paid, turn
                if spare is not None:
                    give_up(spare, turn)
                else:
                    take_food()
                add_counters(best, best["counters"])
        for perm in hive("everything_pizza"):
            if perm in permanents and (paid := _pay(sources, {c: 1 for c in "WUBRG"}, 7)) is not None:
                sources = paid
                give_up_permanent(perm, turn)
                gain_life(3)
                table.draw(1)
                deal_one(3)
                if creatures:
                    add_counters(max(creatures, key=power_of), 3)
        for perm in hive("big_apple"):
            if perm.get("used_at") != turn and perm.get("entry") in table.battlefield and (paid := _pay(sources, {}, 6)) is not None:
                sources, perm["used_at"] = paid, turn
                make_tokens([(len(standing()) or 3, 1, frozenset({"Rat"}), False, 1, frozenset())], turn)
        card = next((c for c in table.hand if c.get("waits") == "new_hero"), None)
        if card is not None:
            x = len(sources) - cost_of(card)[1]
            if x >= 3 and (paid := _pay(sources, cost_of(card)[0], cost_of(card)[1] + x)) is not None:
                sources = paid
                spend(card, turn)
                table.draw(x)
                model = max((p for p in permanents if p["creature"] is not None and p["card"].get("mv", 0) <= x), key=lambda p: power_of(p["creature"]), default=None)
                if model is not None:
                    deal_each(resolve({**model["card"], "is_token": True, "type_line": (model["card"].get("type_line") or "").replace("Legendary ", "")}, turn))
                    made_tokens(1, creature=True)
        if their_creatures(turn) and len(creatures) >= 2 and all(c["counters"] for c in creatures):
            card, sources = waiting("wave", sources)
            if card is not None:
                spend(card, turn)
                clear_the_way(turn, 99)
        return sources

    def turtle_end(turn: int, sources: list, attacked: list) -> list:
        for c, size in vigor_grown:
            add_counters(c, size)
        vigor_grown.clear()
        if shell:
            for c in {id(c): c for c in shell}.values():
                add_counters(c, 1)
            table.draw(len(hive("half_shell")))
            shell.clear()
        for when, card, body in fallen:
            if when == turn and body is not None and body.get("recall") == turn and any(card is x for x in yard):
                yard.remove(card)
                table.hand.append(card)
        back = [card for when, card, _ in fallen if when == turn and any(card is x for x in yard) and card.get("profile")]
        if len(back) >= 2:
            card, sources = waiting("continue", sources)
            if card is not None:
                spend(card, turn)
                for found in sorted(back, key=lambda c: -c.get("mv", 0))[:4]:
                    return_to_play(found, turn)
        fallen.clear()
        living = [c for c in attacked if any(c is x for x in creatures)]
        if living:
            card, sources = waiting("special_move", sources)
            if card is not None:
                spend(card, turn)
                best = max(living, key=power_of)
                add_counters(best, 2)
                toss = max((c for c in creatures if c["token"] and c is not best), key=power_of, default=None)
                if toss is not None and power_of(toss) >= 1:
                    deal_one(power_of(toss))
                    give_up(toss, turn)
        if attacked:  # one opponent attacked: {1} cheaper
            card, sources = waiting("goad", sources, -1)
            if card is not None:
                spend(card, turn)
                no_block[:] = [turn + 1, 99]
        for _ in hive("pizza_food"):
            food(turn)
        if hive("high_score") and creatures and max(power_of(c) for c in creatures) >= (_blockers_at(turn)[2] if BLOCKS else 0):
            table.draw(len(hive("high_score")))
        for _ in hive("ratking_draw"):
            for _ in range(4):
                spare = min((c for c in creatures if c["token"] and power_of(c) <= 1), key=power_of, default=None)
                if (spare is None and not junk_artifacts) or (paid := _pay(sources, {}, 2)) is None:
                    break
                sources = paid
                if spare is not None:
                    give_up(spare, turn)
                else:
                    take_food()
                table.draw(1)
        return sources

    shuffled_back: list = []      # spells that go back into the library instead of the graveyard
    cast_and_exiled: set = set()  # spells that exile themselves: no second cast from the graveyard

    def necro_return(turn: int, fits=lambda c: c.get("creature")) -> bool:
        card = best_in_yard(fits)
        if card is None:
            return False
        return_to_play(card, turn)
        return True

    def artifact_left(card: dict) -> None:
        """An artifact of yours went from the battlefield to the graveyard or exile."""
        if "Artifact" in (card.get("type_line") or "") or card.get("is_token"):
            for _ in hive("vault_disciple"):
                deal_one(1)
        if "Artifact" in (card.get("type_line") or "") or card.get("is_token"):
            for perm in hive("absorb"):
                if perm["creature"] is not None:
                    add_counters(perm["creature"], 2)
        if card.get("is_token") or "Artifact" not in (card.get("type_line") or "") and not hive("all_artifact"):
            return
        for _ in hive("psycho"):
            deal_one(1)
            gain_life(1)

    def necron_attack(turn: int, attackers: list, sources: list) -> list:
        for perm in hive("strategist"):
            friend = max((c for c in attackers if "Artifact" in c["subtypes"] and c is not perm["creature"]), key=power_of, default=None)
            if friend is not None:
                friend["temp"], friend["menaced"] = friend.get("temp", 0) + 2, turn
        if not attackers:
            return sources
        if hive("stalker") and hive("stalker_pick"):
            for c in attackers:
                c["menaced"] = turn
        for item in equipment:
            wearer = item["on"]
            if item.get("plating") and wearer is not None and any(c is wearer for c in attackers):
                wearer["temp"] = wearer.get("temp", 0) + artifact_count() - item["bonus"]
        in_attack = lambda body: body is not None and any(c is body for c in attackers)
        for perm in hive("anrakyr"):
            if not in_attack(perm["creature"]):
                continue
            options = [c for c in [*table.hand, *yard] if "Artifact" in (c.get("type_line") or "") and c.get("kind") != "land" and 0 < c.get("mv", 0) <= 30 - lost]
            if options:
                pick = max(options, key=lambda c: c.get("mv", 0))
                (table.hand if any(c is pick for c in table.hand) else yard).remove(pick)
                nonlocal_lost(pick.get("mv", 0))
                free_cast(pick, turn)
        for perm in hive("monolith"):
            if in_attack(perm.get("vehicle") or perm["creature"]):
                before = len(yard)
                mill(3)
                made = sum(1 for c in yard[before:] if c.get("creature"))
                if made:
                    make_tokens([(made, 2, frozenset({"Artifact", "Necron", "Warrior"}), False, 2, frozenset())], turn)
        for perm in hive("ghost_ark"):
            if in_attack(perm.get("vehicle")):
                for card in sorted((c for c in yard if c.get("creature") and "Artifact" in (c.get("type_line") or "") and c.get("profile")), key=lambda c: -c.get("mv", 0)):
                    if card in yard and (paid := _pay(sources, {}, 3)) is not None:
                        sources = paid
                        yard.remove(card)
                        deal_each(resolve({**card, "profile": {**card["profile"], "haste": True, "fleeting": "dies"}}, turn))
                        if permanents and permanents[-1]["card"].get("name") == card.get("name") and permanents[-1]["creature"] is not None:
                            permanents[-1]["creature"]["ready"] = turn
        return sources

    def necron_hits(turn: int, c: dict, perm: dict) -> None:
        mine = perm["profile"]["hive"]
        if mine.get("tomb_blade") and BLOCKS:  # they have as many creatures as would block
            held = sum(_blockers_at(turn)[:2])
            if held <= 3:
                deal_one(held)
        if mine.get("wraith") and sum(1 for p in table.battlefield if p["land"]) < 6 and perm in permanents:
            basics = [x for x in table.library if x.get("kind") == "land" and x.get("basic")][:2]
            if basics:
                give_up_permanent(perm, turn)
                for land in basics:
                    table.library.remove(land)
                    table.battlefield.append(table.land_entry(land, turn, True))
                    land_arrived(land, turn)
                    land_entered(turn)

    def necron_moves(turn: int, sources: list) -> list:
        for perm in hive("lychguard"):
            legends = [c for c in yard if c.get("creature") and "Legendary" in (c.get("type_line") or "")]
            if len(legends) >= 2 and perm in permanents and (paid := _pay(sources, {"B": 1}, 4)) is not None:
                sources = paid
                give_up_permanent(perm, turn)
                for card in legends:
                    yard.remove(card)
                    table.hand.append(card)
        for card in [c for c in yard if hive_of(c).get("dread_back")]:
            spare = sorted((c for c in creatures if c["token"] and power_of(c) <= 2), key=power_of)
            if len(spare) >= 3 and best_in_yard(lambda c: c.get("creature") and c.get("mv", 0) >= 4) is not None:
                yard.remove(card)
                for c in spare[:3]:
                    give_up(c, turn)
                necro_return(turn)
        if shuffled_back:  # Beacon of Unrest
            for card in [c for c in yard if c.get("name") in shuffled_back]:
                yard.remove(card)
                table.library.insert(rng.randrange(len(table.library) + 1), card)
            shuffled_back.clear()
        for card in [c for c in yard if hive_of(c).get("recast_yard") and c.get("profile") and id(c) not in cast_and_exiled]:
            per = card["profile"]["x_use"]["per"] if card["profile"]["x_use"] else 0
            x = len(sources) - cost_of({**card, "_x": 0})[1] if per else 0
            if (not per or x >= 2) and (paid := pay_for({**card, "_x": max(x, 0)}, sources)) is not None:
                card["_x"] = max(x, 0)
                sources = paid
                yard.remove(card)  # it exiles itself
                free_cast(card, turn)
                if card in yard:
                    yard.remove(card)
        for perm in hive("transmute"):
            body = perm["creature"]
            if body is not None and body["ready"] <= turn and body.get("tapped") != turn and (junk_artifacts or clues) and (paid := _pay(sources, {}, 1)) is not None:
                sources, body["tapped"] = paid, turn
                take_food()
                table.draw(1)
        for perm in hive("mill_tap"):
            if perm.get("used_at") != turn and len(table.library) > 12 and (paid := _pay(sources, {}, 3)) is not None:
                sources, perm["used_at"] = paid, turn
                mill(3)
        for item in equipment:  # Cranial Plating moves for {B}{B} when its wearer can't attack
            if item.get("plating") and (item["on"] is None or item["on"]["ready"] > turn):
                carrier = max((c for c in creatures if c["ready"] <= turn), key=power_of, default=None)
                if carrier is not None and (paid := _pay(sources, {"B": 2}, 0)) is not None:
                    sources = paid
                    attach(item, carrier, turn)
        for perm in hive("forge_top"):
            while table.library and table.library[0].get("kind") != "land" and ("Artifact" in (table.library[0].get("type_line") or "") or not table.library[0].get("devo")) and (
                    paid := pay_for(table.library[0], sources)) is not None:
                sources = paid
                free_cast(table.library.pop(0), turn)
        for perm in hive("forge_dig"):
            top = table.library[0] if table.library else None
            if top is not None and perm.get("used_at") != turn and lost < 25 and not (top.get("kind") != "land" and ("Artifact" in (top.get("type_line") or "") or not top.get("devo"))):
                perm["used_at"] = turn
                table.library.pop(0)
                nonlocal_lost(1)
        for perm in hive("fortress"):
            entry = perm.get("entry")
            if entry in table.battlefield and (paid := _pay(sources, {"B": 3}, 5)) is not None and len(table.library) > 8:
                sources = paid
                table.battlefield.remove(entry)
                permanents.remove(perm)
                mill(4)
                necro_return(turn)
        return sources

    def necron_end(turn: int, sources: list) -> list:
        for perm in hive("overlord"):
            body = perm["creature"]
            if body is None or body["ready"] > turn or body.get("tapped") == turn or body.get("swung") == turn:
                continue
            idle = [c for c in creatures if "Artifact" in c["subtypes"] and c is not body and c.get("tapped") != turn and c.get("swung") != turn]
            x = min(len(sources), len(idle) + junk_artifacts)
            if x and (paid := _pay(sources, {}, x)) is not None:
                sources, body["tapped"] = paid, turn
                for c in idle[:x]:
                    c["tapped"] = turn
                deal_one(x)
        return sources

    def is_hero(card: dict) -> bool:
        return "Hero" in (card.get("type_line") or "")

    def best_hero(zone: list) -> dict | None:
        return max((c for c in zone if is_hero(c) and c.get("creature") and c.get("profile")), key=lambda c: c.get("mv", 0), default=None)

    def modified(c: dict) -> bool:
        return bool(c["counters"] or c.get("enchanted") or c.get("cells") or any(item["on"] is c for item in equipment))

    def chosen_here(c: dict) -> bool:
        return popular("creature").capitalize() in c["subtypes"]

    photon_mana = [0]
    mirroring = [0]  # Captain Marvel is copying counters right now

    def hero_enters(c: dict) -> None:
        """What watches a creature come in: Captain America, Kindred Discovery, Metallic Mimic."""
        itself = lambda perm: perm["creature"] is c or (perm["creature"] is None and entering_card[0] is perm["card"])
        for perm in hive("cap_leader"):
            if "Hero" in c["subtypes"] and not itself(perm) and perm["creature"] is not None:
                c["ready"] = min(c["ready"], turn_now)
                add_counters(c, 1)
                add_counters(perm["creature"], 1)
        for _ in hive("discovery"):
            if chosen_here(c):
                table.draw(1)
        for perm in hive("mimic_counter"):
            if not itself(perm) and chosen_here(c):
                add_counters(c, 1)

    def counters_seen(creature: dict) -> None:
        for perm in hive("tenth"):
            if perm["creature"] is creature and creature["counters"] >= 10 and not perm.get("tenth_done"):
                perm["tenth_done"] = True
                table.draw(5)
                gain_life(5)

    def mirror_counters(creature: dict, n: int) -> None:
        if mirroring[0] or "Kree" in creature["subtypes"]:
            return
        mirroring[0] = 1
        for perm in hive("marvel"):
            if perm["creature"] is not None and perm["creature"] is not creature:
                add_counters(perm["creature"], n)
        mirroring[0] = 0

    def quinjet_use(turn: int, modes: tuple) -> None:
        hero = best_hero(table.hand) if "hand" in modes else None
        if hero is not None:
            table.hand.remove(hero)
            deal_each(resolve(hero, turn))
        elif "yard" in modes and (hero := best_hero(yard)) is not None:
            yard.remove(hero)
            table.hand.append(hero)

    def hero_attack(turn: int, attackers: list, sources: list) -> list:
        if not attackers:
            return sources
        in_attack = lambda body: body is not None and any(c is body for c in attackers)
        for _ in hive("fury"):
            top = table.library[:4]
            found = max((c for c in top if is_hero(c)), key=lambda c: c.get("mv", 0), default=None)
            del table.library[:len(top)]
            table.library.extend(c for c in top if c is not found)
            if found is not None:
                table.hand.append(found)
        if len(attackers) == 2 and hive("love"):
            for c in attackers:
                c["first"] = c["loved"] = turn
            table.draw(len(hive("love")))
        for perm in hive("firebird"):
            if in_attack(perm["creature"]):
                for c in attackers:
                    if c is not perm["creature"]:
                        c["temp"] = c.get("temp", 0) + power_of(perm["creature"])
        for perm in hive("iron_wings"):
            if in_attack(perm["creature"]):
                for c in attackers:
                    if c is not perm["creature"] and modified(c):
                        c["flies"] = turn
        for perm in hive("war_machine"):
            if in_attack(perm["creature"]):
                for c in attackers:
                    if modified(c) and not c["ds"]:
                        c["ds"] = c["war_ds"] = True
        for perm in hive("winter"):
            body = perm["creature"]
            if in_attack(body) and (card := best_in_yard(lambda c: c.get("creature") and c.get("mv", 0) <= power_of(body))) is not None:
                return_to_play(card, turn)
                if is_hero(card) and permanents[-1]["card"] is card:
                    add_counters(permanents[-1]["creature"], 1)
        if any(c.get("cmd") for c in attackers):
            for card in [c for c in yard if hive_of(c).get("jocasta_back")]:
                return_to_play(card, turn)
                if permanents[-1]["card"] is card and permanents[-1]["creature"] is not None:
                    body = permanents[-1]["creature"]
                    body["ready"], body["swung"] = turn, turn
                    attackers.append(body)
        for c in attackers:
            if hive("discovery") and chosen_here(c):
                table.draw(len(hive("discovery")))
        for perm in hive("quinjet"):
            if in_attack(perm.get("vehicle") or perm["creature"]):
                quinjet_use(turn, perm["profile"]["hive"]["quinjet"])
        for _ in hive("speed"):
            runner = max((c for c in attackers if "haste" in keywords_of(c) and c.get("slips") != turn), key=power_of, default=None)
            if "noncreature_cast" in used_this_turn and runner is not None and (paid := _pay(sources, {}, 1)) is not None:
                sources, runner["slips"] = paid, turn
        return sources

    def hero_hits(turn: int, c: dict, damage_done: int) -> None:
        """One attacker's own "deals combat damage to a player" abilities."""
        if c.get("loved") == turn:
            add_counters(c, 1)
        if c.get("cmd"):
            for perm in hive("jocasta_grow"):
                if perm["creature"] is not None:
                    add_counters(perm["creature"], 1)
        turtle_hits(turn, c)
        batch_hits(turn, c)
        second_hits(turn, c, damage_done)
        third_hits(turn, c)
        perm = next((p for p in permanents if p["creature"] is c or p.get("vehicle") is c), None)
        if perm is None:
            return
        mine = perm["profile"]["hive"]
        necron_hits(turn, c, perm)
        if mine.get("chaos") and power_of(c) >= 7:
            spill(damage_done)
        if mine.get("damocles"):  # they have no creature to give: 2 life and two cards
            deal_one(2)
            table.draw(2)
        if mine.get("hit_gold"):
            treasures(turn, min(damage_done, 20))
        if mine.get("hit_birds"):
            make_tokens([(damage_done, 1, frozenset({"Bird"}), False, 1, frozenset({"flying"}))], turn)
            add_counters(c, 1)
        if mine.get("hit_cards"):
            table.draw(damage_done)
        if mine.get("photon"):
            photon_mana[0] += damage_done
        if mine.get("witch"):
            top = table.library[:2]
            del table.library[:2]
            perm.setdefault("exiled", []).extend(top)
            pick = max((x for x in perm["exiled"] if x.get("kind") != "land" and (is_hero(x) or not x.get("creature"))), key=lambda x: x.get("mv", 0), default=None)
            if pick is not None:
                perm["exiled"].remove(pick)
                free_cast(pick, turn)

    def hero_after_combat(turn: int, sources: list) -> list:
        """Photon's mana, kept until the turn ends: what it can cast from hand."""
        if not photon_mana[0]:
            return sources
        color = popular_color() or "W"
        pool = sources + [{color} for _ in range(photon_mana[0])]
        photon_mana[0] = 0
        for card in sorted([c for c in table.hand if c.get("kind") != "land"], key=lambda c: -c.get("mv", 0)):
            if card in table.hand and (paid := pay_for(card, pool)) is not None:
                pool = paid
                table.hand.remove(card)
                free_cast(card, turn)
        return sources

    def shield_blocked(turn: int, attackers: list, blocked: dict, sources: list) -> list:
        """Heroic Sacrifice, once the blocks would cost two creatures or more: all of it goes to the weakest of them."""
        dying = [c for c in attackers if blocked.get(id(c), (0, False))[1] and any(c is x for x in creatures)]
        for c in [x for x in dying if x.get("shields")]:
            c["shields"] -= 1
            blocked[id(c)] = (blocked[id(c)][0], False)
            dying = [d for d in dying if d is not c]
        for c in [x for x in dying if any(p["creature"] is x for p in hive("block_proof"))]:
            blocked[id(c)] = (blocked[id(c)][0], False)
            dying = [d for d in dying if d is not c]
        burst = next((x for x in table.hand if x.get("burst")), None)
        if burst is not None and dying:
            pips, mv = cost_of(burst)
            if (paid := _pay(sources, pips, mv)) is not None:
                sources = paid
                saved = max(dying, key=power_of)
                spend(burst, turn)
                blocked[id(saved)] = (blocked[id(saved)][0], False)
                add_counters(saved, 1)
                dying = [d for d in dying if d is not saved]
        for perm in hive("ferny"):
            body = perm["creature"]
            if body is not None and id(body) in blocked:
                horse = next((p for p in permanents if p["creature"] is not None and p is not perm and "Horse" in p["creature"]["subtypes"]), None)
                if horse is not None:
                    permanents.remove(horse)
                    creatures[:] = [c for c in creatures if c is not horse["creature"]]
                    attackers[:] = [c for c in attackers if c is not body and c is not horse["creature"]]
                    treasures(turn, 3)
                else:
                    treasures(turn, 1)
        if hive("vigor") and BLOCKS:  # damage to the others becomes counters (after the strike)
            size = _blockers_at(turn)[2]
            for c in [x for x in attackers if id(x) in blocked and not any(p["creature"] is x for p in hive("vigor"))]:
                blocked[id(c)] = (blocked[id(c)][0], False)
                vigor_grown.append((c, size))
                dying = [d for d in dying if d is not c]
        for c in [x for x in dying if hive("forever") and x["counters"] and not x["token"]]:
            if (paid := _pay(sources, {}, 1)) is not None:
                sources, c["recall"] = paid, turn
        for perm in hive("cryptek"):
            body = perm["creature"]
            saved = max((c for c in dying if c is not body and "Artifact" in c["subtypes"] and any(p["creature"] is c for p in permanents)), key=power_of, default=None)
            if body is not None and body["ready"] <= turn and body.get("tapped") != turn and saved is not None and (paid := _pay(sources, {"B": 1}, 2)) is not None:
                sources, body["tapped"], saved["rebuild"] = paid, turn, turn
        zack = next((p for p in hive("zack") if p["creature"] is not None), None)
        if zack is not None:
            saved = max((c for c in dying if c is not zack["creature"]), key=power_of, default=None)
            if saved is not None and (paid := _pay(sources, {}, 1)) is not None:
                sources = paid
                blocked[id(saved)] = (blocked[id(saved)][0], False)
                dying.remove(saved)
                add_counters(saved, zack["creature"]["counters"])
                worn = next((i for i in equipment if i["on"] is zack["creature"]), None)
                give_up_permanent(zack, turn)
                if worn is not None:
                    attach(worn, saved, turn)
        wall = next((x for x in table.hand if x.get("shield_all")), None)
        if wall is not None and len(dying) >= 2:
            pips, mv = cost_of(wall)
            if (paid := _pay(sources, pips, mv)) is not None:
                table.hand.remove(wall)
                yard.append(wall)
                for c in dying:
                    blocked[id(c)] = (blocked[id(c)][0], False)
                return paid
        card = next((x for x in table.hand if x.get("redirect")), None)
        if card is None or len(dying) < 2:
            return sources
        pips, mv = cost_of(card)
        paid = _pay(sources, pips, mv)
        if paid is None:
            return sources
        table.hand.remove(card)
        yard.append(card)
        chosen = min(dying, key=power_of)
        for c in dying:
            if c is not chosen:
                blocked[id(c)] = (blocked[id(c)][0], False)
        heir = max((c for c in creatures if c is not chosen), key=power_of, default=None)
        if heir is not None and chosen["counters"]:
            add_counters(heir, chosen["counters"])
        table.draw(1)
        return paid

    def floored(amount: int, red_damage: bool) -> int:
        """What noncombat damage to an opponent comes to with a floor on the battlefield (Ojer Axonil): a smaller red hit
        becomes that creature's power."""
        if amount <= 0 or not red_damage:
            return amount
        floor = max((power_of(p["creature"]) // (2 if p["creature"]["ds"] else 1)
                     for p in permanents if p["profile"]["floor"] and p["creature"] is not None), default=0)
        return max(amount, floor)

    def hit(amount: int, red_damage: bool) -> int:
        """floored(), for damage actually being dealt."""
        nonlocal red_noncombat
        dealt = floored(amount, red_damage) + (len(hive("thor")) if amount > 0 else 0)
        if amount > 0 and red_damage:
            red_noncombat += dealt
        return dealt

    def extra_triggers(event: str, kinds: set = frozenset({"creature"})) -> int:
        """How many more times a triggered ability goes off for this event (Isshin, Teysa Karlov, Yarok); -1 when entering
        causes no trigger at all (Elesh Norn, Torpor Orb)."""
        if event == "etb" and stifled(kinds):
            return -1
        more = sum(1 for p in permanents if (d := p["profile"]["doubles"]) and d["event"] == event
                   and (d["types"] is None or d["types"] & kinds))
        if event != "cast" and "land" not in kinds and "artifact" not in kinds and any(p["profile"]["chosen_doubles"] for p in permanents):
            more += sum(1 for p in permanents if p["profile"]["chosen_doubles"] and rng.random() < chosen_share())  # the trigger's creature is of the chosen type this often
        if event != "cast" and "land" not in kinds and "artifact" not in kinds and hive("bifur") and has_story() and creatures:
            more += sum(1 for _ in hive("bifur") if rng.random() < sum(1 for c in creatures if "Dwarf" in c["subtypes"]) / len(creatures))
        return more

    def chosen_share() -> float:
        """The share of the deck's creatures that are of the type most of them share (what Roaming Throne names)."""
        kind = popular("creature")
        creatures_in = [c for c in deck if c.get("creature")]
        if not kind or not creatures_in:
            return 0.0
        return sum(1 for c in creatures_in if kind in {w.lower() for w in re.findall(r"[A-Za-z]+", (c.get("type_line") or "").split("\u2014")[-1])}) / len(creatures_in)

    def stifled(kinds: set) -> bool:
        """Whether a permanent of these kinds entering sets off nothing: Torpor Orb is anyone's, Elesh Norn's is the other side's."""
        def covers(p: dict) -> bool:
            s_ = p["profile"]["stifle"]
            return bool(s_) and s_["mine"] and (s_["types"] is None or bool(s_["types"] & kinds))
        return any(covers(p) for p in permanents) or bool(link and link.stifled(kinds))

    def boosted_count(n: int, loyalty: bool = False) -> int:
        """How many counters really land after Hardened Scales, Doubling Season and the like."""
        for p in permanents:
            boost = p["profile"]["counter_boost"]
            if boost and (boost["any"] or not loyalty):
                n = (n + boost["plus"]) * boost["times"]
        return n

    def add_counters(creature: dict | None, n: int) -> None:
        nonlocal counter_depth
        if n <= 0 or creature is None or not any(c is creature for c in creatures):
            return
        creature["counters"] += boosted_count(n)
        creature["fed"] = turn_now
        counters_seen(creature)
        mirror_counters(creature, boosted_count(n))
        for perm in hive("berta_mana"):
            if perm["creature"] is creature:
                floating[0] += 1
        for perm in hive("casey"):
            body = perm["creature"]
            deal_one(boosted_count(n) * (2 if body is not None and body["counters"] and hive("raph_double") else 1))
        if "Artifact" not in creature["subtypes"] and any(p["profile"]["flesh"] for p in permanents):  # The Flesh Is Weak
            creature["subtypes"] = set(creature["subtypes"]) | {"Artifact"}
            creature["bonus"] += creature.pop("weak", 0)
        if counter_depth < 2:  # "whenever you put counters on ..." (The Great Goblin), without looping on itself
            counter_depth += 1
            for perm in list(permanents):
                if perm["creature"] is creature:
                    for t in perm["profile"]["on_self_counters"]:
                        apply_effects(t, turn_now, creature)
                for t in perm["profile"]["on_counters"]:
                    if t.get("not") and (t["not"] in creature["subtypes"] or perm["creature"] is creature):
                        continue
                    if "Creature" in t["types"] or t["types"] & creature["subtypes"]:
                        apply_effects(t, turn_now, perm["creature"])
            counter_depth -= 1

    def add_poison(amount: int, each: bool) -> None:
        nonlocal poison, table_poison
        poison += amount
        table_poison += amount * (opponents if each else 1)
        if each:
            for foe in standing():
                foe["poison"] -= amount
        else:
            spread("poison", amount, reversed(standing()))

    def standing() -> list[dict]:
        return [f for f in pod if f["life"] > 0 and f["cmd"] > 0 and f["poison"] > 0]

    def spread(what: str, amount: int, order) -> None:
        """Damage or counters aimed at one player at a time: what one doesn't need goes to the next."""
        for foe in list(order):
            if amount <= 0:
                break
            used = min(amount, foe[what])
            foe[what] -= used
            amount -= used

    def emblem_rules(rule: str) -> list:
        return [e[rule] for e in held_emblems if rule in e]

    def drain_foe(foe: dict, amount: int) -> None:
        """Damage to one particular opponent, none of it passed on to the next."""
        nonlocal damage, table_damage
        amount = min(amount, max(0, foe["life"]))
        damage += amount
        table_damage += amount
        foe["life"] -= amount

    def gain_emblem(emblem: dict) -> None:
        """An emblem joins the others. Yours stands among your permanents, where nothing can remove it."""
        nonlocal emblem_ds
        rules, profile = dict(emblem["rules"]), emblem["profile"]
        if "foe_draw_loses" in rules or "foe_attacked_pump" in rules:
            # one opponent holds it: the one other damage reaches last for the draws, first for the attacks
            left = standing()
            if left:
                if "foe_draw_loses" in rules:
                    left[0]["per_draw"] = left[0].get("per_draw", 0) + rules["foe_draw_loses"]
                if "foe_attacked_pump" in rules:
                    left[-1]["apex"] = left[-1].get("apex", 0) + rules["foe_attacked_pump"]
        held_emblems.append(rules)
        if emblem["theirs"]:
            return
        if "chosen_type" in rules:  # the type most of your creatures share
            kinds = [k for c in creatures if "Changeling" not in c["subtypes"] for k in sorted(c["subtypes"]) if k != "Artifact"]
            if kinds:
                profile = {**profile, "tribe_anthem": (max(kinds, key=kinds.count), rules["chosen_type"])}
        permanents.insert(0, {"card": {"name": "Emblem", "type_line": "Emblem", "devo": {}}, "profile": profile, "creature": None,
                              "commander": False, "prepared": False, "emblem": True})
        refresh()
        if profile["global_haste"]:
            for c in creatures:
                wake(c, turn_now)
        if "double strike" in profile["team_kw"]:
            emblem_ds = True
            for item in equipment:
                item["gave_ds"] = False
            for c in creatures:
                c["ds"] = True

    def enchantment_entered(turn: int) -> None:
        """Eerie and the other enchantment-entering triggers on what is already out (the arriving enchantment's own too)."""
        for perm in list(permanents):
            for t in perm["profile"]["enchant_arrivals"]:
                for _ in range(1 + extra_triggers("etb", {"enchantment"})):
                    apply_effects(t, turn, perm["creature"])
                    if isinstance(t["pump"], int) and t["pump"] and perm["creature"] is not None:
                        perm["creature"]["temp"] = perm["creature"].get("temp", 0) + t["pump"]

    def artifact_entered(turn: int, creature: bool = False, arriving: dict | None = None, card: dict | None = None) -> None:
        # Ultron: "whenever another nontoken artifact you control enters, you may pay {2}": a second legend would only be put away again
        if card is not None and not card.get("is_token") and "Legendary" not in (card.get("type_line") or ""):
            for perm in permanents:
                if perm is not arriving and perm["profile"]["art_copy"]:
                    owed.append((perm["profile"]["art_copy"], {"copy_artifact": card}, None))
        for perm in hive("thresher"):
            if perm["creature"] is not None:
                perm["creature"]["first"] = turn
        if card is not None and not card.get("is_token") and (creature or "Vehicle" in (card.get("type_line") or "")):
            for perm in hive("spyder"):
                if perm is not arriving:
                    table.draw(1)
        if card is not None and not card.get("is_token"):  # Surge Conductor
            for perm in hive("surge"):
                if perm is not arriving:
                    proliferate()
        for perm in hive("cannoneer"):  # a counter, and nothing can block it this turn
            body = perm["creature"]
            if body is not None:
                add_counters(body, 1)
                body["slips"] = turn
        if card is not None and not card.get("is_token"):  # Conquest Mission: a quest counter, then one Borg (two from the sixth)
            for perm in hive("quest"):
                if perm is not arriving:
                    perm["quest"] = perm.get("quest", 0) + 1
                    make_tokens([(2 if perm["quest"] >= 6 else 1, 1, frozenset({"Artifact", "Borg"}), False, 1, frozenset())], turn)
        for perm in list(permanents):  # Mechan Assembler, Rook Turret: "whenever another artifact you control enters"
            if perm is arriving:
                continue
            for t in perm["profile"]["art_arrivals"]:
                key = (id(perm), id(t))
                if t["once"] and key in used_this_turn:
                    continue
                used_this_turn.add(key) if t["once"] else None
                apply_effects(t, turn, perm["creature"])
        for perm in permanents:  # Machinesmith Automaton: a counter for each artifact that comes in
            if perm["profile"]["art_grow"] and perm["creature"] is not None:
                add_counters(perm["creature"], perm["profile"]["art_grow"])
        if art_pings and not creature:  # Weftstalker Ardent: a noncreature artifact comes in (a creature one was counted as a creature)
            deal_each(sum(hit(*p) for p in art_pings) * (1 + extra_triggers("etb", {"artifact"})))
        for perm in permanents:
            if perm["profile"]["loyalty_gain"] == "artifact":
                pw_loyalty[id(perm)] = starting_loyalty(perm) + boosted_count(1, loyalty=True)
        for amount in emblem_rules("artifact_damage"):
            aim(amount, False, turn)

    def mountain_entered(card: dict, turn: int) -> None:
        if "Mountain" in (card.get("type_line") or ""):
            for amount in emblem_rules("mountain_damage"):
                aim(amount, False, turn)

    def fetch_into_play(wanted: str, turn: int, colors: tuple = ()) -> None:
        """Search the library for the best creature (or permanent) the clock can use, and put it onto the battlefield."""
        pool = [c for c in table.library if c.get("profile") and (c.get("creature") if wanted == "creature" else c.get("permanent"))
                and (not colors or any(c.get("devo", {}).get(x) for x in colors))]
        if pool:
            card = max(pool, key=castable_value)
            table.library.remove(card)
            deal_each(resolve(card, turn))

    def wake_artifact(turn: int) -> dict | None:
        """A noncreature artifact turned into a 0/0 creature, able to attack from next turn: a permanent that isn't
        Equipment, else a mana source, which gives up its mana. It was there already, so nothing sees it enter."""
        spare = next((p for p in permanents if p["creature"] is None and "Artifact" in (p["card"].get("type_line") or "")
                      and "Equipment" not in p["card"]["type_line"] and "Creature" not in p["card"]["type_line"]), None)
        if spare is None:
            source = next((s for s in table.battlefield if (s.get("artifact") or (s.get("once") and not s.get("spawn"))) and not s["land"]), None)
            if source is None:
                return None
            table.battlefield.remove(source)
        body = {"power": 0, "subtypes": {"Artifact", "Robot"}, "ds": emblem_ds, "ready": turn + 1, "bonus": 0, "counters": 0,
                "token": False, "decayed": False, "tough": 0, "kw": frozenset(), "born": turn}
        creatures.append(body)
        if spare is not None:
            spare["creature"] = body
        return body

    def emblems_at_combat(turn: int) -> None:
        for amount in emblem_rules("combat_counters"):  # Tezzeret: your best artifact creature, or wake one
            made = [c for c in creatures if "Artifact" in c["subtypes"]]
            body = max(made, key=lambda c: (may_attack(c), c["counters"], power_of(c))) if made else wake_artifact(turn)
            if body is not None:
                add_counters(body, amount)
        for size in emblem_rules("combat_animate"):
            body = wake_artifact(turn) or min((c for c in creatures if "Artifact" in c["subtypes"]
                                               and (c.get("base") or (c["power"],))[0] < size), key=power_of, default=None)
            if body is not None:
                body["base"] = (size, size)
        for _ in emblem_rules("combat_reanimate"):
            options = raisable()
            if options:
                card = max(options, key=castable_value)
                yard.remove(card)
                deal_each(resolve({**card, "profile": {**card["profile"], "haste": True}}, turn))

    def emblems_at_end(turn: int, attackers: list, sources: list) -> None:
        for made in emblem_rules("end_tokens") + emblem_rules("each_end_tokens"):
            make_tokens([made], turn)
        for size in emblem_rules("end_zombies"):
            count = 2 + sum(1 for c in creatures if "Zombie" in c["subtypes"])
            make_tokens([(count, size, frozenset({"Zombie"}), False, size, frozenset())], turn)
        for wanted in emblem_rules("end_fetch"):
            fetch_into_play(wanted, turn)
        for amount in emblem_rules("tap_artifacts"):  # Karn: artifacts that neither made mana nor attacked
            idle = (artifact_count() - sum(1 for s in table.battlefield if s.get("artifact"))
                    - sum(1 for c in attackers if "Artifact" in c["subtypes"] and any(c is x for x in creatures)))
            for _ in range(min(idle, 20)):
                deal_one(amount)
        for amount in emblem_rules("tap_mountains"):  # Koth: Mountains with their mana unspent
            mountains = sum(1 for s in table.battlefield if s["land"] and s["makes"] == {"R"})
            for _ in range(min(mountains, sum(1 for s in sources if s == {"R"}))):
                deal_one(amount)
        if emblem_rules("discard_hand"):
            discard(len(table.hand))

    def emblem_mana(turn: int) -> list:
        extra: list = []
        swamps = sum(1 for s in table.battlefield if s["land"] and s["makes"] == {"B"} and s["ready_turn"] <= turn)
        for more in emblem_rules("swamp_mana"):
            extra += [{"B"} for _ in range(min(more * swamps, 30))]
        for color in emblem_rules("creature_mana"):
            extra += [{color} for _ in range(min(len(creatures), 20))]
        return extra

    def proliferate() -> None:
        for _ in range(2 if hive("double_prolif") else 1):
            if poison:
                add_poison(1, True)
            for c in [c for c in creatures if c["counters"]]:
                add_counters(c, 1)
            for perm in permanents:
                lo = perm["profile"]["loyalty"]
                if lo:
                    pw_loyalty[id(perm)] = starting_loyalty(perm) + boosted_count(1, loyalty=True)
            for holder in [*permanents, *vehicles]:
                if holder.get("charge"):
                    holder["charge"] += 1
            charge_check()

    def starting_loyalty(perm: dict) -> int:
        if id(perm) not in pw_loyalty:
            pw_loyalty[id(perm)] = boosted_count(perm["profile"]["loyalty"]["start"], loyalty=True)
        return pw_loyalty[id(perm)]

    def empower_jace(amount: int) -> None:
        jace = next((p for p in permanents if p["card"].get("is_token") and p["profile"]["loyalty"]), None)
        if jace is None:
            card = _jace_token()
            jace = {"card": card, "profile": card["profile"], "creature": None, "commander": False, "prepared": False}
            permanents.append(jace)
            pw_loyalty[id(jace)] = 0
        pw_loyalty[id(jace)] = starting_loyalty(jace) + boosted_count(amount, loyalty=True)

    def proliferations(c: dict) -> int:
        if c["proliferate"] != "walker_types":
            return c["proliferate"]
        return len({w for p in permanents if p["profile"]["loyalty"]
                    for w in (p["card"].get("type_line") or "").split("—")[-1].split()})

    def counts_for(x: dict, only: tuple | None) -> bool:
        if only is None:
            return True
        if only[0] == "countered":
            return x["counters"] > 0
        if only[0] == "types":
            return bool(only[1] & x["subtypes"])
        if only[0] == "kw":
            quick = {k for k in ("haste", "flash") if x.get(k) or (k == "haste" and hasty_all())}
            return bool(only[1] & (quick | keywords_of(x)))
        return False

    def apply_counters(c: dict, turn: int, source: dict | None) -> None:
        add_counters(source, c["self"])
        if c["each"]:
            n, kind, other, only = c["each"]
            n = len(table.hand) if n == -1 else n  # "where X is the number of cards in your hand"
            for x in list(creatures):
                if (kind == "creature" or kind in x["subtypes"]) and not (other and x is source) and counts_for(x, only):
                    add_counters(x, n)
        if c["target"]:
            add_counters(best_carrier(turn), c["target"])
        if c["amass"]:
            n, kind = c["amass"]
            army = next((x for x in creatures if "Army" in x["subtypes"]), None) or new_creature(0, {"Army", kind}, False, token_ready(turn))
            army["subtypes"] = army["subtypes"] | {kind}
            add_counters(army, n)
        for _ in range(proliferations(c)):
            proliferate()

    def each_turn_counters(when: str, turn: int) -> None:
        for perm in list(permanents):
            for c in perm["profile"]["each_turn_counters"]:
                if c["when"] == when:
                    apply_counters(c, turn, perm["creature"])

    def treasure(turn: int, amount: int = 1) -> None:
        """Mana of any color that can be spent once, from the next turn on (a Treasure, a Lotus)."""
        table.battlefield.append({"makes": set("WUBRG"), "amount": amount, "ready_turn": turn + 1, "land": False, "once": True, "treasure": True})
        artifact_entered(turn)
        made_tokens(1)

    def spawns(turn: int, count: int) -> None:
        """Eldrazi Spawn: a 0/1 creature that is given up for one colorless mana, from the next turn on. The creature and the
        mana are one thing: spending the mana sacrifices it, and a Spawn that dies (as fodder, in a wipe) takes its mana along."""
        for _ in range(min(count * 2 ** sum(1 for p in permanents if p["profile"]["token_boost"]), 20)):
            body = new_creature(0, {"Eldrazi", "Spawn"}, False, token_ready(turn), tough=1)
            table.battlefield.append({"makes": set(), "amount": 1, "ready_turn": turn + 1, "land": False, "once": True, "spawn": True, "body": body})

    def dragons_instead(count: int, turn: int) -> bool:
        """Draconic Visitor: the artifact tokens (Treasure, Food, Clue) that would be made are 5/5 flying Dragons instead."""
        if not any(p["profile"]["artifact_dragons"] for p in permanents) or count <= 0:
            return False
        make_tokens([(count, 5, frozenset({"Dragon"}), False, 5, frozenset({"flying"}))], turn)
        return True

    def trio_extra(kind: str, count: int, turn: int) -> None:
        """Academy Manufactor: a Clue, Food or Treasure that would be made comes with one of each other kind."""
        nonlocal clues, junk_artifacts
        if not any(p["profile"]["artifact_trio"] for p in permanents):
            return
        for other in ("treasure", "junk", "clue"):
            if other == kind:
                continue
            for _ in range(count):
                if other == "treasure":
                    treasure(turn)
                elif other == "junk":
                    junk_artifacts += 1
                    artifact_entered(turn)
                    made_tokens(1)
                else:
                    clues += 1

    def treasures(turn: int, count: int) -> None:
        if dragons_instead(count, turn):
            return
        made = min(count * 2 ** sum(1 for p in permanents if p["profile"]["token_boost"]), 20)
        for _ in range(made):
            treasure(turn)
        trio_extra("treasure", made, turn)

    def draw_fodder(kind: str):
        """For a draw spell paid with a sacrifice: a function that gives up a small token creature, a creature whose death
        is worth more than its attacks, or a Treasure when an artifact will do; None when there is nothing to give."""
        victim = None
        if "creature" in kind:
            victim = min((c for c in creatures if c["token"] and not c.get("cmd") and power_of(c) <= 2), key=power_of, default=None)
            victim = victim or next((c for c in creatures if not c.get("cmd")
                                     and death_value(c, turn_now) > power_of(c) * OUTLET_ATTACKS), None)
        if victim is not None:
            return lambda: give_up(victim, turn_now)
        spare = next((p for p in table.battlefield if p.get("once") and not p.get("spawn")), None) if "artifact" in kind else None
        return (lambda: give_up_land(spare, turn_now)) if spare is not None else None

    table.fodder = draw_fodder
    table.has_creature = lambda: bool(creatures)
    table.opponents = opponents
    watches_lands = any((c.get("profile") or {}).get("land_tax") or (c.get("profile") or {}).get("behind_fetch") for c in deck)
    opp_lands = [0] * opponents  # lands each opponent has, made up: a land drop on most turns, and a random seat at the table
    seat = rng.randrange(opponents + 1) if watches_lands else 0
    gem = next((c for c in table.hand if c.get("opening_start")), None)
    if gem is not None and rng.random() < opponents / (opponents + 1):  # Gemstone Caverns: it starts on the battlefield when you go second, a card exiled for it
        table.hand.remove(gem)
        others = [c for c in table.hand if c["kind"] == "land"]
        spells = [c for c in table.hand if c["kind"] != "land"]
        if table.hand:
            gone = max(spells, key=lambda c: c.get("mv", 0)) if spells and len(others) < 4 else (others or spells)[0]
            table.hand.remove(gone)
        entry = table.land_entry(gem, 1, tapped=False)
        entry["makes"] = set("WUBRG")  # the luck counter: any color
        table._mark_played(gem)
        table.battlefield.append(entry)

    def opp_ahead() -> bool:
        return max(opp_lands, default=0) > sum(1 for p in table.battlefield if p["land"])
    table.board_types = lambda: ({"creature"} if creatures else set()) | {
        w.lower() for p in permanents for w in (p["card"].get("type_line") or "").split("\u2014")[0].split()}
    table.alive = lambda body: any(c is body for c in creatures)
    table.sacrificed = lambda body: give_up(body, turn_now)   # an Eldrazi Spawn given up for its mana
    table.creature_types = lambda: {w.lower() for c in creatures for w in c["subtypes"]}
    table.black_yard = lambda: sum(1 for c in yard if c.get("creature") and "B" in (c.get("pips") or c.get("devo") or {}))
    table.on_sacrifice = lambda land=None, entry=None: gave_up(turn_now, land=land, entry=entry, token=land is None, was_land=land is not None)

    def ring_draw() -> None:
        for perm in hive("gandalf_ring"):
            if any(c is not perm["creature"] for c in creatures):
                table.draw(1)

    def tempt(turn: int) -> None:
        ring_draw()
        """The Ring tempts you: the ring-bearer gains an ability (it applies in combat), and whatever watches for it."""
        nonlocal tempted
        tempted += 1
        for perm in list(permanents):
            draws = perm["profile"]["tempt_wheel"]
            if draws and len(table.hand) < draws:  # Sauron: trade a thin hand for four new cards
                discard(len(table.hand))
                table.draw(draws)
            if perm["profile"]["ring_draw"] and creatures:
                apply_effects({**_effects_in(""), "draw": 1, "lose": perm["profile"]["ring_draw"]}, turn)
            for t in perm["profile"]["on_tempt"]:
                apply_effects(t, turn, perm["creature"])

    def gain_life(amount: int) -> None:
        nonlocal gained, gain_depth
        if amount <= 0 or hive("no_gain"):
            return
        amount = (amount + sum(p["profile"]["gain_plus"] for p in permanents)) * 2 ** sum(p["profile"]["gain_twice"] for p in permanents)
        gained += amount
        for perm in permanents:
            if perm["profile"]["gain_draw"] and gain_depth < 1:  # life paid for cards: as many as were gained
                table.draw(amount)
            if perm["profile"]["loyalty_gain"] == "life":
                pw_loyalty[id(perm)] = starting_loyalty(perm) + boosted_count(1, loyalty=True)
        if gain_depth >= 2:  # without looping on itself
            return
        gain_depth += 1
        for perm in list(permanents):
            for t in perm["profile"]["on_gain"]:
                if t["once"]:
                    if (id(perm), id(t)) in used_this_turn:
                        continue
                    used_this_turn.add((id(perm), id(t)))
                if t["equal"]:  # Vito, Sanguine Bond
                    deal_one(amount)
                if t["lotus"]:
                    treasure(turn_now, LOTUS_MANA)
                apply_effects(t, turn_now, perm["creature"])
                if t.get("each_many"):  # Nykthos Paragon: that many counters on each creature
                    for c in list(creatures):
                        add_counters(c, amount)
                if t.get("some_many"):  # Heroic Feast: a counter on each of up to that many creatures
                    for c in sorted(creatures, key=power_of, reverse=True)[:amount]:
                        add_counters(c, 1)
        gain_depth -= 1

    def new_creature(power: int, subtypes: set, ds: bool, ready: int, token: bool = True, decayed: bool = False,
                     tough: int | None = None, kw: frozenset = frozenset()) -> dict:
        c = {"power": power, "subtypes": subtypes, "ds": ds, "ready": ready, "bonus": 0, "counters": 0, "token": token, "decayed": decayed,
             "tough": power if tough is None else tough, "kw": kw, "born": turn_now}
        creatures.append(c)
        quicken(c)
        dragon_in(c)
        hero_enters(c)
        villain_enters(c)
        turtle_enters(c)
        if hive("all_artifact"):
            c["subtypes"] = set(c["subtypes"]) | {"Artifact"}
        if power <= 2 and "welcoming" not in used_this_turn:
            for perm in hive("welcoming"):
                if not (perm["creature"] is None and entering_card[0] is perm["card"]):  # "other creatures"
                    used_this_turn.add("welcoming")
                    table.draw(1)
        if emblem_ds:
            c["ds"] = True
        typed_strikes()
        for cards in emblem_rules("creature_draw"):
            table.draw(cards)
        if token and "Artifact" in subtypes:
            artifact_entered(turn_now, creature=True)
        for perm in list(permanents):  # "whenever another creature enters, you gain 1 life"
            gain_life(perm["profile"]["creature_gain"])
        kinds = {"creature", "artifact"} if "Artifact" in subtypes else {"creature"}
        deal_each(sum(hit(*p) for p in etb_pings) * (1 + extra_triggers("etb", kinds)))  # Impact Tremors / Purphoros: each creature entering hurts
        for perm in list(permanents):  # Terror of the Peaks, Warstorm Surge: the newcomer's power, at one player
            bite = perm["profile"]["enter_bite"]
            if not bite or (bite["type"] and bite["type"] not in subtypes):
                continue
            if bite["other"] and perm["profile"]["creature"] and perm["creature"] is None:  # that is itself arriving
                continue
            red = (turn_card_red[0] if bite["by_entering"] else perm["profile"]["red"])
            for _ in range(1 if perm.get("emblem") else 1 + extra_triggers("etb", kinds)):
                aim(sum(1 for x in creatures if bite["count"] in x["subtypes"]) if bite.get("count") else power, red, turn_now)
        if "Artifact" not in subtypes and any(p["profile"]["flesh_weak"] for p in permanents):  # The Flesh Is Weak: -1/-1 for the others
            c["weak"] = 1
            c["bonus"] -= 1
        for perm in permanents:  # Dragonstorm Globe: each of the kind comes in one bigger
            if perm["profile"]["enter_counter"] and (perm["profile"]["enter_counter"] in subtypes or "Changeling" in subtypes) and perm["creature"] is not c:
                add_counters(c, 1)
        for perm in list(permanents):  # Evolve: a creature with more power or more toughness comes in
            watcher = perm["creature"]
            if perm["profile"]["evolve"] and watcher is not None and watcher is not c and (power_of(c) > power_of(watcher) or toughness_of(c) > toughness_of(watcher)):
                add_counters(watcher, 1)
        for perm in list(permanents):  # Arcades draws for each wall
            if "defender" not in kw or (perm["profile"]["creature"] and perm["creature"] is None):  # or that is itself arriving
                continue
            for t in perm["profile"]["wall_enters"]:
                if not (t["other"] and perm["creature"] is c):
                    apply_effects(t, turn_now, perm["creature"])
        for perm in list(permanents):  # "whenever a creature you control with power 4 or greater enters, draw a card"
            for t in perm["profile"]["creature_arrivals"]:
                if (t["other"] and perm["creature"] is c) or (perm["profile"]["creature"] and perm["creature"] is None):
                    continue
                if t.get("not_type") and t["not_type"] in subtypes:
                    continue
                if t.get("colorless") and not (subtypes & {"Eldrazi", "Construct", "Thopter", "Servo", "Golem", "Artifact"} if token
                                               else entering_card[0] is not None and not any(entering_card[0].get("devo", {}).values())):
                    continue
                size = power_of(c) // (2 if c["ds"] else 1)
                if t.get("kind") and t["kind"] not in c["subtypes"] and "Changeling" not in c["subtypes"]:
                    continue
                if t.get("nontoken") and c.get("token"):
                    continue
                if t.get("legend") and "Legendary" not in ((c.get("card") or {}).get("type_line") or ""):
                    continue
                if (t["min_power"] is None or size >= t["min_power"]) and (t.get("max_power") is None or size <= t["max_power"]):
                    for _ in range(1 + extra_triggers("etb", kinds)):
                        apply_effects(t, turn_now, perm["creature"])
                        if isinstance(t["pump"], int) and t["pump"] and perm["creature"] is not None:  # "~ gets +2/+0 until end of turn"
                            perm["creature"]["temp"] = perm["creature"].get("temp", 0) + t["pump"]
                        if t.get("copy_power") and perm["creature"] is not None:  # Arni: +X/+0, X the newcomer's power
                            perm["creature"]["temp"] = perm["creature"].get("temp", 0) + size
        for perm in list(permanents):  # Cathars' Crusade
            for counters in perm["profile"]["creature_enters"]:
                for _ in range(1 + extra_triggers("etb", kinds)):
                    apply_counters(counters, turn_now, perm["creature"])
        return c

    def hasty_all() -> bool:
        """Every creature has haste: a permanent that says so, or Anger in the graveyard with a Mountain in play."""
        return global_haste or (any((c.get("profile") or {}).get("yard_haste") for c in yard)
                                and any(e["land"] and "Mountain" in ((e.get("card") or {}).get("type_line") or "") for e in table.battlefield))

    def refresh() -> None:
        """Recompute every ongoing effect from the permanents on the battlefield (so destroying one removes its effects)."""
        nonlocal global_haste, cheat, extra_draws, global_lifelink
        profiles = [p["profile"] for p in permanents]
        global_lifelink = any(p["global_lifelink"] for p in profiles)
        draw_punishers[:] = [d for p in profiles for d in p["draw_punish"]]
        extra_draws = sum(p["extra_draws"] for p in profiles)
        boosts.clear()
        gaps.clear()
        for perm in permanents:
            p = perm["profile"]
            skip = perm if p["anthem_other"] else None
            if p["anthem_gap"]:
                gaps.append((p["anthem_gap"], p["type_anthem"][0] if p["type_anthem"] else None, skip))
            if p["anthem"]:
                boosts.append((p["anthem"], None, skip))
            if p["type_anthem"]:
                boosts.append((p["type_anthem"][1], p["type_anthem"][0], skip))
            for who_more, n_more in p["type_anthem_more"]:
                boosts.append((n_more, who_more, skip))
            if p["tribe_anthem"]:
                boosts.append((p["tribe_anthem"][1], ("subtype", frozenset({p["tribe_anthem"][0]})), perm))
            if p["color_anthem"]:
                boosts.append((p["color_anthem"], ("color", popular_color()), None))
        for perm in permanents:  # Door of Destinies: as big as its counters
            if perm["profile"]["hive"].get("door") and perm.get("charge") and perm.get("chosen"):
                boosts.append((perm["charge"], ("subtype", frozenset({perm["chosen"]})), None))
        typed_strikes()
        hasty[:] = [p["haste_who"] for p in profiles if p["haste_who"]]
        global_haste = any(p["global_haste"] for p in profiles)
        each_turn_drains[:] = [(p["each_turn_drain"], p["each_turn_red"]) for p in profiles if p["each_turn_drain"]]
        each_turn_tokens[:] = [tok for p in profiles for tok in p["each_turn_tokens"]]
        attack_pings[:] = [(p["ping"], p["ping_red"]) for p in profiles if p["ping"]]
        etb_pings[:] = [(p["etb_ping"], p["etb_red"]) for p in profiles if p["etb_ping"]]
        art_pings[:] = [(p["art_ping"], p["etb_red"]) for p in profiles if p["art_ping"]]
        extra_combat_costs[:] = [p["extra_combat"]["cost"] for p in profiles if p["extra_combat"] and p["extra_combat"]["repeat"]]
        cheat = next((p["cheat"] for p in profiles if p["cheat"]), None)

    def typed_strikes() -> None:
        """Double strike given to creatures of one type (One, Borg Evolved): it comes and goes with the one that gives it."""
        given = [types for p in permanents for types, words in p["profile"]["hive"].get("kw_for", ()) if "double strike" in words]
        for c in creatures:
            has = any(types & c["subtypes"] for types in given)
            if has and not c["ds"]:
                c["ds"] = c["typed_ds"] = True
            elif not has and c.get("typed_ds"):
                c["ds"] = c["typed_ds"] = False

    def hive(key: str) -> list:
        """The permanents whose collective ability `key` is on."""
        return [p for p in permanents if p["profile"]["hive"].get(key)]

    lent_sunburst: dict = {}  # card -> colors, for a spell Solar Array or Lux Artillery gave sunburst
    incubators: list = []     # the +1/+1 counters on each Incubator token

    def sunburst_of(card: dict, profile: dict) -> int:
        """One counter for each color spent: the deck's colors, as far as the cost has room."""
        most = min(len(deck_colors) or 1, card.get("mv", 0))
        return lent_sunburst.pop(id(card), 0) + (most if profile["hive"].get("sunburst") else 0)

    def put_charge(holder: dict, n: int) -> None:
        """Charge counters on an artifact of yours (Optimization Annex adds one each time)."""
        if n > 0:
            holder["charge"] = holder.get("charge", 0) + n + len(hive("charge_plus"))
            charge_check()
            refresh()

    def charge_check() -> None:
        """What acts by itself once the counters are there, and the sizes that follow them."""
        for perm in hive("foundry_make"):
            while perm.get("charge", 0) >= 3:
                perm["charge"] -= 3
                make_tokens([(1, 3, frozenset({"Artifact", "Golem"}), False, 3, frozenset())], turn_now)
        for perm in hive("reactor_win"):
            if perm.get("charge", 0) >= 20 and not perm.get("won"):
                perm["won"] = True
                deal_each(1000)
        for item in equipment:
            holder = item.get("holder")
            if holder is not None:  # Gavel of the Righteous: +1/+1 for each counter, double strike from four
                more = holder.get("charge", 0) - item.get("applied", 0)
                item["applied"] = holder.get("charge", 0)
                item["bonus"] += more
                if item["on"] is not None:
                    item["on"]["bonus"] += more
                    if item["applied"] >= 4 and item.get("gavel_ds"):
                        item["on"]["ds"] = True

    def charge_holder(skip: dict | None = None) -> dict | None:
        """The artifact that gains most from one more charge counter."""
        for key in ("reactor_win", "forge_make", "foundry_make", "insight", "sensor_discover", "gavel_size", "prism", "autogen"):
            found = next((p for p in hive(key) if p is not skip), None)
            if found is not None:
                return found
        ship = next((v for v in vehicles if v.get("station") and v["charge"] < v["station"]), None)
        return ship

    def counters_in_play() -> int:
        return (sum(c["counters"] for c in creatures) + sum(p.get("charge", 0) for p in permanents)
                + sum(v.get("charge", 0) for v in vehicles))

    def devotion_to(colors: list[str]) -> int:
        return int(sum(p["card"]["devo"].get(col, 0) for p in permanents for col in colors))

    table.devotion = lambda color: devotion_to([color])

    plain_scry = table.scry

    def scry_and_watch(n: int, to_yard: list | None = None) -> None:
        """Whenever you scry or surveil (the land, the spell and the permanent that did it alike)."""
        plain_scry(n, to_yard=to_yard)
        for perm in list(permanents):
            for t in perm["profile"]["on_scry"]:
                key = (id(perm), id(t))
                if t["once"] and key in used_this_turn:
                    continue
                used_this_turn.add(key) if t["once"] else None
                apply_effects(t, turn_now, perm["creature"])
                if isinstance(t["pump"], int) and t["pump"] and perm["creature"] is not None:
                    perm["creature"]["temp"] = perm["creature"].get("temp", 0) + t["pump"]

    table.scry = scry_and_watch
    table.legend_colors = lambda: {col for perm in permanents if perm["card"].get("type_line") and "Legendary" in perm["card"]["type_line"]
                                   and ("Creature" in perm["card"]["type_line"] or "Planeswalker" in perm["card"]["type_line"]) for col in perm["card"].get("pips", {})}

    def board_mana(card: dict, hand: list) -> tuple[int, set]:
        """How much mana a source that counts the board makes now, and of which colors."""
        asked = card["board_mana"]
        if asked == "dragon":  # Mox Jasper
            return (1, set("WUBRG")) if any("Dragon" in c["subtypes"] for c in creatures) else (0, {"C"})
        if asked == "named":  # each Shard taps for the number of Shards
            return sum(1 for p in table.battlefield if (p.get("card") or {}).get("name") == card.get("name")) or 1, {"C"}
        if asked == "halflings":
            tapping = sum(1 for p in permanents if p["card"].get("name") == card.get("name"))  # the token copies tap for it too
            return sum(1 for c in creatures if "Halfling" in c["subtypes"]) * max(1, tapping), {"C"}
        if asked == "powers":  # one color, the one the hand asks for most
            return len({power_of(c) for c in creatures}), {max("WUBRG", key=lambda col: sum(x.get("pips", {}).get(col, 0) for x in hand))}
        if asked == "artifacts":  # Urza: the artifacts that are not already tapping for mana themselves, and are not creatures
            return sum(1 for p in permanents if "Artifact" in (p["card"].get("type_line") or "") and p["creature"] is None), {"U"}
        if asked == "own_power":  # Mona Lisa: as much as she is big
            mine = max((power_of(c) for c in creatures if (c.get("card") or {}).get("name") == card.get("name")), default=0)
            return mine, {max("WUBRG", key=lambda col: sum(x.get("pips", {}).get(col, 0) for x in hand))}
        if asked == "helper":
            return (1, set("WUBRG")) if len(permanents) > 1 else (0, {"C"})
        return (1, set("WUBRG")) if creatures else (0, {"C"})  # Dragonbroods' Relic

    table.board_mana = board_mana
    table.fixers = lambda: [p["card"]["fixer"] for p in permanents if p["card"].get("fixer")]
    table.lossy_fixers = lambda: any(p["card"].get("lossy_fixer") for p in permanents)

    owed: list = []  # "you may pay {1}. If you do, ...": paid at the end of the turn, from what the turn left unspent
    entering_card: list = [None]  # the card whose creature is coming in right now

    def pay_owed(turn: int, sources: list) -> list:
        for price, effect, source in owed:
            paid = _pay(sources, {"U": 1} if effect.get("replicate") else {"B": 1} if effect.get("gentleman") else effect.get("pips", {"G": 2}) if effect.get("vine") else {}, price)
            if paid is None:
                continue
            sources = paid
            if effect.get("vine"):
                if effect["vine"] in yard:
                    yard.remove(effect["vine"])
                    table.hand.append(effect["vine"])
            elif effect.get("gentleman"):  # Gentleman's Rise from the graveyard: a Zombie, and the creature can be cast again
                card = next((c for c in yard if any(x.get("gentleman") for x in (c.get("profile") or {}).get("death", ()))), None)
                if card is not None:
                    yard.remove(card)
                    table.hand.append(card)
                    make_tokens([(1, 2, frozenset({"Zombie"}), False, 2, frozenset())], turn)
            elif effect.get("replicate"):
                copy_artifact(effect["replicate"], turn, plain=True)
            elif effect.get("copy_artifact"):
                copy_artifact(effect["copy_artifact"], turn)
            elif effect.get("shrines"):
                make_tokens([(effect["shrines"], 1, frozenset({"Spirit"}), False, 1, frozenset())], turn)
            else:
                apply_effects({**effect, "price": 0}, turn, source)
        owed.clear()
        return sources

    def copy_artifact(card: dict, turn: int, plain: bool = False) -> None:
        """A token copy of an artifact; one that isn't a creature becomes a 2/2 Robot Villain too (Ultron), unless `plain` (replicate)."""
        if card.get("kind") == "land":  # an artifact land: the copy taps for mana and is a 2/2 as well
            table.battlefield.append(table.land_entry(card, turn, False))
            make_tokens([(1, 2, frozenset({"Robot", "Villain", "Artifact"}), False, 2, frozenset())], turn)
            return
        if card.get("unknown"):  # an assimilated card: the copy is of the printed creature, which is no artifact
            make_tokens([(1, ASSIMILATED_POWER, frozenset(), False, ASSIMILATED_POWER, frozenset())], turn)
            return
        if card.get("printed"):
            deal_each(resolve({**card["printed"], "is_token": True}, turn))
            if "Artifact" in (card["printed"].get("type_line") or ""):
                artifact_entered(turn)
            return
        if card.get("kind") in ("rock", "dork"):
            table.battlefield.append({"makes": card["makes"], "amount": card["amount"], "ready_turn": turn + 1, "land": False,
                                      "artifact": True, "only": card.get("only"), "upgrade": card.get("upgrade")})
        profile = card.get("profile") or card.get("body_profile")
        if plain:
            if profile:
                deal_each(resolve({**card, "is_token": True, "permanent": True, "draw": None}, turn))
            artifact_entered(turn)
            return
        if profile and not profile["creature"]:
            profile = {**profile, "creature": True, "power": 2, "toughness": 2, "subtypes": set(profile["subtypes"]) | {"Robot", "Villain"}}
        if profile:
            deal_each(resolve({**card, "profile": profile, "is_token": True, "permanent": True, "draw": None}, turn))
        else:
            make_tokens([(1, 2, frozenset({"Robot", "Villain", "Artifact"}), False, 2, frozenset())], turn)
        artifact_entered(turn)

    discarded_on: list = [0]  # the last turn a card was discarded

    def attackers_to_be(turn: int) -> list:
        """The creatures that can attack this turn."""
        return [c for c in creatures if c["ready"] <= turn and may_attack(c)]

    cube_hold: list = []  # the creature card Borg Cube has exiled

    def assimilate(turn: int, own: bool, held: dict | None = None) -> None:
        """A creature card enters as a Borg artifact creature with a +1/+1 counter: one of yours worth having back, or one from an
        opponent that we know nothing about (ASSIMILATED_POWER). Either way an artifact has entered."""
        card = held
        if card is None and own:
            card = max((c for c in yard if c.get("creature") and c.get("profile") and (c["profile"]["power"] >= ASSIMILATED_POWER
                        or c["profile"]["etb_special"] or c["profile"]["tokens"])), key=castable_value, default=None)
            if card is not None:
                yard.remove(card)
        if card is None or not card.get("profile"):
            body = new_creature(ASSIMILATED_POWER, {"Artifact", "Borg"}, False, token_ready(turn), token=False)
            add_counters(body, 1)
            artifact_entered(turn, creature=True, card={"type_line": "Artifact Creature \u2014 Borg", "unknown": True})
            return
        legend = "Legendary " if "Legendary" in (card.get("type_line") or "") else ""
        borg = {**card, "type_line": legend + "Artifact Creature \u2014 Borg", "profile": {**card["profile"], "subtypes": {"Artifact", "Borg"}},
                "printed": card, "permanent": True}
        deal_each(resolve(borg, turn))
        body = next((p["creature"] for p in reversed(permanents) if p["card"] is borg), None)
        if body is not None:
            add_counters(body, 1)

    def drops_allowed() -> int:
        """How many lands may be played this turn."""
        if any(p["profile"]["no_lands"] for p in permanents):
            return 0
        extra = sum(p["profile"]["extra_drops"] for p in permanents)
        extra += sum(1 for p in permanents if p["profile"]["tribe_drop"] and any(p["profile"]["tribe_drop"] in c["subtypes"] for c in creatures if c is not p["creature"]))  # Thranduil's Company
        return 1 + extra

    arrived_land: list = []  # the land that came in last, for "whenever a Forest you control enters"

    def death_watchers() -> list[tuple[dict, dict]]:
        """(permanent, death trigger) for every death trigger on the battlefield, once per time it will go off."""
        if frozen is not None:
            return frozen
        mine = [(p, d) for p in permanents if not p.get("emblem") for d in p["profile"]["death"]]
        return mine * (1 + extra_triggers("death")) + [(p, d) for p in permanents if p.get("emblem") for d in p["profile"]["death"]]

    left_this_turn: list = []  # cards that left the graveyard this turn
    binned = [0]          # cards put into it from your hand or library this turn
    foe_yard = [0]        # cards in the opponents' graveyards (only what you put there)
    experience = [0]

    def from_yard(card: dict) -> bool:
        return any(card is x or card.get("base") is x for x in left_this_turn)

    def zombie(turn: int) -> None:
        make_tokens([(1, 2, frozenset({"Zombie", "Druid"}), False, 2, frozenset())], turn)

    def left_yard(card: dict) -> None:
        """A card left the graveyard (cast from it, returned, exiled to pay): the permanents that watch for that."""
        left_this_turn.append(card)
        if "Artifact" in (card.get("type_line") or "") or hive("all_artifact") and card.get("creature"):
            for _ in hive("phaeron"):
                make_tokens([(2, 2, frozenset({"Artifact", "Necron", "Warrior"}), False, 2, frozenset())], turn_now)
        for perm in hive("judgment"):  # a mode not chosen yet this turn
            when, used = perm.get("judged", (0, 0))
            used = used if when == turn_now else 0
            modes = perm["profile"]["hive"]["judgment"]
            if used < len(modes):
                perm["judged"] = (turn_now, used + 1)
                if modes[used] == "draw":
                    table.draw(1)
                elif modes[used] == "treasure":
                    treasures(turn_now, 1)
                else:
                    zombie(turn_now)
        for perm in list(permanents):
            for t in perm["profile"]["yard_leave"]:
                if t["creatures"] and not card.get("creature"):
                    continue
                key = (id(perm), id(t))
                if t["once"] and key in used_this_turn:
                    continue
                used_this_turn.add(key) if t["once"] else None
                apply_effects(t, turn_now, perm["creature"])

    yard.leave = left_yard

    def came_to_yard(cards: list) -> None:
        """Whenever one or more creature cards are put into your graveyard: once for each batch."""
        if any(c.get("creature") and not c.get("is_token") for c in cards):
            for perm in list(permanents):
                for t in perm["profile"]["yard_arrive"]:
                    apply_effects(t, turn_now, perm["creature"])

    yard.arrive = came_to_yard

    def step_special(a: dict, turn: int) -> None:
        """The upkeep, combat and end-step lines of _STEP_SPECIALS."""
        nonlocal lost
        perm = next((p for p in permanents if any(a is t for t in p["profile"]["end_if"])), None)
        if perm is None:
            return
        name, body = a["special"], perm["creature"]
        if name == "fandaniel":  # goldfish opponents have no creature to give up
            deal_each(2 * sum(1 for c in yard if re.search(r"Instant|Sorcery", c.get("type_line") or "")))
        elif name == "filibuster":
            perm["filibuster"] = perm.get("filibuster", 0) + 1
            if perm["filibuster"] >= 5:
                combo_goes_off(turn, False)
        elif name in ("reveal_flip", "mill_flip") and table.library:
            spell = bool(re.search(r"Instant|Sorcery", table.library[0].get("type_line") or ""))
            if name == "mill_flip":
                mill(1)
            if spell:
                transform(perm)
        elif name == "eye":
            table.scry(1, yard)
            if len(yard) >= 7:
                permanents.remove(perm)
                refresh()
                yard.append(perm["card"])
                deal_each(2)
                gain_life(2)
        elif name == "program":
            soldier = [(1, 1, frozenset({"Soldier"}), False, 1, frozenset())]
            make_tokens(soldier, turn)
            if any(p["commander"] for p in permanents):
                for c in sorted((c for c in creatures if "Soldier" in c["subtypes"]), key=lambda c: (may_attack(c), power_of(c)), reverse=True)[:2]:
                    add_counters(c, 1)
        elif name == "irma" and body is not None:  # she becomes your biggest other creature, keeps this, and grows
            model = max((c for c in creatures if c is not body), key=lambda c: c["power"], default=None)
            if model is not None and model["power"] > body["power"]:
                body.update(power=model["power"], tough=model["tough"], kw=model["kw"], subtypes=set(model["subtypes"]), ds=model["ds"])
                copied = next((p for p in permanents if p["creature"] is model), None)
                if copied is not None:
                    perm["profile"] = {**copied["profile"], "end_if": [*(t for t in copied["profile"]["end_if"] if t is not a), a]}
            add_counters(body, 1)
        elif name == "raccoon":
            if any(power_of(c) >= 4 for c in creatures):
                make_tokens([(1, 3, frozenset({"Raccoon"}), False, 3, frozenset())], turn)
            elif creatures:
                add_counters(max(creatures, key=lambda c: (may_attack(c), power_of(c))), 1)
        elif name == "grow_or_draw" and body is not None:
            spare = next((c for c in creatures if c["counters"] > 0), None)
            if spare is None:
                add_counters(body, 1)
            else:
                spare["counters"] -= 1
                table.draw(1)
        elif name == "discard_one" and table.hand:
            discard(1)
        elif name == "go_home" and perm["drew_at"][0] != turn:
            permanents.remove(perm)
            creatures[:] = [c for c in creatures if c is not body]
            for item in equipment:
                if item["on"] is body:
                    item["on"] = None
            refresh()
            table.hand.append(perm["card"].get("base") or perm["card"])
        elif name == "land_home":  # mandatory: the plainest land comes back, to be played again
            lands = [x for x in table.battlefield if x["land"] and x.get("card")]
            if lands:
                worst = min(lands, key=lambda x: (not x["card"].get("basic"), len(x["makes"])))
                table.battlefield.remove(worst)
                table.hand.append(worst["card"])
        elif name == "shrine_spirits":
            owed.append((1, {"shrines": sum(1 for p in permanents if "Shrine" in (p["card"].get("type_line") or ""))}, None))
        elif name == "fresh_hand" and len(table.hand) <= 1 and sum(1 for c in creatures if c.get("tapped") == turn) >= 2:
            discard(len(table.hand))
            table.draw(2)
        elif name == "hit_draw" and body is not None and (body.get("tapped") == turn or any("Dragon" in c["subtypes"] and c.get("tapped") == turn for c in creatures)):
            table.draw(1)
            lost += 1
        elif name == "fed_fractal" and body is not None and body.get("fed") == turn:
            make_tokens([(1, 0, frozenset({"Fractal"}), False, 0, frozenset())], turn)
            add_counters(creatures[-1], 3)
        elif name == "share_counter" and body is not None and body["counters"] > 0 and len(creatures) >= 3:
            body["counters"] -= 1
            for c in [x for x in creatures if x is not body]:
                add_counters(c, 1)
        elif name == "power_gift" and body is not None:
            others = [c for c in creatures if c is not body]
            if others:
                heir = max(others, key=lambda c: (may_attack(c), power_of(c)))
                add_counters(heir, power_of(body))
                heir["subtypes"] = set(heir["subtypes"]) | {"Mutant"}
        elif name == "helm":
            bearer = next((item["on"] for item in equipment if item.get("card") is perm["card"]), None)
            if bearer is None:
                return
            model = next((p for p in permanents if p["creature"] is bearer), None)
            had = len(creatures)
            if model is not None:  # a full copy: what it does on entering happens again
                deal_each(resolve({**model["card"], "is_token": True}, turn))
            else:
                make_tokens([(1, bearer["power"], frozenset(bearer["subtypes"]), False, bearer["tough"], frozenset(bearer["kw"]))], turn)
            for c in creatures[had:]:
                c["ready"] = turn

    def plan_counter(a: dict) -> None:
        """A plan counter on the enchantment whose trigger this was; at its number it is sacrificed and pays off."""
        plans = [p for p in permanents if p["profile"]["plan"]]
        perm = next((p for p in plans if any(a is e for v in p["profile"].values() if isinstance(v, list) for e in v)), plans[0] if plans else None)
        if perm is None:
            return
        perm["plan"] = perm.get("plan", 0) + 1
        rule = perm["profile"]["plan"]
        if perm["plan"] >= rule["need"]:
            permanents.remove(perm)
            refresh()
            yard.append(perm["card"])
            if rule["damage"]:
                deal_one(rule["damage"])
            if rule["armor"] and creatures:  # Claim the Kingdom: the biggest creature can no longer be destroyed
                best = max(creatures, key=power_of)
                best["kw"] = frozenset(best["kw"]) | {"indestructible"}
            make_tokens(rule["tokens"], turn_now)

    def own_watchers() -> list[tuple[dict, dict]]:
        """The ones your own creatures' deaths can set off."""
        return [(p, d) for p, d in death_watchers() if d.get("whose") != "theirs"]

    def dies_matches(d: dict, creature: dict) -> bool:
        return d["type"] == "creature" or any(k.capitalize() in creature["subtypes"] for k in d["type"].split("|"))

    def creature_died(dead: dict, turn: int, watchers: list, own: dict | None = None, theirs: bool = False) -> None:
        """Death triggers for one creature. `own`: the permanent that died, whose "~ or another" triggers see itself.
        `theirs`: it was the other side's creature (a duel)."""
        nonlocal deaths_turn, ozolith_bank
        deaths_turn += 1
        if not theirs:
            experience[0] += sum(1 for p in hive("experience") if p["creature"] is not dead)
            nontoken_dead[0] += 0 if dead.get("token") else 1
            if own is not None and own["profile"]["hive"].get("red_burst") and red_pool[0]:
                deal_one(red_pool[0])
                red_pool[0] = 0
        vampire_deaths(dead, turn, own, theirs)
        if not theirs and "Hatchling" in dead.get("subtypes", ()):  # Nesting Dragon's Egg: a 2/2 flying Dragon comes out
            make_tokens([(1, 2, frozenset({"Dragon"}), False, 2, frozenset({"flying"}))], turn)
        for perm in permanents:  # Black Market, Gardenize: a charge counter for each death, mana for each at the first main phase
            if perm["profile"]["charge_count"] and not (theirs and perm["profile"]["charge_count"]["own"]):
                perm["charge"] = perm.get("charge", 0) + 1
        if dead.get("counters") and any(p["profile"]["ozolith"] for p in permanents):  # The Ozolith keeps them
            ozolith_bank += dead["counters"]
        fired: set = set()  # "only once each turn" triggers that went off for this death (a doubled one goes off twice)
        for perm, d in watchers:
            if (d.get("only") or d.get("whose") == "own") if theirs else d.get("whose") == "theirs":
                continue
            if own is not None and perm is own and not d["self"]:
                continue
            if d.get("only") and perm is not own:  # "when ~ dies"
                continue
            if not dies_matches(d, dead):
                continue
            if (d["nontoken"] and dead["token"]) or (d["nondecayed"] and dead["decayed"]):
                continue
            if d.get("cond") == "counter" and not dead["counters"]:
                continue
            if d.get("cond") == "flash_or_haste" and not (dead.get("flash") or dead.get("haste")):
                continue
            if d.get("min_power") and power_of(dead) < d["min_power"]:
                continue
            if d.get("max_small") and power_of(dead) > d["max_small"] and toughness_of(dead) > d["max_small"]:
                continue
            if d.get("once"):
                key = (id(perm), id(d))
                if key in used_this_turn and key not in fired:
                    continue
                used_this_turn.add(key)
                fired.add(key)
            apply_effects(d, turn, perm["creature"])
            if d.get("dead_tokens") and not theirs:  # tokens sized by what the creature was
                rule = d["dead_tokens"]
                amount = (power_of(dead) // (2 if dead["ds"] else 1) if rule["count"] == "power" else dead["counters"] if rule["count"] == "counters"
                          else sum(1 for x in yard if x.get("creature")))
                if rule["one_big"]:
                    make_tokens([(1, amount, rule["types"], False, amount, rule["kw"])] if amount > 0 else [], turn)
                else:
                    make_tokens([(amount, rule["power"], rule["types"], False, rule["tough"], rule["kw"])] if amount > 0 else [], turn)
            if d.get("raise_by_power") and not theirs:  # Fiendish Panda
                able = [c for c in yard if c.get("creature") and c.get("mv", 0) <= power_of(dead) and d["raise_by_power"] not in (c.get("type_line") or "")]
                if able:
                    back_up = max(able, key=lambda c: c.get("mv", 0))
                    yard.remove(back_up)
                    deal_each(resolve(back_up, turn))
            if d.get("copy_back") and not theirs and perm.get("card"):  # Sphinx of False Conclusions
                deal_each(resolve({**perm["card"], "is_token": True}, turn))
            if d.get("move_counters") and not theirs and dead["counters"] > 0:
                heirs = [c for c in creatures if c is not dead]
                if heirs:
                    add_counters(max(heirs, key=lambda c: (may_attack(c), strike_of(c))), dead["counters"])
            if d.get("hit_power") and not theirs:
                deal_one(power_of(dead))
            flip = perm.get("profile", {}).get("transform")
            if flip and "deaths" in flip and perm in permanents:
                flip_deaths[id(perm)] = flip_deaths.get(id(perm), 0) + 1
                if flip_deaths[id(perm)] >= flip["deaths"] and frozen is None:
                    transform(perm)
        if link and not theirs:
            link.died(dead)  # the other side's "a creature dies" sees it too
            holders = [p for p in permanents if p is not own and p["profile"]["pact"]]
            if own is not None and own["profile"]["pact"] and own["profile"]["pact"]["self"]:
                holders.append(own)
            forced = sum(1 for p in holders if dies_matches(p["profile"]["pact"], dead)
                         and not (p["profile"]["pact"]["nontoken"] and dead["token"]))
            if forced:
                link.edict(forced * (1 + extra_triggers("death")))

    def they_lost(dead: dict) -> None:
        creature_died(dead, turn_now, death_watchers(), theirs=True)

    def together(on: bool) -> None:
        """Around deaths that happen at once: everything watching beforehand sees all of them, and a card that turns over
        on its fourth does so only if it is still there afterwards."""
        nonlocal frozen
        if on:
            frozen = death_watchers()
            return
        frozen = None
        for perm in permanents[:]:
            flip = perm["profile"]["transform"]
            if flip and "deaths" in flip and flip_deaths.get(id(perm), 0) >= flip["deaths"]:
                transform(perm)

    def hive_of(card: dict) -> dict:
        return (card.get("profile") or card.get("land_profile") or card.get("body_profile") or {}).get("hive") or {}

    def lands_to_yard(cards: list, turn: int) -> None:
        """Land cards have reached your graveyard, from anywhere (The Gitrog Monster draws once; Centaur Vinecrasher may come back)."""
        if cards:
            if hive("sensation") and "sensation" not in used_this_turn:
                used_this_turn.add("sensation")
                make_tokens([(len(hive("sensation")), 1, frozenset({"Insect"}), False, 1, frozenset())], turn)
            for _ in hive("land_gitrog"):
                table.draw(1)
            for card in yard:
                if hive_of(card).get("land_vine"):
                    owed.append((2, {"vine": card}, None))

    def gave_up(turn: int, land: dict | None = None, token: bool = False, clue: bool = False, entry: dict | None = None, was_land: bool = False,
                buried: bool = False) -> None:
        """Something of yours was sacrificed: everything that watches for it. `land`: the land card, when a land went;
        `entry`: its battlefield entry; `buried`: the card is in the graveyard already."""
        is_land = was_land or land is not None
        sacrifice_grows()
        if not token:
            used_this_turn.add("sacrificed")
        if is_land and (land is None or (entry is not None and land.get("fetch_sac"))):  # a ramped basic, or what a fetch land found
            basic = next((c for c in table.library if c["kind"] == "land" and c.get("basic")), None)
            land = dict(basic) if basic is not None else None
        if land is not None and not buried:
            yard.append(land)
        for perm in list(permanents):
            can = perm["profile"]["hive"]
            body = perm["creature"]
            if is_land and can.get("sac_drain"):
                deal_each(2)
            if is_land and can.get("sac_beast") and body is not None:
                beast = new_creature(4, {"Beast"}, False, token_ready(turn), tough=4)
                beast["tapped"] = turn
                body["ready"] = max(turn, body["ready"] - 1)  # an untap takes one stun counter off, or stands it up
                body["floor"] = max(turn, body["floor"] - 1) if body.get("floor") else 0
            if is_land and can.get("sac_swarm"):
                big = sum(1 for c in yard if c.get("kind") == "land") >= 7 and body is not None
                new_creature(body["power"] if big else 1, {"Insect"}, False, token_ready(turn), kw=frozenset({"flying"}))["tapped"] = turn
            if not token and can.get("sac_szarel") and body is not None:
                other = max((c for c in creatures if c is not body), key=lambda c: (may_attack(c), strike_of(c)), default=None)
                if other is not None:
                    add_counters(other, strike_of(body))
            if not token and can.get("sac_exile") and table.library:
                perm.setdefault("pile", []).append(table.library.pop(0))
            if can.get("sac_feast") and body is not None:
                add_counters(body, 1)
                table.draw(1)
            if can.get("sac_juri") and body is not None:
                add_counters(body, 1)
            if can.get("sac_clue") and clue and body is not None:
                add_counters(body, 1)
            if can.get("sac_mazirek"):
                for c in list(creatures):
                    add_counters(c, 1)
            if can.get("sac_devil"):
                deal_one(1)
        if is_land:
            for _ in hive("land_titania"):
                make_tokens([(1, 5, frozenset({"Elemental"}), False, 3, frozenset())], turn)
            held = ((entry or {}).get("card") or {})
            if held.get("hatches") and hive_of(held).get("hatchery"):  # a counter for each turn it was tapped
                make_tokens([(max(0, turn - entry.get("came", turn)), 1, frozenset({"Insect"}), False, 1, frozenset({"flying"}))], turn)
            lands_to_yard([land], turn)

    def sacrifice_grows() -> None:
        for perm in hive("carmen_grow"):
            if perm["creature"] is not None:
                add_counters(perm["creature"], 1)
            gain_life(1)

    def sacrificed(creature: dict) -> None:
        owner = next((p for p in permanents if p["creature"] is creature), None)
        if owner is not None and "Legendary" in (owner["card"].get("type_line") or "") and hive("grima"):
            amass(2, "Orc", turn_now)
        for perm in hive("fleshtaker"):
            if perm["creature"] is not creature:
                gain_life(1)
                table.scry(1)
        if "Human" in creature.get("subtypes", ()):
            for perm in hive("torturer"):
                if perm["creature"] is not None and perm["creature"] is not creature:
                    add_counters(perm["creature"], 1)

    def give_up(creature: dict, turn: int) -> None:
        """Sacrifice a creature."""
        sacrificed(creature)
        token = bool(creature.get("token"))
        remove_creature(creature, turn)
        gave_up(turn, token=token)

    def give_up_permanent(perm: dict, turn: int) -> None:
        """Sacrifice a permanent."""
        if perm["creature"] is not None:
            sacrificed(perm["creature"])
        token = bool(perm["card"].get("is_token"))
        kill_permanent(perm, turn)
        gave_up(turn, token=token)

    def give_up_land(entry: dict, turn: int) -> None:
        table.battlefield.remove(entry)
        gave_up(turn, land=entry.get("card"), entry=entry, was_land=True)

    def must_sacrifice(turn: int, keep: dict | None = None) -> None:
        """Korvold: the thing least missed goes."""
        nonlocal junk_artifacts, clues
        spare = land_to_give_up()
        weak = min((c for c in creatures if c is not keep and c["token"] and strike_of(c) <= 2), key=strike_of, default=None)
        treasure_entry = next((e for e in table.battlefield if e.get("treasure")), None)
        if junk_artifacts:
            junk_artifacts -= 1
            gave_up(turn, token=True)
        elif weak is not None:
            give_up(weak, turn)
        elif treasure_entry is not None:
            table.battlefield.remove(treasure_entry)
            gave_up(turn, token=True)
        elif spare is not None:
            give_up_land(spare, turn)
        elif clues:
            clues -= 1
            gave_up(turn, token=True, clue=True)
        else:
            others = [p for p in permanents if p["creature"] is not keep and not p["commander"] and not p.get("emblem")]
            if others:
                give_up_permanent(min(others, key=lambda p: p["card"].get("mv", 0)), turn)
            else:
                lands = [e for e in table.battlefield if e["land"]]
                if lands:
                    give_up_land(lands[-1], turn)

    def offer_sacrifice(perm: dict, many: bool, turn: int) -> None:
        """"You may sacrifice another creature. If you do, draw": tokens and small creatures, when deaths pay off or
        cards are running short."""
        spare = [c for c in creatures if c is not perm["creature"] and not c.get("cmd") and (c["token"] or power_of(c) <= 2)]
        if not spare or not (len(table.hand) <= 2 or any(d["each"] or d["one"] for _, d in own_watchers())):
            return
        spare.sort(key=lambda c: (not c["token"], power_of(c)))
        for victim in spare[:8 if many else 1]:
            if victim in creatures:
                give_up(victim, turn)
                table.draw(1)

    bloods = [0]          # Blood tokens made (they are junk artifacts too)
    persisting = [0]      # the turn Dusk Legion Sergeant was cashed in
    bats_owed: list = []  # Vampires that died, for Timothar to bring back as Bats

    def vampire_deaths(dead: dict, turn: int, own: dict | None, theirs: bool) -> None:
        for item in equipment:  # Blade of the Bloodchief
            if item.get("bloodchief") and item["on"] is not None and item["on"] is not dead:
                add_counters(item["on"], 2 if "Vampire" in item["on"]["subtypes"] else 1)
        if theirs:
            return
        if "Vampire" in dead.get("subtypes", ()):
            if hive("crossway") and lost < 30:
                nonlocal_lost(2)
                table.draw(1)
            if own is not None and not own["card"].get("is_token") and any(p is not own for p in hive("timothar")):
                bats_owed.append(own["card"])
        if dead.get("clavileno"):
            table.draw(1)
            make_tokens([(1, 4, frozenset({"Vampire", "Demon"}), False, 3, frozenset({"flying"}))], turn)
            creatures[-1]["tapped"] = turn
        for item in dead.get("gear", ()):
            if item.get("heirloom"):
                kinds = dead.get("subtypes", set())
                found = next((c for c in table.library if c.get("creature") and kinds & set((c.get("profile") or {}).get("subtypes", ()))), None)
                if found is not None:
                    above = table.library[:table.library.index(found)]
                    del table.library[:len(above) + 1]
                    table.library.extend(above)
                    table.hand.append(found)

    def has_blessing() -> bool:
        """Ascend: ten permanents once, and the blessing is yours for the game."""
        if not blessing[0] and hive("ascend"):
            tokens_out = sum(1 for c in creatures if not any(p["creature"] is c for p in permanents))
            blessing[0] = len(table.battlefield) + len(permanents) + tokens_out + junk_artifacts >= 10
        return blessing[0]

    blessing = [False]

    def return_to_play(card: dict, turn: int) -> None:
        """A permanent card from your graveyard back onto the battlefield."""
        yard.remove(card)
        left_this_turn.append(card)
        deal_each(resolve(card, turn))

    def best_in_yard(fits) -> dict | None:
        found = [c for c in yard if c.get("permanent") and c.get("profile") and c.get("kind") != "land" and fits(c)]
        return max(found, key=castable_value, default=None)

    def choir_call(turn: int) -> None:
        if len({power_of(c) for c in creatures}) >= 3 and (card := best_in_yard(lambda c: c.get("mv", 0) <= 3)) is not None:
            return_to_play(card, turn)

    def vampire_attack(turn: int, attackers: list, sources: list) -> list:
        """Triggers on attacking, and the mana spent before blocks."""
        if not attackers:
            return sources
        if hive("clavileno"):
            chosen = max((c for c in attackers if "Vampire" in c["subtypes"] and "Demon" not in c["subtypes"] and not c.get("clavileno")), key=power_of, default=None)
            if chosen is not None:
                chosen["subtypes"], chosen["clavileno"] = set(chosen["subtypes"]) | {"Demon"}, True
        for perm in hive("carmen_back"):
            body = perm["creature"]
            if body is not None and any(c is body for c in attackers) and (card := best_in_yard(lambda c: c.get("mv", 0) <= power_of(body))) is not None:
                return_to_play(card, turn)
        for perm in hive("choir"):
            if any(c is perm["creature"] for c in attackers):
                choir_call(turn)
        for perm in hive("vault"):
            if len(attackers) >= 2 and perm.get("used_at") != turn and (paid := _pay(sources, {"W": 1, "B": 1}, 4)) is not None:
                sources, perm["used_at"] = paid, turn
                for c in attackers:
                    c["vaulted"] = turn
        for perm in hive("sergeant"):  # persist for the others before they run into blockers
            at_risk = [c for c in attackers if "Vampire" in c["subtypes"] and c is not perm["creature"] and any(p["creature"] is c and not p["card"].get("is_token") for p in permanents)]
            if len(at_risk) >= 2 and BLOCKS and _blockers_at(turn)[0] and perm in permanents and (paid := _pay(sources, {"B": 1}, 2)) is not None:
                sources, persisting[0] = paid, turn
                if perm["creature"] in attackers:
                    attackers.remove(perm["creature"])
                give_up_permanent(perm, turn)
        return sources

    def vampire_end(turn: int, sources: list) -> list:
        while bats_owed and (paid := _pay(sources, {}, 1)) is not None:
            card = bats_owed.pop()
            if card in yard:
                sources = paid
                yard.remove(card)
                make_tokens([(1, 1, frozenset({"Bat"}), False, 1, frozenset({"flying"}))], turn)
                creatures[-1]["bat_card"] = card
        bats_owed.clear()
        swung = sum(1 for c in creatures if c.get("swung") == turn)
        for perm in hive("windbrisk"):
            card = perm.get("hidden")
            if card is not None and swung >= 3 and (paid := _pay(sources, {"W": 1}, 0)) is not None:
                sources, perm["hidden"] = paid, None
                if card.get("profile"):
                    free_cast(card, turn)
                else:
                    table.hand.append(card)
        for _ in hive("aclazotz"):
            tokens = sorted((c for c in creatures if c["token"]), key=power_of, reverse=True)
            victim = min((c for c in creatures if "Demon" not in c["subtypes"] and not c.get("cmd")), key=lambda c: (not c.get("clavileno"), power_of(c)), default=None)
            best = next((c for c in tokens if c is not victim), None)
            if victim is not None and best is not None and power_of(best) > power_of(victim):
                give_up(victim, turn)
                make_tokens([(1, best["power"], frozenset(best["subtypes"]), best["ds"], best["tough"], frozenset(best["kw"]))], turn)
        return sources

    def vampire_moves(turn: int, sources: list) -> list:
        for perm in hive("glass_heart"):
            if bloods[0] >= 13 and junk_artifacts >= 13 and (paid := _pay(sources, {"B": 2}, 0)) is not None:
                sources = paid
                spend_junk(13)
                give_up_permanent(perm, turn)
                deal_each(13)
                gain_life(13)
        for perm in hive("estate"):
            vamps = sum(1 for c in creatures if "Vampire" in c["subtypes"])
            if perm.get("used_at") != turn and (paid := _pay(sources, {}, max(0, 5 - vamps))) is not None:
                sources, perm["used_at"] = paid, turn
                apply_effects(_boosted({**_effects_in(""), "junk": 1, "blood_made": 1}, False), turn, None)
        for perm in hive("divinity"):
            while (target := max((c for c in creatures if popular("creature").capitalize() in c["subtypes"] and "indestructible" not in c["kw"]), key=power_of, default=None)) is not None:
                paid = _pay(sources, {"W": 1}, 2)
                if paid is None:
                    break
                sources = paid
                target["kw"] = frozenset(target["kw"]) | {"indestructible"}
        for card in [c for c in yard if hive_of(c).get("oathsworn")]:
            if gained > gained_before[0] and (paid := pay_from_yard(card, sources)) is not None:
                sources = cast_from_yard(card, turn, sources, paid)
        return sources

    def spend_junk(n: int) -> None:
        nonlocal junk_artifacts
        for _ in range(min(n, junk_artifacts)):
            junk_artifacts -= 1
            gave_up(turn_now, token=True)

    def comes_back(perm: dict) -> bool:
        """Whether a creature card that is dying returns at the next end step (Avacyn), counting herself."""
        return (perm["creature"] is not None and not perm["card"].get("is_token")
                and any(p["profile"]["returns_dead"] for p in permanents))

    def kill_permanent(perm: dict, turn: int, watchers: list | None = None, exiled: bool = False, back: bool | None = None) -> None:
        nonlocal commander_cast, commander_tax, commander_in_hand
        watchers = death_watchers() if watchers is None else watchers
        back = not exiled and (comes_back(perm) if back is None else back)
        permanents.remove(perm)
        dead = perm["creature"]
        if not exiled and dead is not None and any(item.get("orb") and item["on"] is dead for item in equipment):  # Resurrection Orb: back at the end step
            back = not perm["card"].get("is_token")
        if not exiled and dead is not None and dead.get("rebuild") == turn:  # Cryptek
            back = not perm["card"].get("is_token")
        if dead is not None and dead in creatures:
            creatures.remove(dead)
        if perm["profile"]["hive"].get("leave_draw") and dead is not None:  # Bloodtracker
            table.draw(dead["counters"])
        if dead is not None and turn == persisting[0] and "Vampire" in dead["subtypes"] and not perm["card"].get("is_token") and not perm["profile"]["revive"]:
            perm["profile"] = {**perm["profile"], "revive": {"times": 1, "clean": "minus", "delay": False, "counter": -1, "tapped": False, "stun": 0}}
        for item in equipment:
            if dead is not None and item["on"] is dead:
                dead.setdefault("gear", []).append(item)
                item["on"] = None
        on_battlefield.difference_update(_name_keys(perm["card"].get("name", "")))
        artifact_left(perm["card"])
        if perm["creature"] is not None:
            turtle_left(perm)
        if perm["profile"]["hive"].get("psycho"):  # it sees itself go
            deal_one(1)
            gain_life(1)
        if hive("defense"):  # Resourceful Defense: its counters go to another of yours
            moving = (perm["creature"] or {}).get("counters", 0) + perm.get("charge", 0)
            heir = max((c for c in creatures if c is not perm["creature"]), key=power_of, default=None)
            if moving and heir is not None:
                add_counters(heir, moving)
        goes = perm["profile"]["dies_to"] if (not exiled or perm["profile"]["dies_to"] == "library3") else None
        revive = perm["profile"]["revive"]
        if (not revive and dead is not None and "flying" not in dead["kw"] and not exiled
                and any(p["profile"]["winged_return"] for p in permanents)):  # Luminous Broodmoth
            revive = {"times": 1, "clean": None, "delay": False, "flying": True, "counter": 0, "tapped": False, "stun": 0}
        times = came_back.pop(id(perm["card"]), 0)  # how often this one has already come back; a card that stays dead starts over
        if (revive and not back and not exiled and dead is not None and not perm["card"].get("is_token") and not perm["commander"]
                and times < revive["times"]
                and not (revive["clean"] == "minus" and dead.get("minus")) and not (revive["clean"] == "plus" and dead["counters"] > 0)
                and not (revive["clean"] == "any" and (dead["counters"] or dead.get("minus") or dead.get("floor", 0) > turn))):  # stun counters are counters
            came_back[id(perm["card"])] = times + 1
        else:
            revive = None
        if dead is not None and dead.get("immortal") and not exiled and not perm["card"].get("is_token"):  # Gift of Immortality
            revive = {"times": 99, "clean": None, "delay": False, "counter": 0, "tapped": False, "stun": 0, "gift": True}
        if goes == "land":  # Ojer: turns over into a land instead of leaving
            table.battlefield.append({"makes": set(perm["card"].get("devo", {})), "amount": 1, "ready_turn": turn + 1, "land": True,
                                      "temple": perm["card"] if (perm["profile"]["back"] or {}).get("turns_back") else None,
                                      "needs": (perm["profile"]["back"] or {}).get("turns_back")})
        elif back:
            returning.append(perm["card"])
        elif revive:  # persist, undying: it comes straight back after its own death triggers have gone off
            if revive["delay"]:
                returning.append(perm["card"])
        elif perm["commander"]:
            if goes == "hand":
                commander_cast, commander_in_hand = None, True
            else:
                commander_cast, commander_tax = None, commander_tax + 2  # back to the command zone; recasting costs {2} more
                commander_in_hand = False
        elif goes == "hand":
            table.hand.append(perm["card"])
        elif goes == "bottom":
            table.library.append(perm["card"])
        elif goes == "library3":  # third from the top: drawn again in three turns
            table.library.insert(min(2, len(table.library)), perm["card"])
        elif not exiled and not perm["card"].get("is_token"):
            yard.append(perm["card"])
        refresh()
        if goes == "land":
            land_entered(turn)
        if dead is not None and not exiled:
            creature_died(dead, turn, watchers, perm)
        if revive and not revive["delay"]:
            deal_each(resolve(perm["card"], turn))
            again = next((p for p in reversed(permanents) if p["card"] is perm["card"]), None)
            made = again["creature"] if again else None
            if made is not None:
                if revive.get("gift"):
                    made["immortal"], made["enchanted"] = True, True
                    if perm["commander"]:
                        made["cmd"] = True
                if revive.get("flying"):
                    made["kw"] = frozenset(made["kw"]) | {"flying"}
                if revive["counter"] > 0:
                    made["counters"] += revive["counter"]
                elif revive["counter"] < 0:
                    made["minus"] = 1
                    made["tough"] = max(0, made["tough"] - 1)
                if revive["tapped"] or revive["stun"]:
                    made["floor"] = turn + 1 + revive["stun"]
                    made["ready"] = max(made["ready"], made["floor"])

    def remove_creature(creature: dict, turn: int, exiled: bool = False) -> None:
        """A creature leaves the battlefield, whether it is a card or a token."""
        perm = next((p for p in permanents if p["creature"] is creature), None)
        if perm:
            kill_permanent(perm, turn, exiled=exiled)
            return
        if creature not in creatures:
            return
        creatures.remove(creature)
        for item in equipment:
            if item["on"] is creature:
                creature.setdefault("gear", []).append(item)
                item["on"] = None
        if not exiled:
            creature_died(creature, turn, death_watchers())

    def wipe_board(turn: int) -> None:
        watchers = death_watchers()  # everything dies at once, so each still sees the others
        tough = [c for c in creatures if "indestructible" in keywords_of(c)]  # what a wipe cannot destroy stays
        tokens = [c for c in creatures if all(p["creature"] is not c for p in permanents) and not any(c is x for x in tough)]
        dying = [p for p in permanents if (p["creature"] is not None or p["card"].get("creature") or p["profile"]["aura"])
                 and not any(p["creature"] is x for x in tough)]
        saved = [comes_back(p) for p in dying]  # decided before any of them is gone
        there = [c for c in creatures if not any(c is x for x in tough)]
        for perm, back in zip(dying, saved):
            kill_permanent(perm, turn, watchers, back=back)
        creatures[:] = [c for c in creatures if not any(c is x for x in there)]  # tokens go too; what the deaths made stays
        for item in equipment:
            item["on"] = None
        for token in tokens:
            creature_died(token, turn, watchers)
        refresh()

    def token_ready(turn: int) -> int:
        return turn if hasty_all() else turn + 1

    def station_up(group: list, turn: int) -> list:
        """Spacecraft: tap creatures to charge them. Creatures that just arrived do it for free; attackers only to finish the job, when the
        Spacecraft is worth what they would have dealt in a couple of turns. Charged enough, it is a creature for good."""
        group = list(group)
        for car in [v for v in vehicles if v.get("station")]:
            need = car["station"] - car["charge"]
            for c in sorted([c for c in creatures if c["ready"] > turn and c.get("tapped") != turn and not c.get("away")], key=power_of, reverse=True):
                if need <= 0:
                    break
                c["tapped"] = turn
                car["charge"] += power_of(c) + len(hive("charge_plus"))
                need -= power_of(c)
            if need > 0:
                pool = sorted(group, key=power_of, reverse=True)
                used, got = [], 0
                for c in pool:
                    if got >= need:
                        break
                    used.append(c)
                    got += power_of(c)
                lost = sum(power_of(c) for c in used)
                if got >= need and lost <= 2 * power_of(car):
                    for c in used:
                        c["tapped"] = turn
                    car["charge"] += got + len(hive("charge_plus"))
                    group = [c for c in group if not any(c is x for x in used)]
                    need -= got
            if need <= 0:
                vehicles.remove(car)
                car["station"] = 0
                creatures.append(car)
                perm = next((p for p in permanents if p.get("vehicle") is car), None)
                if perm is not None:
                    perm["creature"] = car
                    perm["vehicle"] = None
                if car["ready"] <= turn and may_attack(car):
                    group.append(car)
        return group

    def crew_vehicles(group: list, turn: int, asleep: list) -> list:
        """Crews each Vehicle that is ready when that adds damage: creatures that can't attack this turn (just arrived) crew for
        free, then the weakest attackers, as many as it takes. Crewed, the Vehicle attacks in their place."""
        group = list(group)
        for car in sorted([v for v in vehicles if not v.get("station")], key=power_of, reverse=True):
            if car["ready"] > turn or car.get("crewed") == turn or not may_attack(car):
                continue
            need = car["vehicle"]
            free = [c for c in creatures if c["ready"] > turn and c.get("tapped") != turn and not c.get("away")]
            spare = sorted(free, key=power_of, reverse=True)
            used, total = [], 0
            for c in spare:  # the free crew, biggest first
                if total >= need:
                    break
                used.append(c)
                total += max(1, power_of(c))
            pool = sorted(group, key=power_of)
            lost = 0
            while total < need and pool:  # then the weakest attackers
                c = pool.pop(0)
                used.append(c)
                total += max(1, power_of(c))
                lost += dealt_hint(c)
            if total < need or power_of(car) <= lost:
                continue
            for c in used:
                c["tapped"] = turn
            group = [c for c in group if not any(c is x for x in used)]
            car["crewed"] = turn
            car["crews"] = car.get("crews", 0) + 1
            creatures.append(car)
            perm = next((p for p in permanents if p.get("vehicle") is car), None)
            if perm is not None:
                perm["creature"] = car
            group.append(car)
        return group

    def dealt_hint(c: dict) -> int:
        """What an attacker was going to deal, before the pumps of this turn are known."""
        return power_of(c)

    def wake(c: dict, turn: int) -> None:
        """Haste lets it attack now, but not one that came in tapped (or stunned) and hasn't untapped yet."""
        c["ready"] = max(c.get("floor", 0), min(c["ready"], turn))

    def boost_count(c: dict, term: dict) -> int:
        """How many of one thing a self-boosting creature counts (never itself when the line says "other")."""
        words, own = set(term["words"]), c.get("card") or {}
        own_types = {w.lower() for w in re.findall(r"[A-Za-z]+", own.get("type_line") or "")} | {s.lower() for s in c["subtypes"]}
        if term["words"] == ["attached"]:
            return sum(1 for item in equipment if item["on"] is c)
        if term["yard"]:
            if words == {"__types__"}:
                return yard_types()
            if "permanent" in words:  # Descend: permanent cards in the graveyard
                return sum(1 for x in yard if not (type_words(x) & {"instant", "sorcery"}))
            return sum(1 for x in yard if words & type_words(x))
        land_words = {"land", "mountain", "island", "swamp", "forest", "plain"}
        everything = "permanent" in words
        total = 0
        if everything or words & land_words:
            total += sum(1 for p in table.battlefield if p["land"] and (not term["basic"] or p.get("basic")) and (not term["snow"] or p.get("snow"))
                         and (everything or "land" in words or words & p.get("types", set())))
        if everything and term["snow"]:
            total += sum(1 for p in permanents if "Snow" in (p["card"].get("type_line") or "") and not p["creature"])
            total += sum(1 for x in creatures if "Snow" in ((x.get("card") or {}).get("type_line") or ""))
        elif "artifact" in words or (not everything and not words & land_words):
            both = "artifact" in words and len(words) > 1  # "creature and/or artifact": an artifact creature is counted once
            if "artifact" in words:
                total += artifact_count()
            rest = words - {"artifact"}
            if rest:  # a creature type, or creatures themselves
                total += sum(1 for x in creatures if ("creature" in rest or rest & {s.lower() for s in x["subtypes"]})
                             and (not term["legend"] or "Legendary" in ((x.get("card") or {}).get("type_line") or ""))
                             and not (both and ("Artifact" in x["subtypes"] or "Artifact" in ((x.get("card") or {}).get("type_line") or ""))))
        if term["other"] and (words & own_types or everything and (not term["snow"] or "snow" in own_types)):
            total -= 1
        return max(0, total)

    def self_boost_of(c: dict) -> tuple[int, int]:
        """The power and toughness a creature gives itself from what is in play, what it counts, or the turn."""
        dp = dt = 0
        for rule in c["self_boost"]:
            if rule.get("attack") and c.get("swung") != turn_now:
                continue  # "whenever ~ attacks, it gets +1/+1": only while it swings
            cond = rule.get("cond")
            if cond is not None and cond["kind"] == "always":
                times = 1
            elif cond is not None and cond["kind"] == "greatest":
                times = max((x["power"] + x["counters"] + x["bonus"] for x in creatures), default=0)
            elif cond is not None and cond["kind"] == "artifact_mv":
                times = max((p["card"].get("mv", 0) for p in permanents if "Artifact" in (p["card"].get("type_line") or "") and p["creature"] is not c), default=0)
            elif cond is not None and cond["kind"] == "swarm":
                times = int(sum(1 for x in creatures if x.get("swung") == turn_now) >= cond["n"])
            elif cond is not None and cond["kind"] == "big":
                times = int(any(x["power"] + x["counters"] + x["bonus"] >= cond["n"] for x in creatures if x is not c))
            elif cond is None:
                times = sum(boost_count(c, term) for term in rule["each"])
            elif cond["kind"] == "count":
                times = int(boost_count(c, cond["term"]) >= cond["n"])
            elif cond["kind"] == "life":
                times = int(life_banked + gained - lost >= cond["n"])
            elif cond["kind"] == "yard":
                times = int(len(yard) >= cond["n"])
            elif cond["kind"] == "spells":
                times = int(spells_this_turn >= cond["n"])
            else:
                times = int(any(x["counters"] > 0 for x in creatures))
            dp += rule["a"] * times
            dt += rule["b"] * times
        return dp, dt

    def power_of(c: dict) -> int:
        bonus = c["bonus"] + c["counters"] + c.get("temp", 0) - c.get("minus", 0)  # -1/-1 counters (persist)
        bonus += sum(n for n, who, skip in boosts if (skip is None or skip["creature"] is not c) and is_one_of(c, who))
        if c.get("grows"):  # bigger with what is in the graveyard (Coram; "+1/+1 for each creature card")
            dead = [x["profile"]["power"] for x in yard if x.get("creature") and x.get("profile")]
            bonus += max(dead, default=0) if c["grows"] == "greatest" else len(dead)
        base = c["base"][0] if c.get("base") else c["power"]
        if c.get("cda") == "lands":
            base += sum(1 for p in table.battlefield if p["land"])
            if hive("ashaya"):
                base += sum(1 for x in creatures if not x["token"])
        if hive("yard_sevens") and any(p["creature"] is c for p in hive("yard_sevens")):
            bonus += 2 * (len(yard) // 7)
        if hive("fili") and has_story():
            bonus += 1
        if c.get("cda") == "domain":
            base = len({w for e in table.battlefield if e["land"] for w in e.get("types", ()) if w in ("plains", "island", "swamp", "mountain", "forest")})
        if c.get("cda") == "hand":
            base += len(table.hand)
        if c.get("foe_types"):  # Nighthawk Scavenger: one type for each of the first few cards put there
            base = 1 + min(foe_yard[0], 4)
        if c.get("art_size"):  # Uthros Research Craft
            base += artifact_count()
        if c.get("cda") == "all_yards":
            base += len(yard) + foe_yard[0]
        if c.get("cda") == "foe_yards":
            base += foe_yard[0]
        if c.get("cda") == "artifacts":  # Urza's Saga's Construct: +1/+1 for each artifact you control (itself too)
            base += artifact_count()
        if c.get("self_boost"):
            bonus += self_boost_of(c)[0]
        bonus += sum(p["profile"]["life_anthem"][1] for p in permanents if p["profile"]["life_anthem"] and life_banked + gained - lost >= p["profile"]["life_anthem"][0])
        return max(0, base + bonus) * (2 if c["ds"] else 1)

    def is_one_of(c: dict, who: tuple | None) -> bool:
        """Whether a creature is among those a boost names."""
        if who is None:
            return True
        kind = who[0]
        card = c.get("card") or {}
        if kind == "subtype":
            return bool(who[1] & c["subtypes"])
        if kind == "not_subtype":
            return who[1] not in c["subtypes"]
        if kind == "nontoken":
            return not c["token"]
        if kind == "token":
            return bool(c["token"])
        if kind == "commander":
            return bool(c.get("cmd"))
        if kind == "equipped":
            return any(item["on"] is c for item in equipment)
        if kind == "counter":
            return c["counters"] > 0
        if kind in ("legendary", "nonlegendary"):
            return ("Legendary" in (card.get("type_line") or "")) == (kind == "legendary")
        if kind == "never":
            return False
        if kind == "flying":
            return "flying" in keywords_of(c)
        # colors: a token's aren't recorded, so it counts as the deck's one color, or as colorless when it is an artifact
        colors = set(card.get("devo") or {}) if card else set() if "Artifact" in c["subtypes"] else (
            set(deck_colors) if len(deck_colors) == 1 else {"?"})
        if kind == "color":
            return who[1] in colors
        if kind == "not_color":
            return who[1] not in colors
        if kind == "multicolored":
            return len(colors) > 1
        return not colors  # colorless

    def attack_met(needs: tuple, body: dict, attackers: list) -> bool:
        kind = needs[0]
        if kind == "attackers":
            return len(attackers) >= needs[1]
        if kind == "big":
            return any(power_of(c) // (2 if c["ds"] else 1) >= needs[1] for c in creatures)
        if kind == "own_power":
            return power_of(body) // (2 if body["ds"] else 1) >= needs[1]
        if kind == "counter":
            return any(c["counters"] for c in creatures)
        if kind == "pack":
            return sum(power_of(c) // (2 if c["ds"] else 1) for c in attackers) >= needs[1]
        if kind == "artifact":
            return any("Artifact" in (c.get("type_line") or "") for c in cast_this_turn)
        return False

    def quicken(c: dict) -> None:
        """Haste that only some creatures get."""
        if any(is_one_of(c, who) for who in hasty):
            wake(c, turn_now)

    def attach(item: dict, creature: dict, turn: int) -> None:
        if item.get("on") is creature:
            return
        detach(item)
        creature["bonus"] += item["bonus"]
        item["on"] = creature
        item["gave_ds"] = False
        if item["double"] and not creature["ds"]:
            creature["ds"] = item["gave_ds"] = True
        if item.get("base"):
            creature["base"] = item["base"]
        if item["haste"]:
            wake(creature, turn)

    def detach(item: dict) -> None:
        """Take an Equipment off the creature wearing it, and with it what it gave."""
        holder = item.get("on")
        if holder is None:
            return
        item["on"] = None
        others = [x for x in equipment if x["on"] is holder]
        holder["bonus"] -= item["bonus"]
        if item.pop("gave_ds", False):
            heir = next((x for x in others if x["double"]), None)
            if heir:
                heir["gave_ds"] = True
            else:
                holder["ds"] = False
        if item.get("base"):
            holder["base"] = next((x["base"] for x in others if x.get("base")), None)

    def gear_carrier(turn: int):
        """Who should wear the Equipment: in a deck built around it (6 or more), the commander when it can attack."""
        if voltron:
            boss = next((c for c in creatures if c.get("cmd") and c["ready"] <= turn), None)
            if boss:
                return boss
        return best_carrier(turn)

    def staffed(creature: dict) -> int:
        """How many more times the creature's own triggers go off: a Wizard's Staff on it."""
        cloud = int(any(p["creature"] is creature for p in hive("cloud_double")) and any(item["on"] is creature for item in equipment))
        return sum(1 for item in equipment if item.get("trigger_double") and item["on"] is creature) + cloud

    def trigger_carrier(turn: int):
        """The creature a trigger doubler belongs on: one that attacks and has something to trigger."""
        keyed = [p["creature"] for p in permanents if p["creature"] is not None and p["profile"]["on_attack"] and p["creature"]["ready"] <= turn]
        return max(keyed, key=power_of, default=None)

    def equip_price(item: dict, creature: dict) -> int:
        price = item["legend"] if item.get("legend") is not None and creature.get("cmd") else item["equip"]
        price = max(0, price - power_of(creature)) if item.get("less_power") else price
        if hive("free_equip") and artifact_count() >= 3:
            return 0
        price -= 2 * sum(1 for p in hive("cheap_equip") if p["creature"] is creature)
        if "hojo" not in used_this_turn:
            price -= 2 * len(hive("hojo_less"))
        return max(0, price)

    def may_target(c: dict, only: str, turn: int) -> bool:
        if only == "entered":
            return c["born"] == turn
        card = commander if c.get("cmd") else c.get("card")
        return bool(card) and ("Legendary" in (card.get("type_line") or "")) == (only == "legendary")

    def best_carrier(turn: int):
        able = [c for c in creatures if c["ready"] <= turn]
        pool = able or creatures
        return max(pool, key=lambda c: (may_attack(c), strike_of(c))) if pool else None

    def perm_count(word: str) -> int:
        """The permanents you control that "for each ..." names: multicolored or colorless ones, or by card type or subtype (Gate, Shrine, Elf)."""
        word = word.lower()
        word = word[:-1] if word.endswith("s") and not word.endswith("ss") else word
        many, none = word.startswith("multicolored"), word.startswith("colorless")
        word = word.split()[-1] if (many or none) and " " in word else word
        total = 0
        for p in permanents:
            if p.get("emblem"):
                continue
            colors = sum(1 for v in (p["card"].get("devo") or {}).values() if v)
            if many:
                total += colors >= 2
            elif none:
                total += colors == 0
            else:
                total += word in {w.lower() for w in re.findall(r"[A-Za-z]+", p["card"].get("type_line") or "")}
        total += sum(1 for c in creatures if c["token"] and (word in {x.lower() for x in c["subtypes"]} or word == "creature"))
        total += sum(1 for x in table.battlefield if x["land"] and (word == "land" or word in {t.lower() for t in x.get("types", ())}))
        return total

    def scaling_value(kind: tuple) -> int:
        what, arg = kind
        if what == "treasures":
            return sum(1 for x in table.battlefield if x.get("once") and not x.get("spawn"))
        if what == "devotion":
            return devotion_to(arg)
        if what == "creatures":
            return max(0, len(creatures) + arg)
        if what == "greatest_power":
            return max((power_of(c) for c in creatures), default=0)
        if what == "perm":
            return perm_count(arg)
        if what == "artifacts":
            return artifact_count()
        if what == "lands":
            return sum(1 for x in table.battlefield if x["land"])
        if what == "type":
            return sum(1 for c in creatures if arg in c["subtypes"])
        if what == "yard":
            if arg == "instant":
                return sum(1 for c in yard if re.search(r"Instant|Sorcery", c.get("type_line") or ""))
            return sum(1 for c in yard if c.get("kind") != "land" and not c.get("creature"))
        return sum(power_of(c) for c in creatures)

    def return_returning(turn: int) -> None:
        """Bring back what was waiting for an end step."""
        nonlocal commander_cast
        cards = returning[:]
        returning.clear()
        for card in cards:
            if card is commander:
                commander_cast = commander_cast or turn
            deal_each(resolve(card, turn))

    def attach_best(creature: dict, turn: int) -> None:
        free = [item for item in equipment if item["on"] is None]
        if free:
            attach(max(free, key=lambda item: (item["bonus"], item["double"])), creature, turn)

    def resolve(card: dict, turn: int, creature: dict | None = None) -> int:
        """Apply a cast card's effects; returns damage dealt right now. `creature`: one already put onto the battlefield."""
        if loki_card[0] is card:  # Lady Loki
            loki_card[0] = None
            found = exile_until_nonland()
            if found is not None:
                deal_each(abs(card.get("mv", 0) - found.get("mv", 0)))
                free_cast(found, turn)
            return 0
        nonlocal extra_combat_once, lost
        profile = card["profile"]
        if profile["x_use"] and card.get("_x"):
            profile = _with_x(profile, card["_x"])
        chosen_kind = None
        if profile["chosen_anthem"] or profile["is_chosen_type"]:  # "choose a creature type" as it enters: the one most of the deck's creatures share
            chosen_kind = popular("creature").capitalize() or None
            if chosen_kind and profile["chosen_anthem"]:
                profile = {**profile, "tribe_anthem": (chosen_kind, profile["chosen_anthem"])}
        if card.get("_squad"):
            many, card = card["_squad"], {**card, "_squad": 0}
            for _ in range(min(many, 6)):
                deal_each(resolve({**card, "is_token": True}, turn))
            made_tokens(min(many, 6), creature=profile["creature"])
        if card["permanent"] and from_yard(card):  # River Kelpie
            for _ in range(len(hive("kelpie")) + int(bool(profile["hive"].get("kelpie")))):
                table.draw(1)
        if card["permanent"]:   # a spell that has resolved is spent: it does not stay "out" for a combo to count again
            on_battlefield.update(_name_keys(card.get("name", "")))
        gain = 0
        if card["permanent"]:
            permanents.append({"card": card, "profile": profile, "creature": creature, "commander": card is commander,
                               "drew_at": (turn, table.drawn), "prepared": bool(profile["prepare"]) and "enters" in profile["prepare_when"]})
            if profile["pages"] == "commander" and profile["hive"].get("page_start"):
                permanents[-1]["story"] = 1
            if profile["hive"].get("door") or profile["hive"].get("reflections"):
                permanents[-1]["chosen"] = popular("creature").capitalize() or None
            if isinstance(profile["hive"].get("enter_charge"), int):
                put_charge(permanents[-1], profile["hive"]["enter_charge"])
            if not profile["creature"]:
                put_charge(permanents[-1], sunburst_of(card, profile))
            if profile["copy_self"] and not card.get("is_token"):
                for _ in range(profile["copy_self"]):
                    deal_each(resolve({**card, "is_token": True}, turn))
            if card is commander:
                turn_page()
            refresh()  # before anything enters, so a haste or anthem permanent already counts for its own tokens
            if profile["global_haste"]:  # what came in earlier this turn can attack now
                for c in creatures:
                    wake(c, turn)
            if "Artifact" in (card.get("type_line") or "") and not card.get("is_token"):
                artifact_entered(turn, creature=bool(profile["creature"]), arriving=permanents[-1], card=card)
            if "Enchantment" in (card.get("type_line") or "") and not card.get("is_token"):
                enchantment_entered(turn)
        # what a permanent does on entering is a triggered ability, which Yarok-style doublers repeat
        kinds = {w.lower() for w in (card.get("type_line") or "").split("—")[0].split()}
        times = 1 + extra_triggers("etb", kinds) if card["permanent"] else 1
        if card.get("draw"):  # an enters-the-battlefield or spell draw on a card the clock casts for its damage
            table.start(card["draw"], times)
        if card.get("draw_if") and times and turn_cond_holds(card["draw_if"]["cond"], turn):  # "if you control a creature with power 4 or greater, draw a card"
            table.start({"net": card["draw_if"]["net"], "engine": False}, times)
        if (profile["crew"] or profile["station"]) and card["permanent"]:
            # a Vehicle isn't a creature until it is crewed: it waits here, out of every count of your creatures, with the
            # same size and rules as a creature so the attack can use it (crew_vehicles)
            car = {"power": profile["power"], "subtypes": set(profile["subtypes"]), "ds": profile["double_strike"], "ready": turn + 1, "bonus": 0,
                   "counters": 0, "token": False, "decayed": False, "tough": profile["toughness"], "kw": profile["keywords"], "born": turn,
                   "vehicle": profile["crew"], "station": profile["station"], "charge": 0, "card": card, "lifelink": profile["lifelink"], "haste": False, "flash": False,
                   "art_size": profile["hive"].get("art_size")}
            vehicles.append(car)
            permanents[-1]["vehicle"] = car
        if profile["creature"]:
            turn_card_red[0] = profile["red"]
            entering_card[0] = card
            made = new_creature(profile["power"], profile["subtypes"], profile["double_strike"],
                                turn if (profile["haste"] or hasty_all()) else turn + 1, token=bool(card.get("is_token")),
                                tough=profile["toughness"], kw=profile["keywords"])
            made["card"] = card
            if chosen_kind and profile["is_chosen_type"]:  # "~ is the chosen type in addition to its other types"
                made["subtypes"].add(chosen_kind)
            if profile["self_boost"]:
                made["self_boost"] = profile["self_boost"]
            if profile["cda"]:
                made["cda"] = profile["cda"]
                made["power"] = made["tough"] = 0
            made["sick"] = made["ready"]
            if profile["hive"].get("ghast_haste") and damage >= LIFE - 10:
                made["ready"] = turn
            if profile["hive"].get("foe_types"):
                made["foe_types"] = True
            for key in ("needs_artifacts", "territorial"):
                if profile["hive"].get(key):
                    made[key] = profile["hive"][key]
            if profile["hive"].get("riot"):
                add_counters(made, 1)
            add_counters(made, sunburst_of(card, profile))
            if profile["hive"].get("cannoneer"):
                add_counters(made, 1)
                made["slips"] = turn
            if from_yard(card):  # Kotis grows; an escaped creature brings its counters
                for perm in hive("kotis_grow"):
                    if perm["creature"] is not None:
                        add_counters(perm["creature"], 2)
                if profile["hive"].get("escape_counters"):
                    add_counters(made, profile["hive"]["escape_counters"])
            if profile["enters_tapped"]:  # tapped, so no attack this turn even with haste; each stun counter costs an untap
                made["floor"] = turn + 1 + profile["stun"]
                made["ready"] = max(made["ready"], made["floor"])
                made["stays"] = profile["stun"] >= 99
            quicken(made)
            if profile["reflect"]:
                made["reflect"] = profile["reflect"]
            made["grows"] = profile["self_scaling"]
            if card is commander:
                made["cmd"] = True
            made["lifelink"] = profile["lifelink"]
            made["haste"], made["flash"] = profile["haste"], profile["flash"]
            if card["permanent"]:
                permanents[-1]["creature"] = made
                if "Legendary" in (card.get("type_line") or ""):
                    for item in equipment:
                        if item.get("hero_blade"):
                            attach(item, made, turn)
                if profile["hive"].get("choir"):
                    choir_call(turn)
                if profile["hive"].get("titan"):
                    titan_draw(made)
                if hive("coin") and not card.get("is_token"):  # artifact mana is spent first
                    ready = sum(e["amount"] for e in table.battlefield if (e.get("artifact") or e.get("treasure")) and e["ready_turn"] <= turn)
                    add_counters(made, min(ready, card.get("mv", 0)))
                if profile["hive"].get("shield_counter"):
                    made["shields"] = 1
                if "Dragon" in made["subtypes"] and not card.get("is_token") and any(e.get("dragon_haste") for e in table.battlefield):
                    wake(made, turn)
                if profile["hive"].get("died_counter") and deaths_turn:
                    add_counters(made, 1)
                if profile["hive"].get("double_enter"):  # Voracious Hydra's other mode
                    add_counters(made, made["counters"])
                if profile["hive"].get("death_counters"):
                    add_counters(made, deaths_turn)
                if profile["hive"].get("turn_flyer"):
                    made["kw"] = frozenset(made["kw"]) | {"flying"}
                if profile["hive"].get("automaton_gear"):
                    gear_onto(made, turn, True)
                for held in [h for h in pending_gear if h[0] is card]:
                    pending_gear.remove(held)
                    gear_onto(made, turn, held[1])
                if profile["hive"].get("kang_prime") and (found := exile_until_nonland()) is not None:
                    suspend(found)
                kicks = card.get("_kicks", 0)
                if kicks and profile["hive"].get("kick_counters"):
                    add_counters(made, kicks)
                if kicks and profile["hive"].get("kick_ping"):
                    for _ in range(min(kicks, len(standing()) or 3)):
                        deal_one(power_of(made))
            add_counters(made, profile["enters_counters"])
            for scaled_in in profile["enters_scaled"]:
                if scaled_in.get("spent"):
                    add_counters(made, card["mv"])
                elif scaled_in["term"] is None:  # Converge: a color for each kind of mana the lands make, at most one per mana paid
                    hues = {col for p in table.battlefield for col in p["makes"] if col in "WUBRG"}
                    add_counters(made, scaled_in["per"] * min(len(hues), card["mv"]))
                else:
                    add_counters(made, scaled_in["per"] * boost_count(made, scaled_in["term"]))
            if profile["attach_equipment"]:
                attach_best(made, turn)
            turn_card_red[0] = mono_red
        own_body = permanents[-1]["creature"] if card["permanent"] and permanents else creature
        if profile.get("etb_gate") and not any(profile["etb_gate"] in c["subtypes"] for c in creatures if c is not own_body):
            make_tokens([], turn)
        else:
            make_tokens(profile["tokens"] * times, turn)
        ec = profile["extra_combat"]
        if ec and ec["when"] == "now":
            extra_combat_once += ec["count"]
        eq = profile["equipment"]
        if eq:
            item = {**eq, "on": None, "bonus": eq["bonus"], "card": card, "souls": profile["hive"].get("souls") and profile["hive"].get("soul_size"), "planisphere": profile["hive"].get("planisphere"),
                    "chopper": profile["hive"].get("chopper"), "microsizer": profile["hive"].get("microsizer"), "torch": profile["hive"].get("torch"), "cudgels": profile["hive"].get("cudgels"), "card": card, "plating": profile["hive"].get("plating"), "orb": profile["hive"].get("orb"), "bloodchief": profile["hive"].get("bloodchief"), "heirloom": profile["hive"].get("heirloom"), "hero_blade": profile["hive"].get("hero_blade"),
                    **{k: profile["hive"].get(k) for k in ("materia", "shuriken", "per_color", "scope", "boots")}}
            if profile["hive"].get("gavel_size"):
                item["holder"] = next((p for p in reversed(permanents) if p["card"] is card), None)
                item["gavel_ds"] = profile["hive"].get("gavel_ds")
            equipment.append(item)
            for _ in hive("gear_draw"):
                table.draw(1)
            if eq["living_weapon"]:
                germ = new_creature(0, set(), False, token_ready(turn))
                attach(item, germ, turn)
            elif eq.get("attach_free") and creatures:  # "When this Equipment enters, attach it to target creature you control"
                if eq["attach_free"] is True:
                    attach(item, gear_carrier(turn), turn)
                elif any(eq["attach_free"] in c["subtypes"] for c in creatures):
                    attach(item, max((c for c in creatures if eq["attach_free"] in c["subtypes"]), key=power_of), turn)
        if profile["hive"].get("immortal") and (carrier := best_carrier(turn)) is not None:
            carrier["immortal"], carrier["enchanted"] = True, True
        if profile["hive"].get("quinjet"):
            quinjet_use(turn, profile["hive"]["quinjet"])
        aura = profile["aura"]
        if aura:
            carrier = best_carrier(turn)
            if carrier is not None:
                attach({**aura, "on": None, "equip": 0}, carrier, turn)
                carrier["kw"] = carrier["kw"] | aura["kw"]  # an Aura stays on, so what it grants stays with the creature
                if profile["hive"].get("ferocity"):
                    carrier["comes_again"] = carrier.get("comes_again", 0) + 1
                if profile["hive"].get("fly_aura"):
                    carrier["kw"] = frozenset(carrier["kw"]) | {"flying"}
                    carrier["ventures"] = carrier.get("ventures", 0) + 1
                if profile["hive"].get("curiosity"):
                    carrier["curious"] = carrier.get("curious", 0) + 1
                if profile["hive"].get("destiny"):
                    carrier.setdefault("destinies", []).append(card)
                if profile["hive"].get("born"):
                    carrier["born_to"] = True
                if profile["hive"].get("wings"):
                    winged[0] = (carrier, aura["kw"])
                if profile["hive"].get("level_up"):
                    carrier["leveled"] = True
        if (profile["aura_bite"] or (profile["reflect"] and not profile["creature"])) and creatures:
            # Pain for All: on a creature that can't die if there is one, otherwise whatever hits hardest
            bearer = max(creatures, key=lambda c: ("indestructible" in keywords_of(c), power_of(c), toughness_of(c)))
            if profile["reflect"]:
                bearer["reflect"] = profile["reflect"]
            if profile["aura_bite"]:  # "to any other target"
                for _ in range(times):
                    deal_one(hit(power_of(bearer) // (2 if bearer["ds"] else 1), creature_red(bearer)))
        lost += profile["lose"]
        if profile["behind_fetch"] and opp_ahead():  # Loyal Warhound: a basic land onto the battlefield tapped
            found = next((c for c in table.library if c["kind"] == "land" and c.get("basic")), None)
            if found is not None:
                table.library.remove(found)
                table.battlefield.append(table.land_entry(found, turn, True))
                land_entered(turn)
        if profile["empower"]:
            empower_jace(profile["empower"] * times)
        for _ in range(times):
            gain_life(profile["gain"])
            gain += hit(profile["drain"], profile["drain_red"])
            if profile["scaling"]:
                if profile["scaling_one"]:
                    deal_one(hit(scaling_value(profile["scaling"]), profile["scaling_red"]))
                else:
                    lost_by_them = hit(scaling_value(profile["scaling"]), profile["scaling_red"])
                    gain += lost_by_them
                    if profile["scaling_gain"]:
                        gain_life(lost_by_them)
            if profile["burn"]:
                if profile["burn_any"]:
                    aim(profile["burn"], profile["burn_red"], turn)
                else:
                    deal_one(hit(profile["burn"], profile["burn_red"]))
            mill(profile["mill"])
            for special in profile["etb_special"]:
                apply_effects(special, turn, permanents[-1]["creature"] if card["permanent"] and permanents else None)
        if profile["creature_burn"] and (mirror := reflector_for(profile["creature_burn"], 0)):
            hurt(mirror, profile["creature_burn"], turn)
        if profile["sweep"] and sweep_worth(profile["sweep"]):
            for c in sorted(swept(profile["sweep"]), key=lambda c: not c.get("reflect")):  # the mirrors count first
                hurt(c, profile["sweep"]["amount"], turn)
        sacrifice = profile["attack_sacrifice"]
        if sacrifice and sacrifice["enter"] and card["permanent"]:
            offer_sacrifice(permanents[-1], sacrifice["many"], turn)
        if profile["punisher"] and profile["creature"] and made in creatures:  # one of them takes it, and the creature goes
            deal_one(hit(profile["punisher"], profile["red"]))
            remove_creature(made, turn)
        if profile["chapters"] and card["permanent"]:
            saga = next((x for x in reversed(permanents) if x["card"] is card), None)
            if saga is not None:
                saga["lore"] = 0
                gain += next_chapter(saga, turn)
        if profile["return_lands"]:
            return_lands(turn)
        if profile["mass_polymorph"]:
            mass_polymorph(turn)
        if card.get("paradigm") and not card.get("is_copy"):
            paradigms.append(card)
        elif card.get("rebound") and not card["permanent"] and not card.get("is_copy"):
            rebounds.append((turn, card))  # exiled, and cast again at the next upkeep
        elif not card["permanent"] and not card.get("is_copy"):
            yard.append(card)
        # Miirym: another nontoken Dragon arriving brings a token copy of itself
        if profile["creature"] and not card.get("is_token"):
            for perm in list(permanents):
                kind = perm["profile"]["copies"]
                if kind and kind in profile["subtypes"] and perm["card"] is not card:
                    for _ in range(1 + extra_triggers("etb")):
                        gain += resolve({**card, "is_token": True}, turn)
        return gain

    def next_chapter(saga: dict, turn: int) -> int:
        """Add a lore counter and do that chapter; the Saga goes after its last. Returns damage left to deal."""
        chapters, hoard = saga["profile"]["chapters"], saga["profile"]["hoard_saga"]
        number = saga["lore"]
        saga["lore"] += 1
        gain = 0
        chapter = chapters[number] if number < len(chapters) else None
        if chapter:
            name = saga["card"].get("name", "")
            page = {"name": name, "type_line": "Sorcery", "devo": {}, "pips": {}, "mv": 0, "creature": False, "permanent": False,
                    "kind": "spell", "profile": chapter["profile"], "draw": chapter["draw"], "is_copy": True}
            gain = resolve(page, turn)
            chapter_pump.append(chapter["profile"]["pump"])
            table.extra_now += chapter.get("extra_now", 0)
        if saga in permanents:
            if hoard and sum(1 for x in table.battlefield if x.get("once") and not x.get("spawn")) >= hoard[0]:
                kill_permanent(saga, turn)
                make_tokens([hoard[1]], turn)
            elif saga["lore"] >= len(chapters):
                kill_permanent(saga, turn)
        return gain

    def make_tokens(tokens: list, turn: int) -> None:
        doubled = 2 ** sum(1 for p in permanents if p["profile"]["token_boost"])
        for count, power, types, decayed, tough, kw in tokens:
            count *= doubled
            for _ in range(min(count, 12)):
                before = len(creatures)
                new_creature(power, set(types), "double strike" in kw, turn if "haste" in kw else token_ready(turn), decayed=decayed, tough=tough,
                             kw=frozenset(k for k in kw if not k.startswith("cda:")))
                if "cda:artifacts" in kw:  # "gets +1/+1 for each artifact you control"
                    for body in creatures[before:]:
                        body["cda"] = "artifacts"
        if any(count for count, *_ in tokens):
            for perm in list(permanents):  # Mister Fantastic: once for each batch that arrives
                if perm["profile"]["token_draw"]:
                    table.draw(perm["profile"]["token_draw"] * (1 + extra_triggers("etb", {"token"})))
            made_tokens(sum(min(count * doubled, 12) for count, *_ in tokens), creature=True)

    def turn_page() -> None:
        """Whenever your commander enters or attacks: Tome of Legends gets a page counter."""
        for perm in permanents:
            if perm["profile"]["pages"] == "commander":
                perm["story"] = perm.get("story", 0) + 1

    def made_tokens(n: int, creature: bool = False) -> None:
        """Whenever you create a token: Mirkwood Bats drains for each, Staff of the Storyteller counts the batch of creature tokens."""
        for perm in list(permanents):
            if perm["profile"]["token_drain"] and n > 0:
                deal_each(perm["profile"]["token_drain"] * n)
            if perm["profile"]["story"] and creature:
                perm["story"] = perm.get("story", 0) + 1
        if n > 0 and hive("donatello") and not donating[0]:
            donating[0] = True
            mutagen(turn_now, len(hive("donatello")))
            donating[0] = False
        for perm in hive("belladonna") if n > 0 else []:
            seen = perm.get("took", (0, 0))
            for step in range(min(n, 3)):
                count = (seen[1] if seen[0] == turn_now else 0) + 1
                seen = perm["took"] = (turn_now, count)
                if count == 1:
                    gain_life(1)
                elif count == 2:
                    table.draw(1)
                elif count == 3:
                    for c in list(creatures):
                        add_counters(c, 1)
        if n > 0 and "leo" not in used_this_turn and hive("leo_tokens") and creatures:
            used_this_turn.add("leo")
            for c in list(creatures):
                add_counters(c, 1)

    def mill(n: int) -> None:
        if n:
            binned[0] += len(table.library[:n])
            reaped = [c for c in table.library[:n] if c.get("creature") and c.get("profile")] if hive("reaver") else []
            milled.extend(table.library[:n])
            lands = [c for c in table.library[:n] if c.get("kind") == "land"]
            yard.extend(table.library[:n])
            del table.library[:n]
            lands_to_yard(lands, turn_now)
            if reaped:  # Colossal Grave-Reaver: one of them stays
                best = max(reaped, key=castable_value)
                if any(best is c for c in yard):
                    yard.remove(best)
                    deal_each(resolve(best, turn_now))

    def land_from_yard(land: dict, turn: int, tapped: bool) -> None:
        yard.remove(land)
        for _ in hive("kelpie"):
            table.draw(1)
        table.battlefield.append(table.land_entry(land, turn, tapped))
        land_arrived(land, turn)
        land_entered(turn)

    def become_prepared(when: str) -> None:
        for perm in permanents:
            if perm["profile"]["prepare"] and when in perm["profile"]["prepare_when"]:
                perm["prepared"] = True

    def unprepared() -> list[dict]:
        return [p for p in permanents if p["profile"]["prepare"] and not p.get("prepared")]

    def cast_prepared(turn: int, sources: list) -> list:
        """Cast a copy of the spell each prepared creature offers, with the mana there is (Codie copies it again)."""
        nonlocal cast_count
        for perm in sorted((p for p in permanents if p.get("prepared")), key=lambda p: -p["profile"]["prepare"]["mv"]):
            spell = perm["profile"]["prepare"]
            if spell.get("ritual") and not (spell["profile"] or spell["cards"] or spell["ramp"] or spell["regrow"] or spell["wheel"]):
                continue
            if perm not in permanents or (spell["wheel"] and not draw_punishers and len(table.hand) > 2):
                continue
            if spell["regrow"] and not any(c.get("creature") for c in yard):
                continue
            paid = pay_for(spell, sources)
            if paid is None:
                continue
            sources = paid
            perm["prepared"] = False
            cast_count += 1
            on_spell_cast(spell, turn)
            for _ in range(2 if any(p["profile"]["copy_prepared"] for p in permanents) else 1):
                if spell["wheel"]:
                    opponents_draw(spell["wheel"], spell["wheel"])
                    discard(len(table.hand))
                    table.draw(spell["wheel"])
                table.draw(spell["cards"])
                if spell["ramp"]:
                    table.battlefield.append({"makes": set(deck_colors), "amount": 1, "ready_turn": turn + 1, "land": True})
                if spell["regrow"]:
                    dead = [c for c in yard if c.get("creature")]
                    if dead:
                        best = max(dead, key=lambda c: c.get("mv", 0))
                        yard.remove(best)
                        table.hand.append(best)
                if spell["profile"]:
                    deal_each(resolve(spell, turn))
        return sources

    def gate_arrived(card: dict) -> None:
        if "Gate" in (card.get("type_line") or ""):
            for back in [c for c in yard if c.get("gate_top")]:
                yard.remove(back)
                table.library.insert(0, back)

    def land_arrived(land: dict, turn: int) -> None:
        """What a land does on coming in besides making mana: life gained or paid, an artifact land, Mountains, and its own
        abilities (Eye of Ugin's discount, Reliquary Tower's hand size), which begin from here."""
        nonlocal lost
        arrived_land[:] = [land]
        gate_arrived(land)
        gain_life(land.get("gain_life", 0))
        lost += land.get("lose_life", 0)
        if is_artifact_card(land):
            artifact_entered(turn, card=land)
        mountain_entered(land, turn)
        if land.get("land_profile"):
            kept = land["land_profile"]
            if any(e["ready_turn"] > turn for e in table.battlefield if e.get("card") is land):  # "when it enters untapped": a tapped one does nothing
                kept = {**kept, "etb_special": [x for x in kept["etb_special"] if not x.get("yard_top")]}
            deal_each(resolve({**land, "profile": kept, "permanent": True, "draw": None}, turn))
            if permanents and permanents[-1]["card"].get("name") == land.get("name"):  # its mana is the table's: tapping it for an ability spends that mana
                permanents[-1]["entry"] = next((e for e in reversed(table.battlefield) if e.get("card") is land), None)
                if kept["hive"].get("hideaway") and table.library:  # Mosswort Bridge: the best of the top four is set aside
                    top = table.library[:4]
                    hidden = max(top, key=lambda c: castable_value(c) if c.get("profile") else 0)
                    del table.library[:4]
                    table.library.extend(c for c in top if c is not hidden)
                    permanents[-1]["hidden"] = hidden

    lands_in = [0]  # lands that came in this turn (Moraug)

    def land_shield(creature: dict, sources: list) -> list | None:
        """Soul of Windgrace: a land card from hand keeps it alive through removal."""
        spare = next((c for c in table.hand if c.get("kind") == "land"), None)
        paid = _pay(sources, {"B": 1}, 3) if spare is not None and any(p["creature"] is creature for p in hive("land_shield")) else None
        if paid is not None:
            table.hand.remove(spare)
            yard.append(spare)
            lands_to_yard([spare], turn_now)
        return paid

    def land_entered(turn: int) -> None:
        lands_in[0] += 1
        if hive("raft") and their_creatures(turn):  # Raft-Steerer taps a blocker
            clear_the_way(turn, 1)
        for c in creatures:
            if "chocobo" in c["kw"]:
                c["temp"] = c.get("temp", 0) + 1
        for perm in hive("obnix"):  # three life from a player, three counters
            deal_one(3)
            if perm["creature"] is not None:
                add_counters(perm["creature"], 3)
        for _ in hive("crab"):  # your own graveyard, unless something counts theirs
            if hive("aberration_cda"):
                foe_yard[0] += 3
            elif len(table.library) > 10:
                mill(3)
        for card in [c for c in yard if hive_of(c).get("ghast_back")]:  # Bloodghast
            return_to_play(card, turn)
        for c in [x for x in creatures if x.get("landfall_grow")]:  # Zabu
            add_counters(c, 1)
        become_prepared("landfall")
        for again in range(1 + extra_triggers("etb", {"land"})):
            for perm, t in trigger_sources("landfall"):
                if t.get("distinct") and len({p.get("name") for p in table.battlefield if p["land"]}) < t["distinct"]:  # Field of the Dead: seven differently named lands
                    continue
                if t.get("land_type"):
                    if not arrived_land or t["land_type"] not in arrived_land[0].get("types", ()):
                        continue
                    if t.get("land_count") and sum(1 for x in table.battlefield if x["land"] and t["land_type"] in x.get("types", ())) < t["land_count"]:
                        continue
                    if t.get("team_one") and creatures:
                        best = max(creatures, key=lambda c: (may_attack(c), power_of(c)))
                        best["temp"] = best.get("temp", 0) + t["team_one"]
                if not (again and perm.get("emblem")):
                    apply_effects(t, turn, perm["creature"])
                    if isinstance(t["pump"], int) and t["pump"] and perm["creature"] is not None:  # "gets +2/+2 until end of turn"
                        perm["creature"]["temp"] = perm["creature"].get("temp", 0) + t["pump"]

    def return_lands(turn: int) -> None:
        for land in [c for c in yard if c.get("kind") == "land"]:
            land_from_yard(land, turn, True)

    def weak_creatures() -> list[dict]:
        """Creatures worth trading for a random one off the library: small ones and tokens, never the commander."""
        return sorted((c for c in creatures if not c.get("cmd") and power_of(c) <= 2), key=power_of)

    def reveal_into_play(wanted: str, turn: int) -> None:
        """Reveal from the top until a creature (or planeswalker) card, put it onto the battlefield, the rest to the bottom."""
        types = ("Creature", "Planeswalker") if "planeswalker" in wanted else ("Creature",)
        at = next((i for i, c in enumerate(table.library) if any(t in (c.get("type_line") or "") for t in types)), None)
        if at is None:
            return
        card = table.library.pop(at)
        rest = table.library[:at]
        del table.library[:at]
        rng.shuffle(rest)
        table.library.extend(rest)
        if card.get("profile"):
            deal_each(resolve(card, turn))
        elif card.get("creature"):
            new_creature(1, set(), False, token_ready(turn), token=False)  # a mana creature: a small body

    def mass_polymorph(turn: int) -> None:
        gone = list(creatures)
        for c in gone:
            remove_creature(c, turn, exiled=True)
        for _ in gone:
            reveal_into_play("creature", turn)

    def transform(perm: dict) -> None:
        """Turn a two-faced permanent over; counters stay on it."""
        back = perm["profile"]["back"]
        if not back:
            return
        perm["profile"] = back
        if back["emblem"]:
            gain_emblem(back["emblem"])
        if perm["creature"] is not None:
            perm["creature"].update(power=back["power"], subtypes=back["subtypes"], ds=back["double_strike"],
                                    tough=back["toughness"], kw=back["keywords"])
        refresh()

    def bled(amount: int) -> None:
        """An opponent lost that much life: Exquisite Blood gains it, and with Vito or Sanguine Bond out that never stops."""
        if amount <= 0 or not any(p["profile"]["blood"] for p in permanents):
            return
        if any(t["equal"] for p in permanents for t in p["profile"]["on_gain"]):
            combo_goes_off(turn_now, False)
            return
        gain_life(amount)

    def deal_each(amount: int) -> None:
        """Damage or life loss to each opponent: it counts once against one opponent and three times across the table."""
        nonlocal damage, table_damage
        if amount > 0:
            burned[0] = turn_now
            if hive("fear_burn") and delirious():
                clear_the_way(turn_now, 1)
        damage += amount
        table_damage += amount * opponents
        for foe in standing():
            foe["life"] -= amount
        bled(amount * opponents)

    def deal_one(amount: int) -> None:
        """Damage aimed at a single player."""
        nonlocal damage, table_damage
        if amount > 0:
            burned[0] = turn_now
        damage += amount
        table_damage += amount
        spread("life", amount, reversed(standing()))
        bled(amount)

    def combo_goes_off(turn: int, one: bool) -> None:
        nonlocal kill_turn, table_turn, combo_won
        combo_won = True
        kill_turn = kill_turn or turn
        if one and len(standing()) > 1:
            deal_one(standing()[-1]["life"])
        else:
            table_turn = turn
            combo_whole[0] = True

    def opponents_draw(cards: int, extra: int) -> None:
        """Each opponent draws `cards`, `extra` of them beyond the one in their draw step (Nekusar and friends)."""
        deal_each(sum(hit(d["amount"], d["red"]) * (extra if d["extra_only"] else cards) for d in draw_punishers))
        for foe in standing():  # Ob Nixilis: this one loses for every card anyone draws
            drain_foe(foe, foe.get("per_draw", 0) * cards * opponents)

    def group_draw(wheel: dict) -> None:
        if wheel["cards"] < 0:  # draws as many as the hand it set aside (still playable until the end of next turn: kept in hand)
            table.draw(len(table.hand))
            return
        opponents_draw(wheel["cards"], wheel["cards"])
        if wheel["lose"]:
            yard.extend(table.hand)
            table.hand.clear()
        table.draw(wheel["cards"])

    def trigger_sources(key: str) -> list[tuple[dict, dict]]:
        return [(p, t) for p in permanents for t in p["profile"][key]]

    def hero_casts(card: dict) -> None:
        if not card.get("creature"):
            used_this_turn.add("noncreature_cast")
        kinds = set((card.get("profile") or card.get("body_profile") or {}).get("subtypes") or ())
        if "folk" not in used_this_turn and hive("folk") and any(c.get("cmd") and c["subtypes"] & kinds for c in creatures):
            used_this_turn.add("folk")
            table.draw(1)

    def villain_casts(card: dict, turn: int) -> None:
        line = card.get("type_line") or ""
        if ("lady_loki" not in used_this_turn and hive("lady_loki") and card is not commander and card.get("profile")
                and ("Instant" in line or "Sorcery" in line or "Villain" in line)):
            used_this_turn.add("lady_loki")
            loki_card[0] = card
        if card.get("mv", 0) >= 4:
            for perm in hive("superior"):
                held = perm.get("foes_card")
                table.hand[:] = [c for c in table.hand if c is not held]
                if table.library:
                    perm["foes_card"] = {**table.library.pop(0), "until": 999}
                    table.hand.append(perm["foes_card"])

    def on_spell_cast(card: dict, turn: int, paid_here: bool = True) -> None:
        if card.get("creature") and "Artifact" not in (card.get("type_line") or "") and hive("all_artifact"):
            card = {**card, "type_line": "Artifact " + (card.get("type_line") or "")}
        if card.get("self_exile"):
            cast_and_exiled.add(id(card))
        third_cast(card, turn)
        if card.get("cipher") and not card.get("is_token") and creatures:
            max(creatures, key=lambda c: (c["ready"] <= turn, power_of(c))).setdefault("cipher", []).append(card)
        if hive("mare") and (card.get("devo") or {}).get(popular_color()):
            for _ in hive("mare"):
                gain_life(1)
        if card.get("targets_creature") and _types_of(card) & {"instant", "sorcery"}:
            for _ in hive("banish_repartee"):
                if their_creatures(turn):
                    clear_the_way(turn, 1)
        if card.get("variant") == "kick":
            for perm in hive("kick_pump"):
                if perm["creature"] is not None:
                    perm["creature"]["temp"], perm["creature"]["menaced"] = perm["creature"].get("temp", 0) + 1, turn
        hero_casts(card)
        villain_casts(card, turn)
        if card.get("creature"):
            size = (card.get("profile") or card.get("body_profile") or {}).get("power") or 0
            for perm in hive("eshki"):
                body = perm["creature"]
                if body is not None:
                    add_counters(body, 1)
                    if size >= 4:
                        table.draw(1)
                    if size >= 6:
                        deal_each(power_of(body))
            kinds = (card.get("profile") or {}).get("subtypes") or ()
            for perm in hive("reflections"):  # a token copy of a creature of the chosen type
                if card.get("profile") and perm.get("chosen") in kinds and not card.get("is_token"):
                    deal_each(resolve({**card, "is_token": True}, turn))
        if "Artifact" in (card.get("type_line") or ""):
            for perm in hive("uthros"):
                ship = perm.get("vehicle") or perm.get("creature") or {}
                if ship.get("charge", 0) >= perm["profile"]["hive"]["uthros"]:
                    table.draw(1)
                    put_charge(ship, 1)
            for perm in hive("foundry_cast"):
                put_charge(perm, 1)
            colors = min(len(deck_colors) or 1, card.get("mv", 0))
            if hive("solar") and "solar" not in used_this_turn:
                used_this_turn.add("solar")
                lent_sunburst[id(card)] = colors
            if card.get("creature") and hive("lux_sunburst"):
                lent_sunburst[id(card)] = lent_sunburst.get(id(card), 0) + colors
        if not card.get("creature"):
            for _ in hive("seedshark"):
                incubators.append(card.get("mv", 0))
        if hive("aberration_cda"):  # each opponent mills down to a land: about two or three cards
            foe_yard[0] += 3 * max(1, opponents)
        """Cast triggers of what is already on the battlefield (call before the spell itself resolves). `paid_here`: the
        clock paid for it, so any life paid for its mana comes off the budget."""
        nonlocal life_paid, lost, spells_this_turn
        spells_this_turn += 1
        spells_wake(card, turn)
        kinds_cast = _types_of(card)
        if kinds_cast & {"instant", "sorcery"}:
            instants_turn[0] += 1
        for perm in hive("cast_charge"):
            wants = perm["profile"]["hive"]["cast_charge"]
            if wants == "artifact" and "artifact" in kinds_cast or wants == "chosen" and (perm.get("chosen") or "-").lower() in kinds_cast:
                put_charge(perm, 1)
        if hive("replicate") and "artifact" in kinds_cast and not card.get("is_copy") and "legendary" not in kinds_cast:  # Hugh: {2}{U} for each copy
            owed.extend([(3, {"replicate": card}, None)] * 2)
        if card.get("arcanum"):
            gain_life(2 * len(hive("exile_gain")))
        if "creature" not in kinds_cast:
            mine = card.get("mv", 0)
            if hive("graha") and "graha" not in used_this_turn and 0 < mine <= LIFE_PIPS_BUDGET - life_paid:  # G'raha Tia
                used_this_turn.add("graha")
                life_paid += mine
                lost += mine
                hero = new_creature(1, {"Hero"}, False, token_ready(turn))
                add_counters(hero, mine)
            if hive("krile") and "krile" not in used_this_turn:
                back = next((c for c in yard if c.get("creature") and c.get("mv", 0) == mine), None)
                if back is not None:
                    used_this_turn.add("krile")
                    yard.remove(back)
                    table.hand.append(back)
            if "mog" in used_this_turn:
                model = max((c for c in creatures if c.get("token")), key=power_of, default=None)
                if model is not None:
                    new_creature(model["power"], set(model["subtypes"]), False, token_ready(turn), tough=model["tough"], kw=model["kw"])
            for item in equipment:
                if item.get("planisphere") and item["on"] is not None:
                    add_counters(item["on"], 1)
        if hive("undaunted") and "artifact" in kinds_cast:
            used_this_turn.update(("undaunted", word) for word in ("creature", "spacecraft") if word in kinds_cast)
        cast_this_turn.append(card)
        if any(w in (card.get("type_line") or "") for w in ("Artifact", "Legendary", "Saga")):  # a historic spell: Relic Runner can't be blocked this turn
            for perm in permanents:
                if perm["profile"]["evade_historic"] and perm["creature"] is not None:
                    perm["creature"]["evaded"] = turn
        if not card.get("creature"):
            cast_kinds.add("noncreature")
        if re.search(r"Instant|Sorcery", card.get("type_line") or ""):
            cast_kinds.add("instant")
        if not card.get("creature"):  # prowess
            for c in creatures:
                if "prowess" in keywords_of(c):
                    c["temp"] = c.get("temp", 0) + 1
        for perm in permanents:  # increment: a spell that cost more than this creature's power or toughness
            body = perm["creature"]
            if perm["profile"]["increment"] and body is not None and card.get("mv", 0) > min(power_of(body), toughness_of(body)):
                add_counters(body, 1)
        if card.get("tap_power"):  # teamwork: tap creatures that couldn't attack anyway, biggest first
            need = card["tap_power"]
            for x in sorted((x for x in creatures if x["ready"] > turn_now and x.get("tapped") != turn_now), key=lambda x: -power_of(x)):
                if need <= 0:
                    break
                x["tapped"] = turn_now
                need -= power_of(x)
                owner = next((p for p in permanents if p["creature"] is x), None)
                if owner is not None and owner["profile"]["teamwork_tap"]:  # Agent Maria Hill
                    apply_effects(owner["profile"]["teamwork_tap"], turn, x)
        lost += card.get("warp_life", 0)
        gain_life(card.get("spell_gain", 0))
        if paid_here:
            paid_life = 2 * sum(life_pips(card.get("pips", {})).values())
            life_paid += paid_life
            lost += paid_life
        type_line = card.get("type_line") or ""
        for t in (card.get("profile") or {}).get("cast_self", []):  # "When you cast ~, ..."
            apply_effects(t, turn, None)
        for _ in range((card.get("profile") or {}).get("has_cascade", 0)):
            cascade(card.get("mv", 0), turn)
        waiting = command_zone()
        eminence = [({"creature": None}, t) for t in waiting["on_cast"] if t.get("eminence")] if waiting else []
        for source, t in trigger_sources("on_cast") + eminence:
            if t["spell"].startswith("kind:"):
                def is_kind(k: str) -> bool:
                    if k == "Colorless":
                        return not any((card.get("devo") or {}).values())
                    if k == "Multicolored":
                        return sum(1 for v in (card.get("devo") or {}).values() if v) >= 2
                    if k == "Historic":  # artifacts, legendaries and Sagas
                        return any(w in type_line for w in ("Artifact", "Legendary", "Saga"))
                    return k in type_line
                if not any(is_kind(k) for k in t["spell"][5:].split("|")):  # "an Aura, Equipment, or Vehicle spell"
                    continue
                apply_effects(t, turn, source["creature"])
                continue
            color = _COLOR_WORDS.get(t["spell"].split()[1])
            if color and not card.get("devo", {}).get(color):
                continue
            if t["spell"] == "a noncreature spell" and card.get("creature"):
                continue
            if t["spell"] == "an instant or sorcery spell" and not ("Instant" in type_line or "Sorcery" in type_line):
                continue
            if t["spell"] == "a targeted instant or sorcery spell" and not (("Instant" in type_line or "Sorcery" in type_line) and card.get("targets_creature")):
                continue  # Repartee
            if t["spell"] == "a spell that targets a creature you control" and not card.get("targets_own_creature"):
                continue  # Colleen Wing, Mockingbird, Danitha: a pump, a counter or an Aura of your own
            if t["spell"] == "an equipment spell or a spell that targets a creature you control" and not ("Equipment" in type_line or card.get("targets_own_creature")):
                continue  # Danitha
            if t["spell"] == "a creature or planeswalker spell" and not (card.get("creature") or "Planeswalker" in type_line):
                continue
            if t["spell"] == "a creature spell" and not card.get("creature"):
                continue
            if t["spell"] == "your second spell each turn" and spells_this_turn != 2:
                continue
            if t["spell"] == "your first noncreature spell each turn" and (card.get("creature") or sum(1 for c in cast_this_turn if not c.get("creature")) != 1):
                continue
            if t["spell"].startswith("a spell with mana value") and card.get("mv", 0) < int(re.search(r"\d+", t["spell"]).group()):
                continue
            if card.get("mv", 0) < t.get("min_mv", 0):
                continue
            if t.get("once"):
                once_key = (id(source), id(t))
                if once_key in used_this_turn:
                    continue
                used_this_turn.add(once_key)
            instant = "Instant" in type_line or "Sorcery" in type_line
            repeats = 1 + extra_triggers("cast") if instant and not source.get("emblem") else 1
            for _ in range(repeats):
                spent = card.get("mv", 0)
                base = t["big"] if t.get("big") and spent >= 5 else {**t, "discard": 0} if t.get("free_at") and spent >= t["free_at"] else t  # Opus
                apply_effects(base, turn, source["creature"])
                colors = [c for c, v in (card.get("devo") or {}).items() if v]
                if t.get("pip_tokens") and (card.get("devo") or {}).get(t["pip_tokens"][0]):  # Namor: a Merfolk for each blue symbol
                    many = max(1, int(card["devo"][t["pip_tokens"][0]]))
                    make_tokens([(many, 1, frozenset({t["pip_tokens"][1]}), False, 1, frozenset())], turn)
                if t.get("color_counters"):
                    add_counters(source["creature"], len(colors))
                if t.get("if_bigger") and source["creature"] is not None and spent > power_of(source["creature"]):
                    add_counters(source["creature"], 1)
                if t.get("if_kicked") and card.get("variant") == "kick" and source["creature"] is not None:
                    add_counters(source["creature"], 1)
                    deal_each(source["creature"]["counters"])
                if t.get("color_pump"):
                    for c in creatures:
                        c["temp"] = c.get("temp", 0) + len(colors)
                if isinstance(base["pump"], int) and base["pump"] and source["creature"] is not None:  # "~ gets +1/+1 until end of turn"
                    source["creature"]["temp"] = source["creature"].get("temp", 0) + base["pump"]
                scaled = t.get("mv_scaled")  # "X is that spell's mana value": counters, a Shark, an Army, a pump, a card at four
                if scaled:
                    if scaled["counters"]:
                        add_counters(source["creature"] if scaled["counters"] == "self" else best_carrier(turn), spent)
                    if scaled["token"] and spent:
                        new_creature(spent, set(scaled["token"][0]), False, token_ready(turn), tough=spent, kw=frozenset(scaled["token"][1]))
                    if scaled["amass"] and spent:
                        apply_counters({"self": 0, "each": None, "target": 0, "proliferate": 0, "amass": (spent, scaled["amass"])}, turn, None)
                    if scaled["pump"] and source["creature"] is not None:
                        source["creature"]["temp"] = source["creature"].get("temp", 0) + spent
                    if scaled["draw_at"] and spent >= scaled["draw_at"]:
                        table.draw(1)
                if t.get("untap_ping") and source["profile"]["ping"]:  # Thermo-Alchemist untaps, and pings again
                    deal_each(hit(source["profile"]["ping"], source["profile"]["ping_red"]))
                if t.get("poison_one"):
                    add_poison(t["poison_one"], False)
                if t.get("mana_damage"):
                    aim(card.get("mv", 0), False, turn)
                if t.get("fetch"):
                    fetch_into_play(t["fetch"], turn)
                sized = t.get("mv_tokens")  # Ovika: as many tokens as the spell's mana value
                if sized:
                    for _ in range(min(card.get("mv", 0), 12) * 2 ** sum(1 for p in permanents if p["profile"]["token_boost"])):
                        new_creature(sized["power"], set(sized["types"]), False, turn if sized["haste"] else token_ready(turn))
        for perm in list(permanents):  # counters from big noncreature spells, turning the card over at the threshold
            flip = perm["profile"]["transform"]
            if flip and "spell_mv" in flip and not card.get("creature") and card.get("mv", 0) >= flip["spell_mv"] and perm["creature"] is not None:
                add_counters(perm["creature"], 1)
                if perm["creature"]["counters"] >= flip["need"]:
                    transform(perm)

    def riders(card: dict, turn: int) -> None:
        """What a card-draw spell does besides drawing."""
        nonlocal monarch, clues, lost
        if card.get("amass_rider"):
            amass(card["amass_rider"][0], card["amass_rider"][1], turn)
        if card.get("draw_counter") and creatures:
            add_counters(max(creatures, key=power_of), 1)
        treasures(turn, card.get("treasure", 0))
        for _ in range(card.get("tempt", 0)):
            tempt(turn)
        monarch = monarch or bool(card.get("monarch"))
        clues += card.get("investigate", 0)
        lost += card.get("lose", 0)
        if card.get("hero_free") and card.get("_x", 0) >= 5:  # West Coast Expansion
            hero = best_hero(table.hand)
            if hero is not None:
                table.hand.remove(hero)
                free_cast(hero, turn)
        gain_life(card.get("gain", 0))
        if card.get("proliferate"):
            apply_effects(_boosted({**_effects_in(""), "counters": {"self": 0, "each": None, "target": 0, "proliferate": card["proliferate"], "amass": None}}, False), turn, None)
        if card.get("poison"):
            add_poison(card["poison"], True)

    rebounds: list[tuple] = []  # (turn cast, spell): Rebound spells waiting in exile for the next upkeep
    paradigms: list[dict] = []  # Decorum Dissertation: exiled after it first resolves, then a copy is cast at each first main phase

    def table_casts(turn: int) -> None:
        """Ramp and draw spells the mana table cast on its own also count for cast triggers."""
        for card in table.cast_log:
            on_spell_cast(card, turn, paid_here=False)
            riders(card, turn)
            if card.get("body_profile") is None and (card.get("kind") == "rock" or "Artifact" in (card.get("type_line") or "")):  # one with a body is counted when it resolves
                artifact_entered(turn, card=card)
            if card.get("body_profile") is not None:  # a mana creature the table cast: its mana is the table's, the creature is the game's
                bp = {**card["body_profile"], "etb_special": [{**x, "land_fetch": 0} for x in card["body_profile"]["etb_special"]]}  # the table already fetched
                deal_each(resolve({**card, "profile": bp, "draw": None}, turn))
                body = permanents[-1]["creature"] if permanents and permanents[-1]["card"].get("name") == card.get("name") else None
                mine = next((e for e in table.battlefield if e.get("card") is card), None)
                if mine is not None and body is not None:
                    mine["body"] = body  # a dork that dies takes its mana with it
                if mine is not None and permanents and permanents[-1]["card"].get("name") == card.get("name"):
                    permanents[-1]["entry"] = mine
            if card.get("paradigm") and not card.get("is_copy"):
                paradigms.append(card)
            elif card.get("rebound") and card.get("kind") == "landramp":
                pass  # exiled; the table brings the land back at the next upkeep
            elif card.get("rebound") and not card.get("permanent", True):
                rebounds.append((turn, card))
            elif not card.get("permanent", True):
                yard.append(card)
        table.cast_log.clear()

    def death_value(creature: dict, turn: int) -> float:
        """What this creature dying would set off, in the same rough units as effect_value."""
        own = next((p for p in permanents if p["creature"] is creature), None)
        total = 0.0
        for perm, d in own_watchers():
            if (d.get("only") and perm is not own) or (perm is own and not d["self"]):
                continue
            if not dies_matches(d, creature):
                continue
            if not ((d["nontoken"] and creature["token"]) or (d["nondecayed"] and creature["decayed"])):
                total += swap_value(d)
        return total

    def swap_value(a: dict) -> float:
        """What an effect is worth against a creature given up for it: damage, cards, and the attacks its tokens will make."""
        return (sum(t[0] * t[1] * (1 if t[3] else 2) for t in a["tokens"]) + a["each"] * 1.5 + a["one"] + a["draw"] * 1.5
                + _emblem_value(a.get("emblem")) + counter_worth(a.get("counters")))

    def outlet_plan(outlet: dict, body: dict | None, turn: int) -> tuple[list, bool]:
        """(creatures worth feeding to an outlet, cheapest first; whether this is the finishing blow). A creature is worth it
        when what its death sets off, plus what the outlet gives, beats its next attacks. As a finisher, feed everything that
        kills the whole table, or just enough to kill the opponent being attacked."""
        kind = outlet["type"].capitalize()
        watching = [q["creature"] for q, d in own_watchers() if not d.get("only")]
        spare = [c for c in creatures if (outlet["type"] in ("creature", "permanent") or kind in c["subtypes"]) and not c.get("cmd")
                 and c is not body and not any(c is w for w in watching)]
        sources_of_damage = [d for _, d in own_watchers() if not d.get("only")] + [outlet]
        each, one = sum(d["each"] for d in sources_of_damage), sum(d["one"] for d in sources_of_damage)
        if each + one > 0:
            spare.sort(key=power_of)
            if (each * len(standing()) + one) * len(spare) >= sum(f["life"] for f in standing()):
                return spare, True
            if damage < LIFE <= damage + (each + one) * len(spare):
                return spare[:-(-(LIFE - damage) // (each + one))], True
        if outlet.get("drain_power"):  # each opponent loses life equal to the power fed in: worth it only as the finishing blow
            ordered = sorted(spare, key=power_of, reverse=True)
            if damage < LIFE <= damage + sum(power_of(c) for c in ordered):
                take, total = [], damage
                for c in ordered:
                    take.append(c)
                    total += power_of(c)
                    if total >= LIFE:
                        break
                return take, True
        gives = swap_value(outlet) - 0.5 * outlet["mana"]
        worth = []
        for c in sorted(spare, key=lambda c: (not c["token"], power_of(c))):
            payoff = death_value(c, turn)
            attacks_lost = power_of(c) * (1 if c["decayed"] else OUTLET_ATTACKS)
            if payoff > 0 and payoff + gives > attacks_lost:
                worth.append(c)
        return worth, False

    def use_outlets(turn: int, sources: list) -> list:
        """After combat, feed the sacrifice outlets on the battlefield."""
        sacrificed = 0
        for perm in list(permanents):
            outlet = perm["profile"]["outlet"]
            if not outlet or perm not in permanents:
                continue
            for c in outlet_plan(outlet, perm["creature"], turn)[0]:
                if sacrificed >= 12 or perm not in permanents:
                    break
                if c not in creatures:
                    continue
                paid = _pay(sources, {}, outlet["mana"]) if outlet["mana"] else sources
                if paid is None:
                    break
                sources = paid
                sacrificed += 1
                fed = power_of(c)
                give_up(c, turn)
                apply_effects(outlet, turn, perm["creature"])
                if outlet.get("drain_power"):
                    deal_each(hit(fed, False))
                if outlet["tap"]:
                    break
        return sources

    nonland = [c for c in deck if c.get("kind") != "land"] or [{}]
    spell_share = {
        "a spell": 1.0,
        "a noncreature spell": sum(1 for c in nonland if not c.get("creature")) / len(nonland),
        "a creature spell": sum(1 for c in nonland if c.get("creature")) / len(nonland),
        "an instant or sorcery spell": sum(1 for c in nonland if re.search(r"Instant|Sorcery", c.get("type_line") or "")) / len(nonland),
        **{t0["spell"]: sum(1 for c in nonland if any(word in (c.get("type_line") or "") for word in t0["spell"][5:].split("|"))) / len(nonland)
           for c0 in [commander or {}, *nonland] for t0 in (c0.get("profile") or {}).get("on_cast", []) if t0["spell"].startswith("kind:")},
        **{f"a {word} spell": sum(1 for c in nonland if c.get("devo", {}).get(letter)) / len(nonland) for word, letter in _COLOR_WORDS.items()},
        "your second spell each turn": 0.6,
        "your first noncreature spell each turn": sum(1 for c in nonland if not c.get("creature")) / len(nonland) * 0.8,
        **{f"a spell with mana value {n} or greater": sum(1 for c in nonland if c.get("mv", 0) >= n) / len(nonland) for n in range(2, 10)},
    }

    def has_trigger(card: dict, event: str) -> bool:
        """Whether a card has a trigger of the kind a doubler repeats."""
        keys = {"attack": ("on_attack", "ping", "cheat", "attack_hits"), "death": ("death",), "etb": ("tokens", "drain", "scaling", "burn", "etb_ping", "landfall", "enter_bite", "aura_bite"),
                "cast": ("on_cast",)}[event]
        profile = card.get("profile")
        return bool(profile and any(profile[k] for k in keys) and (event != "etb" or card.get("permanent")))

    def doubled_share(event: str) -> float:
        return sum(1 for c in nonland if has_trigger(c, event)) / len(nonland)

    def counter_worth(c: dict | None) -> float:
        """Rough worth of handing out counters, in the same units as effect_value."""
        if not c:
            return 0.0
        each = (c["each"][0] if c["each"][0] >= 0 else 3) * max(1, len(creatures)) if c["each"] else 0
        growing = sum(1 for x in creatures if x["counters"]) + sum(1 for p in permanents if p["profile"]["loyalty"])
        return 2.0 * (c["self"] + c["target"] + each + (c["amass"][0] if c["amass"] else 0)) + 1.5 * proliferations(c) * growing

    def uses_counters(card: dict) -> bool:
        """Whether a card puts counters somewhere or is a planeswalker (what Doubling Season and proliferate act on)."""
        p = card.get("profile")
        if not p:
            return False
        effects = [*p["etb_special"], *p["on_attack"], *p["on_cast"], *p["activated"], *p["death"], *p["landfall"]]
        return bool(p["enters_counters"] or p["enters_scaled"] or p["each_turn_counters"] or p["creature_enters"] or p["loyalty"] or p["transform"]
                    or any(e["counters"] for e in effects))

    def scaled_tokens_count(rule: dict) -> int:
        """"X is the number of Goblins you control": the creatures of that type on the board."""
        if rule["count"].startswith("perm:"):
            return perm_count(rule["count"][5:])
        return sum(1 for c in creatures if rule["count"] in c["subtypes"])

    def effect_value(a: dict) -> float:
        """Rough worth of one ability use, in damage: tokens as future attackers, drain as table damage, an emblem as a lot."""
        return (sum(t[0] * (t[1] or 0.4) for t in a["tokens"]) * 1.5 + a["each"] * 2 + a["one"] + a["draw"] * 1.5
                + (artifact_count() if a["pump"] == "artifacts" else a["pump"]) + _emblem_value(a["emblem"], bool(link)) + 1.5 * a.get("heartwood", 0)
                + a.get("treasure", 0) + a.get("spawn", 0) + 2 * a.get("tempt", 0) + (3 if a.get("discover") else 0)
                + (5 if a.get("monarch") else 0) + (12 if a.get("extra_turn") else 0) + 4 * a.get("poison", 0)
                + a.get("investigate", 0) + (a.get("connive", 0) if not a.get("connive_type") or any(a["connive_type"] in c["subtypes"] for c in creatures) else 0) + a.get("explore", 0) + 0.3 * (a.get("scry", 0) + a.get("surveil", 0))
                + (4 if a["polymorph"] else 0) + 3 * a.get("put_land", 0) + a["assimilate"] * 6 + a["mill"] * 0.1
                + (max(a["group_draw"]["cards"], 2) * (2 + 2 * len(draw_punishers)) if a["group_draw"] else 0)
                + counter_worth(a["counters"]) + (a["raise"]["power"] if a.get("raise") else 0)
                + (3 * len(unprepared()) if a.get("prepare_all") else 0) + (3 if a.get("prepare_one") and unprepared() else 0)
                + (4.5 if a.get("mv_tokens") else 0)  # about three tokens a spell
                + (4 if a.get("burden") else 0)  # The One Ring: more cards each turn
                + (scaled_tokens_count(a["token_scale"]) * a["token_scale"]["power"] * 4 if a.get("token_scale") else 0))

    def raisable() -> list[dict]:
        return [c for c in yard if c.get("creature") and c.get("profile")]

    def raise_dead(raised: dict, turn: int) -> None:
        """A creature card in your graveyard comes back as a token copy with a set power (The Scarab God)."""
        options = raisable()
        if not options:
            return
        card = max(options, key=castable_value)
        yard.remove(card)
        profile = {**card["profile"], "power": raised["power"], "subtypes": card["profile"]["subtypes"] | {raised["type"]},
                   "self_scaling": None}
        deal_each(resolve({**card, "profile": profile, "is_token": True}, turn))

    def artifact_count() -> int:
        return (sum(1 for s in table.battlefield if s.get("artifact")) + junk_artifacts + mutagens[0]
                + sum(1 for p in permanents if "Artifact" in (p["card"].get("type_line") or ""))
                + sum(1 for c in creatures if "Artifact" in c["subtypes"] and not any(p["creature"] is c for p in permanents)))

    def discard(n: int) -> list:
        """Throw away what is least needed: a spare land, else the most expensive card. Returns what went."""
        gone = []
        for _ in range(min(n, len(table.hand))):
            held = [c for c in table.hand if "until" not in c]  # a card only exiled to be played can't be discarded
            if not held:
                break
            lands = [c for c in held if c.get("kind") == "land"]
            card = lands[0] if len(lands) > 2 else max(held, key=lambda c: (c.get("kind") != "land", c.get("mv", 0)))
            table.hand.remove(card)
            discarded_on[0] = turn_now
            if not any(p["profile"]["exile_discards"] for p in permanents):  # Necropotence exiles what is discarded
                binned[0] += 1
                yard.append(card)
                if card.get("kind") == "land":
                    lands_to_yard([card], turn_now)
            gone.append(card)
            if card.get("edgar_back"):
                owed_edgar[0] += 1
            doom_tossed(card)
            for perm in list(permanents):  # Green Goblin
                if card.get("kind") == "land" and perm["profile"]["discard_land"]:
                    treasure(turn_now, 1)
                if card.get("kind") != "land" and perm["profile"]["discard_other"]:
                    goblins = [c for c in creatures if perm["profile"]["discard_other"] in c["subtypes"]]
                    if goblins:
                        add_counters(max(goblins, key=power_of), 1)
        if any(c.get("kind") == "land" for c in gone):
            for _ in hive("doom_lands"):
                deal_each(2)
        return gone

    def turn_cond_holds(cond: tuple, turn: int, perm: dict | None = None) -> bool:
        kind, need = cond
        if kind == "always":
            return True
        if kind == "self_tapped":
            return bool(perm and perm["creature"] is not None and perm["creature"].get("tapped") == turn)
        if kind == "attacked":
            return any(c.get("tapped") == turn for c in creatures)
        if kind == "big":
            return any(power_of(c) >= need for c in creatures)
        if kind == "total":
            return sum(power_of(c) for c in creatures) >= need
        if kind == "spells":
            return spells_this_turn >= need
        if kind == "both_kinds":
            return any(c.get("creature") for c in cast_this_turn) and any(not c.get("creature") for c in cast_this_turn)
        if kind == "gained":
            return gained >= need
        if kind == "drew":
            return table.drawn >= need
        if kind == "lost":
            return damage - damage_turn_start >= need
        if kind == "tapped":
            return sum(1 for c in creatures if c.get("tapped") == turn) >= need
        if kind == "lands":
            return sum(1 for p in table.battlefield if p["land"]) >= need
        if kind == "died":
            return deaths_turn >= need
        if kind == "none_of":
            return not any(need in c["subtypes"] for c in creatures if not (perm and c is perm["creature"]))
        return spells_this_turn == 0

    def spare_to_discard() -> bool:
        """Whether a rummage can throw something away that is not needed: a land with plenty on the table, or a crowded hand."""
        lands_in_play = sum(1 for p in table.battlefield if p["land"])
        return bool(table.hand) and ((lands_in_play >= 5 and any(c.get("kind") == "land" for c in table.hand)) or len(table.hand) >= 6)

    def regrow(kind: str, n: int) -> bool:
        """Returns the best fitting cards of the graveyard to the hand (a Regrowth, an Eternal Witness); with n == 0 only asks if there is one.
        The dearest spell that does something comes first, a land only when nothing else fits or it is what was asked for."""
        what, _, cap = kind.partition("<=")  # "permanent<=3": with mana value 3 or less

        def fits(c: dict) -> bool:
            line = (c.get("type_line") or "").split("//")[0]
            if cap and c.get("mv", 0) > int(cap):
                return False
            kind = what
            if kind == "creature":
                return "Creature" in line
            if kind == "nonland":
                return "Land" not in line
            if kind == "instant or sorcery":
                return bool(re.search(r"Instant|Sorcery", line))
            if kind in ("artifact or enchantment", "creature or land", "creature or spacecraft"):
                return any(k.capitalize() in line for k in kind.split(" or "))
            if kind in ("instant", "sorcery", "artifact", "land", "enchantment", "planeswalker"):
                return kind.capitalize() in line
            if kind == "permanent":
                return not re.search(r"Instant|Sorcery", line)
            return True
        pool = [c for c in yard if fits(c) and not c.get("is_token") and not c.get("self_exile")]
        if n == 0:
            return bool(pool)
        for _ in range(n):
            if not pool:
                break
            best = max(pool, key=lambda c: (c.get("kind") != "land", castable_value(c) if c.get("profile") else 0, c.get("mv", 0)))
            pool.remove(best)
            yard.remove(best)
            table.hand.append(best)
        return True

    hand_cards = [(c, c["hand_rule"]) for c in deck if c.get("hand_rule")]
    if commander and (commander.get("profile") or {}).get("hand_size"):
        hand_cards.append((commander, commander["profile"]["hand_size"]))
    protected = set().union(*(set(x["pieces"]) for x in combos)) if combos else set()

    def hand_limit() -> int | None:
        """The most cards kept at the end of the turn: 7, or what the permanents out say; None when there is no maximum."""
        out = table.on_battlefield_names() | on_battlefield
        limit, plus = 7, 0
        for card, rule in hand_cards:
            if not _name_keys(card.get("name", "")) & out:
                continue
            if rule.get("none"):
                return None
            limit = rule.get("is", limit)
            plus += rule.get("plus", 0)
        return limit + plus

    def hand_value(c: dict) -> float:
        """What a card in hand is worth keeping at the end of the turn, for what to cycle or discard first: the pieces of a combo
        and tutors above all, then lands the board still needs, mana, draw, the cards the clock casts, and last the rest."""
        if _name_keys(c.get("name", "")) & protected:
            return 1000
        if c.get("tutor"):
            return 100
        lands_out = sum(1 for p in table.battlefield if p["land"])
        if c["kind"] == "land":
            rank = next((i for i, x in enumerate(x for x in table.hand if x["kind"] == "land") if x is c), 0)
            return 40 if lands_out + rank < 8 else -5
        if c["kind"] in ("rock", "dork", "landramp"):
            return 20 if lands_out < 9 else 3
        if c.get("draw"):
            return 14
        if c.get("protect"):
            return 6
        if c.get("profile"):
            return min(castable_value(c), 12) + 1
        return 0.5

    def end_of_turn_hand(sources: list) -> list:
        """Cycle what is least needed with the mana left over (a dead card, or what the hand limit would throw away anyway),
        then discard down to the maximum hand size. What goes to the graveyard can come back."""
        limit = hand_limit()
        for card in [c for c in table.hand if (c.get("cycling") or {}).get("x") and "until" not in c]:  # Shark Typhoon: all the mana left over is the X of a flying Shark
            size = len(sources) - card["cycling"]["cost"]
            if size < 2 or hand_value(card) >= 14:
                continue
            paid = _pay(sources, card["cycling"]["pips"], len(sources))
            if paid is None:
                continue
            sources = paid
            table.hand.remove(card)
            yard.append(card)
            make_tokens([(1, size, frozenset({"Shark"}), False, size, frozenset({"flying"}))], turn_now)
        while True:
            held = [c for c in table.hand if "until" not in c]
            options = [c for c in held if c.get("cycling") and not c["cycling"].get("x") and c["cycling"]["cost"] <= len(sources)]
            if not options:
                break
            card = min(options, key=hand_value)
            lands_short = card["cycling"]["land"] and table.lands_seen() < 6
            if not (lands_short or hand_value(card) < 2 or (limit is not None and len(held) > limit)):
                break
            paid = _pay(sources, {}, card["cycling"]["cost"])
            if paid is None:
                break
            sources = paid
            table.hand.remove(card)
            yard.append(card)
            kind = card["cycling"]["land"]
            if card["cycling"].get("type"):  # Halflingcycling: a card of that type from the library to the hand
                word = card["cycling"]["type"]
                found = next((c for c in table.library if word in (c.get("type_line") or "").lower()), None)
                if found is not None:
                    table.library.remove(found)
                    table.hand.append(found)
            elif kind:  # landcycling: a land from the library to the hand
                found = next((c for c in table.library if c["kind"] == "land" and (kind in ("basic", "land") and c.get("basic") or kind in c.get("types", ()))), None)
                if found is not None:
                    table.library.remove(found)
                    table.hand.append(found)
            else:
                table.draw(1)
        yard.extend(table.cleanup(limit, hand_value))
        return sources

    def spells_wake(card: dict, turn: int) -> None:
        if card.get("creature") or card.get("mv", 0) < 4:
            return
        for perm in permanents:
            car = perm.get("vehicle")
            if perm["profile"]["cast_crews"] and car is not None and not any(car is c for c in creatures):
                car["crewed"] = turn
                creatures.append(car)
                perm["creature"] = car

    def free_cast(card: dict, turn: int) -> None:
        """Cast a card without paying for it (cascade, Ur-Sphinx)."""
        nonlocal cast_count
        cast_count += 1
        on_spell_cast(card, turn, paid_here=False)
        if card.get("profile"):
            deal_each(resolve(card, turn))
        elif card.get("kind") in ("rock", "dork"):
            table.battlefield.append({"makes": card["makes"], "amount": card["amount"], "ready_turn": turn + 1, "land": False,
                                      "artifact": card["kind"] == "rock", "only": card.get("only"), "upgrade": card.get("upgrade")})
            if card["kind"] == "rock":
                artifact_entered(turn, card=card)
        elif card.get("draw"):
            table.start(card["draw"])
            riders(card, turn)
        elif not card.get("permanent", True):
            yard.append(card)

    def yard_fodder(cost: tuple) -> list:
        """The graveyard cards an ability may exile as its price: the cheapest first."""
        return sorted((c for c in yard if (not cost[1] or c.get("creature")) and not (c.get("profile") or {}).get("yard_use")), key=lambda c: c.get("mv", 0))

    def untapped_bodies(besides, turn: int) -> list:
        return [c for c in creatures if c is not besides and c.get("tapped") != turn]

    def discount_for(kind: str) -> int:
        if kind == "town":
            return sum(1 for x in table.battlefield if x["land"] and "town" in x.get("types", ()))
        return sum(1 for q in permanents if kind.capitalize() in (q["card"].get("type_line") or ""))

    def land_to_give_up():
        """A land of the table that can be given up (Aggressive Mining, Hammer of Purphoros) while the rest still cast the dearest card in hand."""
        plain = [e for e in table.battlefield if e["land"] and not e.get("manland") and not e.get("saga")]
        need = max([5] + [c.get("mv", 0) for c in table.hand if c["kind"] != "land"])
        return plain[-1] if len(plain) > need else None

    def play_from_top(turn: int) -> None:
        """Bolas's Citadel: the top card of the library is played if it is a land (while a land drop is left) or cast for its mana
        value in life, one after another, until the life set aside for it is gone or the top card can't be played."""
        nonlocal citadel_life, lost
        if not any(p["profile"]["top_play"] for p in permanents):
            return
        for _ in range(10):
            if not table.library:
                return
            top = table.library[0]
            if top["kind"] == "land":
                if table.land_drops - table.drops_used + table.extra_now <= 0:
                    return
                table.hand.append(table.library.pop(0))
                for land in table.play_extra(turn):
                    land_arrived(land, turn)
                    land_entered(turn)
                continue
            pay = int(top.get("mv") or 0)
            if citadel_life + pay > CITADEL_LIFE:
                return
            citadel_life += pay
            lost += pay
            free_cast(table.library.pop(0), turn)

    def cascade(limit: int, turn: int) -> None:
        at = next((i for i, c in enumerate(table.library) if c.get("kind") != "land" and c.get("mv", 0) < limit), None)
        if at is None:
            return
        card = table.library.pop(at)
        passed = table.library[:at]
        del table.library[:at]
        rng.shuffle(passed)
        table.library.extend(passed)
        free_cast(card, turn)

    def etb_effects(perm: dict) -> list[dict]:
        """What a permanent does on entering, as effects to apply again (a blink): tokens, drain, life, cards, and its special ones."""
        p = perm["profile"]
        first = {**_effects_in(""), "tokens": list(p["tokens"]), "each": p["drain"], "each_red": p["drain_red"], "gain": p["gain"], "mill": p["mill"],
                 "one": p["burn"], "one_damage": True, "one_red": p["burn_red"]}
        if p["scaling"]:  # Gray Merchant: what it counts is read when it comes back
            first["scaling"] = {"kind": p["scaling"], "red": p["scaling_red"], "one": p["scaling_one"]}
        return [first, *p["etb_special"]]

    def blink(turn: int) -> None:
        """Exile a permanent of yours and return it: what it does on entering happens again. The one with the most to repeat."""
        options = [(sum(effect_value(e) for e in etb_effects(p)) + 1.5 * (p["card"].get("draw") or {}).get("net", 0)
                    + (scaling_value(p["profile"]["scaling"]) if p["profile"]["scaling"] else 0), p) for p in permanents
                   if not p.get("emblem") and (p["profile"]["creature"] or p["profile"]["tokens"] or p["profile"]["etb_special"])]
        options = [(v, p) for v, p in options if v > 0 and (p["creature"] is not None or not p["profile"]["creature"])]
        if not options:
            return
        perm = max(options, key=lambda vp: vp[0])[1]
        for e in etb_effects(perm):
            apply_effects(e, turn, perm["creature"])
        if perm["card"].get("draw"):
            table.start(perm["card"]["draw"], 1)

    def apply_effects(a: dict, turn: int, source: dict | None = None) -> None:
        nonlocal lost, junk_artifacts
        if a.get("price"):
            owed.append((a["price"], a, source))
            return
        if a.get("counter_trade"):  # Dyadrine: two creatures give up a counter each for a card and a Robot
            donors = sorted((c for c in creatures if c["counters"] > 0), key=lambda c: -c["counters"])[:2]
            if len(donors) == 2:
                for c in donors:
                    c["counters"] -= 1
                table.draw(1)
                make_tokens([(1, 2, frozenset({"Robot", "Artifact"}), False, 2, frozenset())], turn)
        if a.get("creatures_min") and len(creatures) < a["creatures_min"]:
            return
        if a.get("big_needed") and not any(power_of(c) >= a["big_needed"] for c in creatures):
            return
        if a.get("swarm_needed") and sum(1 for c in creatures if c["ready"] <= turn and may_attack(c)) < a["swarm_needed"]:
            return
        if a.get("haste_one"):  # Surrak: the biggest creature still waiting can attack now
            waiting_ones = [c for c in creatures if c["ready"] > turn]
            if waiting_ones:
                max(waiting_ones, key=power_of)["ready"] = turn
        if a.get("hit_dig") and source is not None:  # Barrowgoyf: mill what it hit for, keep a creature
            top = table.library[:max(0, power_of(source))]
            mill(len(top))
            kept = max((c for c in top if c.get("creature")), key=lambda c: c.get("mv", 0), default=None)
            if kept is not None and kept in yard:
                yard.remove(kept)
                table.hand.append(kept)
        if a.get("wheel"):
            discard(len(table.hand))
            table.draw(a["wheel"])
        if a.get("knoll") and damage - damage_turn_start > len(table.hand):
            discard(len(table.hand))
            table.draw(damage - damage_turn_start)
        if a.get("etb_toll"):  # Balduvian Horde, Faerie Impostor: pay it or the creature goes
            mine = next((p for p in permanents if p["creature"] is source), None) if source is not None else None
            if a["etb_toll"] == "random":
                paid_toll = bool(table.hand)
                if paid_toll:
                    gone_card = table.hand.pop(rng.randrange(len(table.hand)))
                    yard.append(gone_card)
            else:
                others = [p for p in permanents if p["creature"] is not None and p["creature"] is not source and not p["commander"]]
                paid_toll = bool(others)
                if paid_toll:
                    home = min(others, key=lambda p: (power_of(p["creature"]), -p["card"].get("mv", 0)))
                    permanents.remove(home)
                    creatures[:] = [c for c in creatures if c is not home["creature"]]
                    refresh()
                    if not home["card"].get("is_token"):
                        table.hand.append(home["card"].get("base") or home["card"])
            if not paid_toll and mine is not None:
                give_up_permanent(mine, turn)
        if a.get("plan"):
            plan_counter(a)
        if a.get("special"):
            step_special(a, turn)
        if a.get("bounce_self"):
            gone = next((p for p in permanents if any(a is t for t in p["profile"]["creature_arrivals"])), None)
            if gone is not None:
                permanents.remove(gone)
                refresh()
                table.hand.append(gone["card"].get("base") or gone["card"])
        if a.get("tribe_temp") and source is not None:
            boost = toughness_of(source)
            for c in creatures:
                if c is not source and (a["tribe_temp"] in c["subtypes"] or "Changeling" in c["subtypes"]):
                    c["temp"] = c.get("temp", 0) + boost
        if a.get("blink"):
            blink(turn)
        lost += a.get("lose", 0)
        gain_life(a.get("gain", 0))
        if a.get("gain_per") == "others":
            gain_life(sum(1 for c in creatures if c is not source))
        elif a.get("gain_per") == "elves":
            gain_life(sum(1 for c in creatures if "Elf" in c["subtypes"] and may_attack(c)))
        if a.get("equipped_hit"):
            deal_one(sum(1 for c in creatures if any(item["on"] is c for item in equipment)))
        if a.get("trade"):  # a spare Food, Clue or token goes for a card
            small = [c for c in creatures if c["token"] and power_of(c) <= 1 and c is not source]
            if junk_artifacts and a["trade"] != "creature":
                junk_artifacts -= 1
                gave_up(turn, token=True)
                table.draw(1)
            elif small and a["trade"] != "artifact":
                give_up(small[0], turn)
                table.draw(1)
        make_tokens(a["tokens"] if not a.get("only_without") or not any(a["only_without"] in c["subtypes"] for c in creatures) else [], turn)
        if a.get("put_land"):  # a land from the hand onto the battlefield, outside the land drop
            before = len(table.battlefield)
            table.take({"net": 0, "engine": False, "put_land": "untapped"})
            if len(table.battlefield) > before:
                land_entered(turn)
        if a.get("evade"):
            options = [c for c in creatures if c["ready"] <= turn and c.get("tapped") != turn and may_attack(c) and power_of(c) <= a["evade"]]
            if options:
                max(options, key=power_of)["evaded"] = turn
        if a.get("token_scale"):
            rule = a["token_scale"]
            make_tokens([(scaled_tokens_count(rule), rule["power"], rule["types"], False, rule["tough"], frozenset())], turn)
        mill(a["mill"])
        boost_all = artifact_count() if a.get("team_temp") == "artifacts" else a.get("team_temp") or 0
        for c in creatures if boost_all else ():  # "creatures you control get +1/+0 until end of turn"
            c["temp"] = c.get("temp", 0) + boost_all
        for _ in range(a["assimilate"]):
            before = len(creatures)
            assimilate(turn, bool(a.get("assimilate_own")))
            if a.get("saga_bot"):
                for body in creatures[before:]:
                    body["saga_bot"] = True
        if a.get("mary"):  # a random face, or the one you like after a discard
            drain = {**_boosted(_effects_in(""), False), "each": 2, "gain": 2}
            if discarded_on[0] == turn:
                apply_effects(drain, turn, source)
            else:
                face = rng.randrange(3)
                if face == 0:
                    treasures(turn, 1)
                elif face == 1:
                    table.draw(1)
                else:
                    apply_effects(drain, turn, source)
        if a.get("raise_artifacts"):  # Technomancer: as much as the total mana value allows
            room = a["raise_artifacts"]
            for card in sorted((c for c in yard if c.get("creature") and c.get("profile") and "Artifact" in (c.get("type_line") or "")), key=lambda c: -c.get("mv", 0)):
                if card.get("mv", 0) <= room and any(card is x for x in yard):
                    room -= card.get("mv", 0)
                    yard.remove(card)
                    deal_each(resolve(card, turn))
        if a.get("override"):  # Collective Override: a card for each attacker, and with a commander a Borg for each too
            count = len(attackers_to_be(turn))
            table.draw(count)
            if count and any(p["commander"] for p in permanents):
                make_tokens([(count, 1, frozenset({"Artifact", "Borg"}), False, 1, frozenset())], turn)
        if a.get("temur_will"):  # Will of the Temur: cards for your biggest permanent; with a commander a 4/4 flying Dragon copy as well
            biggest = max((p["card"].get("mv", 0) for p in permanents), default=0)
            both = any(p["commander"] for p in permanents)
            if biggest >= 4 or both:
                table.draw(min(10, biggest))
            if both or biggest < 4:
                models = [p for p in permanents if "Legendary" not in (p["card"].get("type_line") or "") and p["profile"] and not p.get("emblem")]
                if models:
                    model = max(models, key=lambda p: p["card"].get("mv", 0))
                    copied = {**model["profile"], "creature": True, "power": 4, "toughness": 4, "subtypes": set(model["profile"]["subtypes"]) | {"Dragon"},
                              "keywords": frozenset(model["profile"]["keywords"] or ()) | {"flying"}}
                    deal_each(resolve({**model["card"], "profile": copied, "is_token": True, "permanent": True, "draw": None}, turn))
        if a.get("gentleman"):
            owed.append((3, {"gentleman": True}, None))
        if a.get("zabu"):
            new_creature(2, {"Cat"}, False, token_ready(turn), tough=2)["landfall_grow"] = True
        if a.get("attack_mill"):
            mill(a["attack_mill"])
        if a.get("yard_free"):
            again = max((c for c in yard if re.search(r"Instant|Sorcery", c.get("type_line") or "") and c.get("profile") and c.get("mv", 0) <= a["yard_free"]),
                        key=castable_value, default=None)
            if again is not None:
                yard.remove(again)
                free_cast({**again, "is_copy": True}, turn)
        if a.get("steward_in"):
            found = sorted((c for c in yard if c.get("kind") == "land"), key=lambda c: -len(c.get("makes") or ()))[:3]
            for c in found:
                yard.remove(c)
            if permanents and permanents[-1]["profile"]["hive"].get("steward"):
                permanents[-1]["exiled_lands"] = found
        if a.get("welcome"):
            table.draw(2)
            discard(1)
            nonlocal_lost(2)
            if binned[0]:
                for _ in range(binned[0]):
                    zombie(turn)
        if a.get("hero_return") and (card := best_in_yard(lambda c: c.get("creature"))) is not None:
            return_to_play(card, turn)
            if is_hero(card) and permanents[-1]["card"] is card and permanents[-1]["creature"] is not None:
                add_counters(permanents[-1]["creature"], 2)
        if a.get("necromancer") and (card := best_in_yard(lambda c: c.get("creature") and {"Vampire", "Wizard"} & set(c["profile"]["subtypes"]))) is not None:
            return_to_play(card, turn)
        if a.get("dusk_draw"):
            vamps = sum(1 for c in creatures if "Vampire" in c["subtypes"])
            if "Vampire" in (entering_card[0] or {}).get("type_line", "") and not any(c.get("card") is entering_card[0] for c in creatures):
                vamps += 1  # itself, whose body is not down yet
            table.draw(vamps)
            nonlocal_lost(vamps)
        if a.get("pact"):
            kind = popular("creature").capitalize()
            size = sum(1 for c in creatures if kind in c["subtypes"])
            table.draw(size)
            nonlocal_lost(size)
        if a.get("awaken"):  # noncreature artifacts fight this turn (Depthshaker's are gone after it)
            size, doomed = a["awaken"]
            for perm in [p for p in permanents if "Artifact" in (p["card"].get("type_line") or "") and p["creature"] is None
                         and p.get("vehicle") is None and p["card"].get("kind") != "land"][:12]:
                if perm is permanents[-1]:
                    continue
                body = new_creature(size, {"Artifact"}, False, turn if doomed or perm.get("drew_at", (turn,))[0] < turn else turn + 1, token=False)
                body["animated"] = True
                if doomed:
                    doomed_artifacts.append(perm)
        if a.get("deepglow"):
            for c in creatures:
                if c["counters"]:
                    add_counters(c, c["counters"])
            for perm in permanents:
                if perm["profile"]["loyalty"]:
                    pw_loyalty[id(perm)] = 2 * starting_loyalty(perm)
            for holder in [*permanents, *vehicles]:
                if holder.get("charge"):
                    holder["charge"] *= 2
            charge_check()
        if a.get("metamorph"):  # a copy of the best thing you have, in its place
            mimic = lambda c: any(x.get("metamorph") for x in (c.get("profile") or {}).get("etb_special", ()))
            own = next((p for p in reversed(permanents) if mimic(p["card"])), None)
            kind = a["metamorph"]
            fits = lambda p: ("Artifact" in (p["card"].get("type_line") or "") if kind == "artifact" else
                              p["creature"] is not None or "Artifact" in (p["card"].get("type_line") or "") if kind is True
                              else p["creature"] is not None or (kind == "spark" and bool(p["profile"]["loyalty"])))
            best = max((p for p in permanents if fits(p) and p["card"].get("profile") and not mimic(p["card"])), key=lambda p: castable_value(p["card"]), default=None)
            if own is not None and best is not None:
                permanents.remove(own)
                if own["creature"] is not None:
                    creatures[:] = [c for c in creatures if c is not own["creature"]]
                copy_artifact(best["card"], turn, plain=True)
                if kind == "ego" and permanents and permanents[-1]["creature"] is not None:
                    add_counters(permanents[-1]["creature"], own["card"].get("_x", 0))
                if kind == "spark" and permanents and permanents[-1]["card"].get("name") == best["card"].get("name"):
                    if permanents[-1]["creature"] is not None:
                        add_counters(permanents[-1]["creature"], 1)
                    elif permanents[-1]["profile"]["loyalty"]:
                        pw_loyalty[id(permanents[-1])] = starting_loyalty(permanents[-1]) + 1
        if a.get("wake"):
            for card in [c for c in yard if "Artifact" in (c.get("type_line") or "") and c.get("profile") and c.get("kind") != "land"]:
                yard.remove(card)
                deal_each(resolve(card, turn))
                if permanents and permanents[-1]["creature"] is not None:
                    permanents[-1]["creature"]["ready"] = permanents[-1]["creature"]["sick"] = turn
        if a.get("gnomes") and source is not None:
            make_tokens([(power_of(source), 1, frozenset({"Artifact", "Gnome"}), False, 1, frozenset())], turn)
        if a.get("courser"):
            courser(turn)
        if a.get("dragon_dig") and table.library:
            top = table.library[:a["dragon_dig"]]
            found = max((c for c in top if c.get("creature") and c.get("profile") and "Dragon" in (c.get("type_line") or "")), key=castable_value, default=None)
            rest = [c for c in top if c is not found]
            del table.library[:a["dragon_dig"]]
            rng.shuffle(rest)
            table.library.extend(rest)
            if found is not None:
                deal_each(resolve(found, turn))
        if a.get("nogi") and source is not None and sum(1 for c in creatures if "Dragon" in c["subtypes"]) >= 3:
            source["temp"] = source.get("temp", 0) + max(0, 5 - power_of(source))
        if a.get("brood"):
            hit_for = sum(power_of(c) for c in creatures if "Dragon" in c["subtypes"])
            best = max((c for c in table.hand if c.get("permanent") and c.get("profile") and c.get("kind") != "land" and c.get("mv", 0) <= hit_for),
                       key=castable_value, default=None)
            if best is not None:
                table.hand.remove(best)
                deal_each(resolve(best, turn))
        if a.get("parapet"):
            for perm in hive("parapet"):
                when, used = perm.get("judged", (0, 0))
                used = used if when == turn else 0
                modes = perm["profile"]["hive"]["parapet"]
                if used < len(modes):
                    perm["judged"] = (turn, used + 1)
                    if modes[used] == "burn":
                        deal_others(4)
                    elif table.library:
                        table.hand.append({**table.library.pop(0), "until": turn})
        if a.get("avalanche"):
            table.draw(sum(1 for c in creatures if power_of(c) >= 4))
            for c in creatures:
                c["temp"] = c.get("temp", 0) + len(table.hand)
        if a.get("stampede"):
            wild = (opponents + 2) // 2  # the table splits the vote
            for _ in range(wild):
                found = next((c for c in table.library if c.get("creature") and c.get("profile")), None)
                if found is not None:
                    table.library.remove(found)
                    deal_each(resolve(found, turn))
            rng.shuffle(table.library)
            for _ in range(opponents + 1 - wild):
                best = max((c for c in table.hand if c.get("permanent") and c.get("profile") and c.get("kind") != "land"), key=castable_value, default=None)
                if best is not None:
                    table.hand.remove(best)
                    deal_each(resolve(best, turn))
        if a.get("lander"):
            landers[0] += a["lander"]
        if a.get("yard_land"):
            buried = next((c for c in yard if c.get("kind") == "land"), None)
            if buried is not None:
                land_from_yard(buried, turn, True)
        if a.get("must_sac"):
            must_sacrifice(turn, source)
        if a.get("wastewake"):  # a spare land from hand or play, for a card
            spare = next((c for c in table.hand if c.get("kind") == "land"), None)
            if spare is not None and sum(1 for c in table.hand if c.get("kind") == "land") > 1:
                table.hand.remove(spare)
                yard.append(spare)
                lands_to_yard([spare], turn)
                table.draw(1)
            elif land_to_give_up() is not None:
                give_up_land(land_to_give_up(), turn)
                table.draw(1)
            else:
                discard(1)
        if a.get("faun"):
            while True:
                spare = next((c for c in table.hand if c.get("kind") == "land"), None)
                back = max((c for c in yard if c.get("permanent") and c.get("kind") != "land" and c.get("profile")), key=castable_value, default=None)
                if spare is None or back is None:
                    break
                table.hand.remove(spare)
                yard.remove(back)
                yard.append(spare)
                lands_to_yard([spare], turn)
                table.hand.append(back)
        if a.get("land_ghost"):
            size = sum(1 for c in yard if c.get("kind") == "land")
            if size:
                make_tokens([(1, size, frozenset({"Shapeshifter"}), False, size, frozenset({"deathtouch"}))], turn)
        if a.get("yard_instant"):  # Torrential Gearhulk: free from the graveyard, then exiled
            again = max((c for c in yard if "Instant" in (c.get("type_line") or "") and c.get("profile")), key=castable_value, default=None)
            if again is not None:
                yard.remove(again)
                free_cast({**again, "is_copy": True}, turn)
        if a.get("copy_best"):
            models = [p for p in permanents if p["creature"] is not None and "Legendary" not in (p["card"].get("type_line") or "")]
            model = max(models, key=lambda p: (power_of(p["creature"]), p["card"].get("mv", 0)), default=None)
            if model is not None:
                for _ in range(a["copy_best"]):
                    deal_each(resolve({**model["card"], "is_token": True, "permanent": True, "draw": None}, turn))
        if a.get("mog"):
            used_this_turn.add("mog")
        if a.get("team_temp_attackers"):
            for c in creatures:
                if c["ready"] <= turn and may_attack(c):
                    c["temp"] = c.get("temp", 0) + a["team_temp_attackers"]
        if a.get("thirst"):  # three cards, then one artifact thrown away, or two cards
            table.draw(3)
            relics = [c for c in table.hand if "Artifact" in (c.get("type_line") or "") and "until" not in c]
            if relics:
                gone = min(relics, key=lambda c: (c.get("kind") == "land", c.get("mv", 0)))
                table.hand.remove(gone)
                yard.append(gone)
            else:
                discard(2)
        if a.get("hub"):  # Transwarp Hub
            looked, keep = a["hub"]
            looked_at = [table.library.pop(0) for _ in range(min(looked, len(table.library)))]
            kept = sorted((c for c in looked_at if "Artifact" in (c.get("type_line") or "")), key=relic_worth, reverse=True)[:keep]
            table.hand.extend(kept)
            for c in looked_at:
                if not any(c is k for k in kept):
                    yard.append(c)
        if a.get("bots_temp"):
            for c in creatures:
                if "Artifact" in c["subtypes"]:
                    c["temp"] = c.get("temp", 0) + a["bots_temp"]
        if a.get("give_back"):  # the assimilated creature goes home
            creatures[:] = [c for c in creatures if not c.get("saga_bot")]
        if a.get("pump_foes"):  # Korok: attackers are split among as many opponents as there are creatures to send
            foes = min(len(standing()), sum(1 for c in creatures if c["ready"] <= turn and may_attack(c)))
            for c in creatures:
                c["temp"] = c.get("temp", 0) + foes
        if a.get("copy_art_token"):  # Jurati
            model = max((c for c in creatures if c.get("token") and "Artifact" in c["subtypes"]), key=lambda c: c["power"] + c["bonus"], default=None)
            if model is not None:
                new_creature(model["power"], set(model["subtypes"]), False, token_ready(turn), tough=model["tough"], kw=model["kw"])
        if a.get("sultai_will"):  # lands back from the graveyard; with a commander the counters too
            both = any(p["commander"] for p in permanents)
            lands_back = sum(1 for c in yard if c.get("kind") == "land")
            if both or lands_back >= 2:
                mill(3)
                return_lands(turn)
            if (both or lands_back < 2) and creatures:
                add_counters(max(creatures, key=lambda c: (may_attack(c), power_of(c))), sum(1 for e in table.battlefield if e["land"]))
        if a.get("art_counter"):  # untap an artifact: a counter on your biggest artifact creature, else a rock taps once more
            mine = max((c for c in creatures if "Artifact" in c["subtypes"]), key=lambda c: (may_attack(c), power_of(c)), default=None)
            if mine is not None:
                add_counters(mine, 1)
            else:
                rock = max((e for e in table.battlefield if e.get("artifact") and not e["land"] and not e.get("once")), key=lambda e: e["amount"], default=None)
                if rock is not None:
                    table.battlefield.append({"makes": rock["makes"], "amount": rock["amount"], "ready_turn": turn, "land": False, "once": True})
        if a.get("x_lands"):  # Worldsoul's Rage: lands from your hand and graveyard onto the battlefield tapped
            found = [c for c in [*table.hand, *yard] if c.get("kind") == "land"][:a["x_lands"]]
            for land in found:
                (table.hand if any(land is c for c in table.hand) else yard).remove(land)
                table.battlefield.append(table.land_entry(land, turn, True))
                land_arrived(land, turn)
        if a.get("bolas"):  # Disciple of Bolas: the biggest creature you can spare becomes cards and life
            spare = [c for c in creatures if c is not source and c.get("card") is not commander]
            if spare:
                given = max(spare, key=lambda c: (c["token"], power_of(c)) if c["token"] and power_of(c) >= 3 else (False, power_of(c)))
                size = power_of(given)
                if size > 0:
                    give_up(given, turn)
                    table.draw(size)
                    gain_life(size)
        if a.get("take_rock"):  # Grasping Tentacles: an artifact from the eight they milled, counted as a plain mana rock
            rock = {"type_line": "Artifact", "kind": "rock", "makes": set(deck_colors), "amount": 1}
            table.battlefield.append({"makes": set(deck_colors), "amount": 1, "ready_turn": turn + 1, "land": False, "artifact": True})
            artifact_entered(turn, card=rock)
        if a.get("cube"):  # Borg Cube: assimilate what it holds, else take a creature to hold (yours, for its entering again)
            if cube_hold:
                assimilate(turn, False, cube_hold.pop())
            else:
                again = [p for p in permanents if p["creature"] is not None and p["card"] is not commander and not p["card"].get("is_token")
                         and p["card"].get("creature") and (p["profile"]["etb_special"] or p["profile"]["tokens"])]
                if again:
                    taken = max(again, key=lambda p: castable_value(p["card"]))
                    cube_hold.append(taken["card"].get("printed", taken["card"]))
                    remove_creature(taken["creature"], turn, exiled=True)
        if a["polymorph"] and weak_creatures():
            remove_creature(weak_creatures()[0], turn, exiled=True)
            reveal_into_play(a["polymorph"], turn)
        scaled = a.get("scaling")
        if scaled:
            (deal_one if scaled.get("one") else deal_each)(hit(scaling_value(scaled["kind"]), scaled["red"]))
        if a["each"]:
            deal_each(hit(a["each"], a["each_red"]))
        if a["one"]:
            if a.get("one_any"):
                aim(a["one"], a["one_red"], turn)
            else:
                deal_one(hit(a["one"], a["one_red"]))
        if a["draw"]:
            table.draw(a["draw"], a.get("until"))
        if a.get("draw_per"):
            table.draw(scaling_value(a["draw_per"]), a.get("until"))
        tossed = discard(a.get("discard", 0))
        looter = next((p for p in permanents if source is not None and (p["creature"] is source or p is source) and p["profile"]["hive"].get("loot_charge")), None)
        if looter is not None and any(c.get("kind") != "land" for c in tossed):  # Seven of Nine: two counters on an artifact that uses them
            holder = next((p for p in permanents if any(p["profile"]["hive"].get(k) for k in ("charge_army", "commander_charges", "charge_taps", "door"))), None)
            if holder is not None:
                put_charge(holder, looter["profile"]["hive"]["loot_charge"])
        for _ in range(a.get("recruit", 0)):
            table.draw(1)
            if any(c.get("kind") != "land" for c in discard(1)):
                make_tokens([RECRUIT_TOKEN], turn)
        treasures(turn, a.get("treasure", 0))
        if a.get("tutor_hand"):  # the best fitting card of the library
            word, bound, side = a["tutor_hand"]
            def fits(c: dict) -> bool:
                line = (c.get("type_line") or "").lower()
                if c.get("kind") == "land" or c.get("is_token") or not (word == "" or any(w in line for w in word.split(" or "))):
                    return False
                return bound is None or (c.get("mv", 0) >= bound if side == "greater" else c.get("mv", 0) == bound if side == "exact" else c.get("mv", 0) <= bound)
            options = [c for c in table.library if fits(c)]
            if options:
                best = max(options, key=lambda c: (castable_value(c) if c.get("profile") else 0, c.get("mv", 0)))
                table.library.remove(best)
                table.hand.append(best)
            if a.get("discard_random") and table.hand:  # Curse-Marred Demon: the tutored card can be the one that goes
                gone = rng.choice(table.hand)
                table.hand.remove(gone)
                yard.append(gone)
        if a.get("mirror"):  # Cursed Mirror: a hasty copy of the best creature for a turn: it attacks, and what it does on entering happens again
            best = max((p for p in permanents if p["creature"] is not None), key=lambda p: power_of(p["creature"]), default=None)
            if best is not None and best["creature"] is not source:
                deal_each(power_of(best["creature"]))
                for e in etb_effects(best):
                    if not e.get("mirror"):
                        apply_effects(e, turn, best["creature"])
        if a.get("sac_draw"):  # Bontu: the Food, Clues and one-power tokens go for a card each (a Treasure is worth more as mana)
            gone = junk_artifacts
            junk_artifacts = 0
            for _ in range(gone):
                gave_up(turn, token=True)
            for body in [c for c in creatures if c["token"] and power_of(c) <= 1 and c is not source]:
                give_up(body, turn)
                gone += 1
            table.draw(gone)
        if a.get("dig") and a["dig"][0]:  # look at (or mill) the top N: the best card of the kind named goes to the hand, the rest to the bottom (or the graveyard)
            count, word, milling, else_counter = a["dig"]
            top = table.library[:count]
            kinds = [w for w in re.split(r" or |, ", word) if w]
            wanted = [c for c in top if any(k in (c.get("type_line") or "").lower() or (k == "land" and c.get("kind") == "land") for k in kinds)]
            pick = max(wanted, key=lambda c: (castable_value(c) if c.get("profile") else 0, c.get("mv", 0)), default=None)
            del table.library[:count]
            if pick is not None:
                top.remove(pick)
                table.hand.append(pick)
            elif else_counter:
                add_counters(source, 1)
            if milling:
                milled.extend(top)
                yard.extend(top)
            else:
                table.library.extend(top)
        if a.get("reveal_top") and table.library:  # Coiling Oracle: a land is played for free, anything else is a card
            top = table.library.pop(0)
            if top.get("kind") == "land":
                table.battlefield.append(table.land_entry(top, turn, False))
                land_arrived(top, turn)
                land_entered(turn)
            else:
                table.hand.append(top)
        for _ in range(a.get("land_top", 0)):  # a basic land to the top of the library: the next draw
            found = next((c for c in table.library if c.get("kind") == "land" and c.get("basic")), None)
            if found is not None:
                table.library.remove(found)
                table.library.insert(0, found)
        for _ in range(a.get("yard_top", 0)):  # Witch's Cottage: the best creature in the graveyard is the next draw
            found = max((c for c in yard if c.get("profile") and c["profile"]["creature"]), key=lambda c: c["profile"]["power"], default=None)
            if found is not None:
                yard.remove(found)
                left_yard(found)
                table.library.insert(0, found)
        for _ in range(a.get("entomb_one", 0)):  # the best creature of the library goes to the graveyard, for a reanimation spell
            pool = [c for c in table.library if c.get("profile") and c["profile"]["creature"]]
            if pool and any(c.get("reanimate") for c in table.hand):
                found = max(pool, key=lambda c: c["profile"]["power"])
                table.library.remove(found)
                yard.append(found)
        for _ in range(a.get("land_hand", 0)):  # a land from the library into the hand, for a later land drop
            found = next((c for c in sorted(table.library, key=lambda c: -len(c.get("makes", ())))
                          if c.get("kind") == "land" and not c.get("tapped_rule")), None) or next((c for c in table.library if c.get("kind") == "land"), None)
            if found is not None:
                table.library.remove(found)
                table.hand.append(found)
        for _ in range(a.get("land_fetch", 0)):  # a land from the library onto the battlefield, tapped
            found = next((c for c in sorted(table.library, key=lambda c: -len(c.get("makes", ())))
                          if c.get("kind") == "land" and not c.get("tapped_rule")), None) or next((c for c in table.library if c.get("kind") == "land"), None)
            if found is not None:
                table.library.remove(found)
                table.battlefield.append(table.land_entry(found, turn, True))
                land_arrived(found, turn)
                land_entered(turn)
        if a.get("target_pump"):  # "another target creature you control gets +2/+2 until end of turn": the one that will hit hardest
            able = [c for c in creatures if c["ready"] <= turn] or creatures
            for carrier in sorted((c for c in able if c is not source), key=lambda c: (may_attack(c), strike_of(c)), reverse=True)[:a.get("target_pump_n", 1)]:
                carrier["temp"] = carrier.get("temp", 0) + a["target_pump"]
        if a.get("double_counters") and source is not None:  # Mossborn Hydra
            add_counters(source, source["counters"])
        if a.get("fill_hand"):  # Kozilek: a card for each one the hand is short of
            table.draw(max(0, a["fill_hand"] - len(table.hand)))
        if a.get("halve"):  # "they lose half their life, rounded up"
            deal_each(-(-max(0, LIFE - damage) // 2))
        if a.get("regrow") and table.regrow_hook:
            table.regrow_hook(a["regrow"], 1)
        if a.get("junk") and dragons_instead(a["junk"], turn):
            pass
        elif a.get("junk"):
            made = min(a["junk"] * 2 ** sum(1 for p in permanents if p["profile"]["token_boost"]), 20)
            for _ in range(made):
                junk_artifacts += 1
                artifact_entered(turn)
                made_tokens(1)
            trio_extra("junk", made, turn)
            if a.get("blood_made"):
                bloods[0] += made
        spawns(turn, a.get("spawn", 0))
        for _ in range(a.get("tempt", 0)):
            tempt(turn)
        if a.get("discover"):
            cascade(a["discover"] + 1, turn)  # a nonland card with mana value N or less
        nonlocal monarch, clues, extra_turns
        monarch = monarch or a.get("monarch", False)
        if a.get("investigate") and dragons_instead(a["investigate"], turn):
            pass
        else:
            clues += a.get("investigate", 0)
            trio_extra("clue", a.get("investigate", 0), turn)
        if a.get("investigate"):
            artifact_entered(turn)
            made_tokens(a["investigate"])
        if a.get("extra_turn"):
            extra_turns += 1
        add_poison(a.get("poison", 0), True)
        if a.get("hit_poison"):
            add_poison(a["hit_poison"], False)
        for _ in range(a.get("connive", 0) if not a.get("connive_type") or any(a["connive_type"] in c["subtypes"] for c in creatures) else 0):
            connive(source)
        if a.get("art_deathtouch"):
            for c in creatures:
                if "Artifact" in c["subtypes"]:
                    c["deadly"] = turn
                    if a["art_deathtouch"] > 1:
                        add_counters(c, 1)
        if a.get("no_block"):
            no_block[:] = [turn, no_block[1] + a["no_block"] if no_block[0] == turn else a["no_block"]]
        if a.get("fire"):
            gone = discard(1)
            table.draw(2)
            if gone:
                deal_each(gone[0].get("mv", 0))
        if a.get("geothermal"):
            back = next((p for p in permanents if p["creature"] is None and "Enchantment" in (p["card"].get("type_line") or "") and p["profile"]["etb_special"]), None)
            if back is not None:
                permanents.remove(back)
                table.hand.append(back["card"])
                gain_life(3)
        if a.get("amass_goblins"):
            amass(a["amass_goblins"], "Goblin", turn)
        if a.get("darkdwell"):
            found = max((c for c in yard if _types_of(c) & {"instant", "sorcery"} and c.get("mv", 0) <= 3 and not c.get("waits")), key=lambda c: c.get("mv", 0), default=None)
            if found is not None:
                yard.remove(found)
                free_cast({**found, "is_token": True}, turn)
        if a.get("bury_one"):
            found = max((c for c in table.library if c.get("creature")), key=lambda c: c.get("mv", 0), default=None)
            if found is not None:
                table.library.remove(found)
                rng.shuffle(table.library)
                yard.append(found)
        if a.get("koilos"):
            back = max((p for p in permanents if p["card"] is not entering_card[0] and not p["commander"] and p["profile"]["etb_special"]
                        and any(w in (p["card"].get("type_line") or "") for w in ("Artifact", "Legendary", "Saga"))), key=lambda p: castable_value(p["card"]), default=None)
            if back is not None:
                permanents.remove(back)
                creatures[:] = [c for c in creatures if c is not back["creature"]]
                table.hand.append(back["card"])
        if a.get("nightwatch"):
            seen = table.library[:3]
            del table.library[:len(seen)]
            keep = max((c for c in seen if c.get("kind") != "land"), key=lambda c: -abs(c.get("mv", 0) - turn), default=None)
            for card in seen:
                if card is not keep:
                    yard.append(card)
            if keep is not None:
                table.library.insert(0, keep)
        if a.get("stun_each") and their_creatures(turn):
            clear_the_way(turn, len(standing()) or 3)
        if a.get("tap_blocker") and their_creatures(turn):
            clear_the_way(turn, 1)
        if a.get("orangutan"):
            junk = next((e for e in table.battlefield if e.get("artifact") and not e["land"] and e.get("once")), None)
            if junk is not None:
                table.battlefield.remove(junk)
                body = next((p["creature"] for p in permanents if p["card"] is entering_card[0]), None)
                add_counters(body, 2)
        if a.get("ghouls"):
            card = best_in_yard(lambda c: c.get("creature") and c.get("profile"))
            if card is not None:
                return_to_play(card, turn)
                if permanents and permanents[-1]["card"] is card and permanents[-1]["creature"] is not None:
                    permanents[-1]["creature"]["decayed"] = True
        if a.get("catacombs"):
            card = best_in_yard(lambda c: c.get("creature") and c.get("profile"))
            if card is not None:
                return_to_play(card, turn)
                if permanents and permanents[-1]["card"] is card and permanents[-1]["creature"] is not None:
                    permanents[-1]["creature"]["finality"] = True
            initiative[0] = 1
            undercity(turn)
        if a.get("drain_yard"):
            deal_each(sum(1 for c in yard if c.get("creature")))
        if a.get("swarm"):
            make_tokens([(1, 1, frozenset({"Insect"}), False, 1, frozenset())], turn)
            for _ in range(6):
                top = table.library[:1]
                mill(1)
                if not top or "Insect" not in (top[0].get("type_line") or ""):
                    break
                make_tokens([(1, 1, frozenset({"Insect"}), False, 1, frozenset())], turn)
                for walker in [p for p in permanents if p["card"].get("name") == "Grist, the Hunger Tide"]:
                    pw_loyalty[id(walker)] = starting_loyalty(walker) + 1
        if a.get("excruciate"):
            del table.library[:max(0, len(table.library) - 6)]
            doom_clock[0] = turn + 7  # six cards each: the seventh draw is from nothing
        if a.get("axe"):
            axe = {"on": None, "bonus": 1, "double": False, "haste": False, "equip": 2, "legend": None, "less_power": None, "base": None, "combat": None, "hits": None, "swings": None, "kw": frozenset(), "card": {"name": "Axe", "type_line": "Artifact \u2014 Equipment", "is_token": True, "mv": 0, "pips": {}}}
            equipment.append(axe)
            if creatures:
                attach(axe, max(creatures, key=power_of), turn)
        if a.get("farmer"):
            food(turn)
            if creatures:
                best = max(creatures, key=power_of)
                best["temp"] = best.get("temp", 0) + foods_made[0]
        if a.get("venture"):
            venture(turn)
        if a.get("gravship"):
            mill(3)
            found = best_in_yard(lambda c: c.get("creature") or "Spacecraft" in (c.get("type_line") or ""))
            if found is not None:
                yard.remove(found)
                table.hand.append(found)
        if a.get("mightiest"):
            seen = table.library[:8]
            del table.library[:len(seen)]
            helpers = [c for c in creatures if c["ready"] > turn]
            every = sum(power_of(c) for c in helpers) >= 5
            found = sorted((c for c in seen if c.get("creature") and c.get("profile")), key=lambda c: c.get("mv", 0), reverse=True)
            chosen = found if every else found[:1]
            for card in seen:
                if not any(card is x for x in chosen):
                    yard.append(card)
            for card in chosen:
                deal_each(resolve(card, turn))
        if a.get("piles"):
            seen = table.library[:5]
            del table.library[:len(seen)]
            ordered = sorted(seen, key=lambda c: (c.get("kind") != "land", c.get("mv", 0)), reverse=True)
            table.hand.extend(ordered[1:3])  # the opponent puts the best card in the smaller pile's way
            yard.extend([c for c in seen if not any(c is x for x in ordered[1:3])])
        if a.get("extract"):
            mill(2)
            card = best_in_yard(lambda c: c.get("creature") and c.get("profile"))
            if card is not None:
                return_to_play(card, turn)
        if a.get("embermouth"):
            land = next((c for c in table.library if c.get("kind") == "land" and "Basic" in (c.get("type_line") or "")), None)
            if land is not None:
                table.library.remove(land)
                rng.shuffle(table.library)
                if any("Dragon" in c["subtypes"] for c in creatures):
                    table.battlefield.append(table.land_entry(land, turn, True))
                    land_arrived(land, turn)
                    land_entered(turn)
                else:
                    table.library.insert(0, land)
        if a.get("x_basics"):
            names = set()
            for land in [c for c in table.library if c.get("kind") == "land" and "Basic" in (c.get("type_line") or "")]:
                if len(names) < a["x_basics"] and land.get("name") not in names:
                    names.add(land.get("name"))
                    table.library.remove(land)
                    table.hand.append(land)
            rng.shuffle(table.library)
        if a.get("keepers"):
            seen = table.library[:4]
            mill(4)
            for card in [x for x in seen if "Elf" in (x.get("type_line") or "") and any(x is y for y in yard)]:
                yard.remove(card)
                table.hand.append(card)
        if a.get("carnage"):
            card = best_in_yard(lambda c: c.get("creature") and c.get("mv", 0) <= 3)
            if card is not None:
                return_to_play(card, turn)
                if permanents and permanents[-1]["card"] is card and permanents[-1]["creature"] is not None:
                    permanents[-1]["creature"]["frenzy"] = True
        if a.get("ruin_tutor"):
            found = max((x for x in table.library if x.get("creature") and not x.get("devo") and x.get("mv", 0) >= 7), key=lambda x: x.get("mv", 0), default=None)
            if found is not None:
                table.library.remove(found)
                rng.shuffle(table.library)
                table.library.insert(0, found)
        if a.get("dack"):
            for _ in range(len(standing()) or 3):
                found = next((x for x in table.library if x.get("creature") and x.get("profile")), None)
                if found is not None:
                    table.library.remove(found)
                    gifted[0] += found["profile"].get("power") or 0
            rng.shuffle(table.library)
        if a.get("dance"):
            card = best_in_yard(lambda c: c.get("creature") and c.get("profile"))
            if card is not None:
                return_to_play(card, turn)
                if permanents and permanents[-1]["card"] is card and permanents[-1]["creature"] is not None:
                    body = permanents[-1]["creature"]
                    body["bonus"] += 1
                    body["ready"] = turn + 1
                    aura = next((p for p in permanents if p["profile"]["hive"].get("dance_wake")), None)
                    if aura is not None:
                        aura["danced"] = body
        if a.get("moogle"):
            fits = lambda c: "Artifact" in (c.get("type_line") or "") and c.get("mv", 0) <= 2
            found = next((c for c in yard if fits(c)), None) or next((c for c in table.library if fits(c)), None)
            if found is not None:
                searched = not any(found is c for c in yard)
                (table.library if searched else yard).remove(found)
                table.hand.append(found)
                if searched:
                    rng.shuffle(table.library)
        if a.get("prince"):
            again = max((p for p in permanents if p["creature"] is not None and p["card"] is not entering_card[0] and not p["card"].get("is_token") and not p["commander"]
                         and (p["profile"]["etb_special"] or p["profile"]["tokens"])), key=lambda p: castable_value(p["card"]), default=None)
            if again is not None:
                permanents.remove(again)
                creatures[:] = [c for c in creatures if c is not again["creature"]]
                blinked.append(again["card"])  # back at the next end step
            else:
                gain_life(3)
        if a.get("loot_one"):
            table.draw(1)
            discard(1)
        if a.get("decoy"):
            for word in ("Villain", "Hero"):
                found = max((c for c in yard if word in (c.get("type_line") or "")), key=lambda c: c.get("mv", 0), default=None)
                if found is not None:
                    yard.remove(found)
                    table.hand.append(found)
        if a.get("lore_again"):
            saga = max((p for p in permanents if p["profile"]["chapters"]), key=lambda p: p.get("lore", 0), default=None)
            if saga is not None:
                saga["lore"] = max(0, saga.get("lore", 1) - 1)
                deal_each(next_chapter(saga, turn))
        if a.get("gate_life"):
            gain_life(2 * gates())
        if a.get("belakor"):
            demons = sum(1 for c in creatures if "Demon" in c["subtypes"])
            table.draw(demons)
            nonlocal_lost(demons)
        if a.get("bolg"):
            size = _blockers_at(turn)[2] if BLOCKS and any(_blockers_at(turn)[:2]) else None
            victim = max((c for c in creatures if c["token"] and power_of(c) > (size if size is not None else 99)), key=power_of, default=None)
            if victim is not None:
                over = power_of(victim) - size
                give_up(victim, turn)
                clear_the_way(turn, 1)
                amass(over, "Goblin", turn)
        if a.get("colorless_life"):
            gain_life(sum(1 for p in permanents if not p["card"].get("devo")) + sum(1 for e in table.battlefield if e["land"]))
        if a.get("last_gift"):
            gone = [p for p in permanents if p["creature"] is not None and p["card"] is not entering_card[0]]
            waiting_dead = [c for c in yard if c.get("creature") and c.get("profile")]
            for p in gone:
                give_up_permanent(p, turn)
            for c in [c for c in list(creatures) if c["token"]]:
                give_up(c, turn)
            for card in waiting_dead:
                if card in yard:
                    return_to_play(card, turn)
            clear_the_way(turn, 99)
        if a.get("regrow_modes"):
            taken = []
            for word in ("Creature", "Artifact", "Enchantment", "Land"):
                card = max((c for c in yard if word in (c.get("type_line") or "") and c not in taken), key=lambda c: c.get("mv", 0), default=None)
                if card is not None and len(taken) < 2:
                    taken.append(card)
            for card in taken:
                yard.remove(card)
                table.hand.append(card)
        if a.get("partner_with"):
            found = next((c for c in table.library if c.get("name") == a["partner_with"]), None)
            if found is not None:
                table.library.remove(found)
                table.hand.append(found)
        if a.get("mutagen"):
            mutagen(turn, a["mutagen"])
        if a.get("support"):
            for c in sorted(creatures, key=power_of, reverse=True)[:a["support"]]:
                add_counters(c, 1)
        if a.get("four_counters"):
            for c in sorted(creatures, key=power_of, reverse=True)[:4]:
                add_counters(c, 1)
        if a.get("legion_life"):
            gain_life(artifact_count())
        if a.get("beacon"):
            found = best_in_yard(lambda c: c.get("permanent") and c.get("profile") and (c.get("creature") or "Artifact" in (c.get("type_line") or "")))
            if found is not None:
                return_to_play(found, turn)
                shuffled_back.append("Beacon of Unrest")
        if a.get("scarabs"):
            eaten = [c for c in yard if "Artifact" in (c.get("type_line") or "") or c.get("kind") == "land"]
            if len(eaten) >= 2:  # your own graveyard: theirs is empty
                for c in eaten:
                    yard.remove(c)
                make_tokens([(len(eaten), 1, frozenset({"Artifact", "Insect"}), False, 1, frozenset({"flying"}))], turn)
        if a.get("deathmark") and len(table.library) > 15:
            mill(3)
        if a.get("drain_half"):
            half = (max(0, LIFE - damage) + 1) // 2
            deal_one(half)
            gain_life(half)
        if a.get("war_return"):
            room = 8
            for _ in range(3):
                card = best_in_yard(lambda c: c.get("creature") and c.get("mv", 0) <= room)
                if card is None:
                    break
                room -= card.get("mv", 0)
                return_to_play(card, turn)
                if permanents and permanents[-1]["card"] is card and permanents[-1]["creature"] is not None:
                    permanents[-1]["creature"]["subtypes"] = set(permanents[-1]["creature"]["subtypes"]) | {"Artifact"}
        if a.get("regrow_historic"):
            found = max((c for c in yard if (any(w in (c.get("type_line") or "") for w in ("Artifact", "Legendary", "Saga"))) and "Assassin" not in (c.get("type_line") or "")),
                        key=lambda c: c.get("mv", 0), default=None)
            if found is not None:
                yard.remove(found)
                table.hand.append(found)
        if a.get("regrow_gear"):
            found = max((c for c in yard if "Equipment" in (c.get("type_line") or "") or "Aura" in (c.get("type_line") or "")), key=lambda c: c.get("mv", 0), default=None)
            if found is not None:
                yard.remove(found)
                table.hand.append(found)
        if a.get("attach_one") and equipment:
            pending_gear.append((entering_card[0], False))
        if a.get("art_discount"):
            discounted[0] = turn
        if a.get("add_red"):
            fresh_red[0] += a["add_red"]
        if a.get("villain_loot"):
            treasures(turn, sum(1 for c in creatures if "Villain" in c["subtypes"]))
        if a.get("siege"):
            deal_each(2)
            if BLOCKS and _blockers_at(turn)[2] <= 2:
                clear_the_way(turn, 99)
            for c in [c for c in list(creatures) if "Villain" not in c["subtypes"] and toughness_of(c) <= 2]:
                give_up(c, turn)
        if a.get("hand_pump") and creatures:  # Kang Dynasty III: the best attacker, grown by the hand and let through
            best = max(creatures, key=lambda c: (c["ready"] <= turn, power_of(c)))
            best["temp"], best["slips"] = best.get("temp", 0) + len(table.hand), turn
        if a.get("scepter"):
            sick = max((c for c in creatures if c["ready"] > turn), key=power_of, default=None)
            if sick is not None:
                sick["ready"], sick["subtypes"] = turn, set(sick["subtypes"]) | {"Villain"}
        if a.get("tombstone"):
            found = max((c for c in yard if "Villain" in (c.get("type_line") or "")), key=lambda c: c.get("mv", 0), default=None)
            if found is not None:
                yard.remove(found)
                table.hand.append(found)
        if a.get("extract") and table.library:
            top = table.library.pop(0)
            if top.get("kind") == "land":
                table.hand.append(top)
            else:
                free_cast(top, turn)
        if a.get("scry"):
            table.scry(a["scry"])
        if a.get("surveil"):
            fell: list = []
            table.scry(a["surveil"], to_yard=fell)
            yard.extend(fell)
            milled.extend(fell)
        for _ in range(a.get("explore", 0)):
            if table.library and table.library[0].get("kind") == "land":
                table.draw(1)
            else:
                add_counters(source, 1)
        for _ in range(a.get("heartwood", 0)):
            table.battlefield.append({"makes": {"R", "G"}, "amount": 1, "ready_turn": turn + 1, "land": False, "artifact": True})
            artifact_entered(turn)
        if a["emblem"]:
            gain_emblem(a["emblem"])
        if a["group_draw"]:
            group_draw(a["group_draw"])
        if a["counters"]:
            apply_counters(a["counters"], turn, source)
        if a.get("equipped_draw"):
            carrying = [item["on"] for item in equipment if item["on"] is not None and item["on"]["ready"] <= turn]
            table.draw(len({id(c) for c in carrying}))
        hoard = a.get("treasures")
        if hoard and source is not None and power_of(source) // (2 if source["ds"] else 1) >= hoard[0]:
            for _ in range(hoard[1]):
                treasure(turn)
        if a.get("prepare_all"):
            for perm in unprepared():
                perm["prepared"] = True
        if a.get("empower_jace"):
            empower_jace(sum(1 for e in table.battlefield if e["land"] and "U" in e["makes"]) if a["empower_jace"] == "islands"
                         else len(creatures) if a["empower_jace"] == "creatures" else a["empower_jace"])
        if a.get("prepare_one"):  # the one whose spell is worth most
            best = max(unprepared(), key=lambda q: q["profile"]["prepare"]["mv"], default=None)
            if best is not None:
                best["prepared"] = True
        raised = a.get("raise")
        if raised:
            raise_dead(raised, turn)

    def castable_value(card: dict) -> float:
        p = card["profile"]
        eq = p["equipment"] or p["aura"] or {}
        by_toughness = any(q["profile"]["toughness_hits"] for q in permanents) or bool((command_zone() or {}).get("toughness_hits"))
        value = (p["toughness"] if by_toughness and p["creature"] else p["power"]) + sum(t[0] * t[1] for t in p["tokens"]) + p["drain"] + 3 * (p["anthem"] + (p["tribe_anthem"] or ("", 0))[1])
        value += 2 * (p["type_anthem"] or ("", 0))[1] + 0.5 * sum(effect_value(a) for a in p["on_attack"] + p["etb_special"])
        value += 0.5 * sum(effect_value(d) for d in p["death"]) + (2 if p["recast"] else 0) + (2 if p["sacrifice"] else 0)
        value += (3 if p["self_scaling"] else 0) + (3 if p["cast_milled"] else 0)
        value += (3 if p["mass_polymorph"] else 0) + (3 if p["each_turn_scaling"] else 0) + 0.1 * (p["mill"] + p["each_turn_mill"])
        value += 1.5 * eq.get("bonus", 0) + (2 if eq.get("haste") else 0) + (3 if eq.get("trigger_double") and any(q["profile"]["on_attack"] for q in permanents) else 0) + (3 if p["extra_combat"] else 0) + 4 * p["ping"] + 4 * p["etb_ping"]
        value += 5 if p["scaling"] else 0
        value += 3 if p["ozolith"] and any(c["counters"] for c in creatures) else 0
        value += 0.4 * p["burn"] + (10 if p["floor"] else 0)
        value += (5 if p["walls_attack"] or p["toughness_hits"] else 0) + (2 if p["unwall"] else 0) + (3 if p["wall_enters"] else 0)
        value += sum((4 if t["each"] else 2) * t["amount"] for t in p["attack_hits"])
        value += sum((4 if t["each"] else 2) * t["amount"] for t in p["tap_hits"])
        value += (8 if p["enter_bite"] else 0) + (4 if p["aura_bite"] else 0) + (8 if p["reflect"] else 0)
        value += 0.4 * p["creature_burn"] + (p["sweep"]["amount"] if p["sweep"] else 0) + (2 if p["gear_drain"] else 0)
        value += 0.4 * p["punisher"] + (6 if p["hoard_saga"] else 0) + (2 if p["haste_who"] else 0) + (6 if p["clamp"] else 0)
        if p["global_haste"] and not global_haste:  # ahead of the creatures it would speed up; a second one adds nothing
            value += 2 if p["creature"] else 6
        for chapter in (c["profile"] for c in p["chapters"] if c and c["profile"]):
            value += sum(t[0] * t[1] for t in chapter["tokens"]) + chapter["drain"] + 0.4 * chapter["burn"]
            value += 0.5 * sum(effect_value(a) for a in chapter["etb_special"])
        # a trigger is worth what it does times how often it would fire: about 1.5 spells a turn, of which the matching
        # share of the deck, and a land drop most turns
        value += sum(effect_value(t) * 1.5 * spell_share.get(t["spell"], 1.0) for t in p["on_cast"])
        value += sum(effect_value(t) * 0.8 for t in p["landfall"])
        value += 12 * sum(d["amount"] for d in p["draw_punish"]) + (3 + 3 * len(draw_punishers)) * p["extra_draws"]
        value += 1.5 * (p["enters_counters"] + 2 * len(p["enters_scaled"])) + sum(counter_worth(c) for c in p["each_turn_counters"] + p["creature_enters"])
        value += sum(effect_value(t) for t in p["on_counters"]) * 2 + (3 if p["token_boost"] else 0) + (3 if p["counter_boost"] else 0)
        value += (6 if p["discount"] else 0) + (4 if p["mana"] else 0) + (4 if p["life_pips"] else 0)
        value += (3 if p["attack_sacrifice"] else 0) + (6 if p["tribe_mill_cast"] else 0) + (6 if p["cascade"] else 0)
        value += (5 if p["opp_cast"] else 0) + (4 if p["draw_on_loss"] else 0)
        value += 2 * p["extort"] + p["mobilize"] + (6 if p["storm"] else 0)
        value += 4 * p["has_cascade"] + 2 * (p["each_turn_treasure"] + p["each_turn_tempt"]) + p["connect_treasure"] + len(p["on_tempt"])
        value += (3 if p["prepare"] else 0) + (6 if p["copy_prepared"] else 0)
        value += 3 * len(p["on_gain"]) + (5 if p["end_step_life"] else 0) + 6 * p["opp_upkeep"] + (4 if p["opp_lost"] else 0)
        if p["loyalty"]:
            value += max(effect_value(a) for a in p["loyalty"]["abilities"]) * 3
            if p["loyalty_tokens"]:  # a body for every turn the walker is used
                value += 3 * p["loyalty_tokens"][0] * p["loyalty_tokens"][1] * 1.5
        value += sum(effect_value(a) for a in p["activated"]) * 2
        value += min(p["empower"], 8) + sum(effect_value(a) for a in p["grants"])
        if p["doubles"]:
            value += 30 * doubled_share(p["doubles"]["event"])
        if p["outlet"] and not p["creature"]:  # a creature with an outlet is already worth casting as a creature
            value += 12 * doubled_share("death") + p["outlet"]["each"] + p["outlet"]["one"]  # nothing a tutor should chase on its own
        return value / max(1, card["mv"])

    def type_words(card: dict) -> set:
        return {w.lower() for w in re.findall(r"[A-Za-z]+", card.get("type_line") or "")}

    def yard_types() -> int:
        kinds = {"artifact", "creature", "enchantment", "instant", "land", "planeswalker", "sorcery", "battle", "kindred"}
        return len(set().union(*(type_words(c) & kinds for c in yard)) if yard else set())

    def cut_count(key: str) -> int:
        """The number a "costs {1} less for each ..." rule counts."""
        if key == "died":
            return deaths_turn
        if key == "party":
            return len({"cleric", "rogue", "warrior", "wizard"} & {s.lower() for c in creatures for s in c["subtypes"]})
        if key == "yard_types":
            return yard_types()
        if key == "yard_spells":
            return sum(1 for c in yard if type_words(c) & {"instant", "sorcery"})
        if key == "power4":
            return sum(1 for c in creatures if power_of(c) >= 4)
        if key == "top_power":
            return max((power_of(c) for c in creatures), default=0)
        if key == "top_toughness":
            return max((toughness_of(c) for c in creatures), default=0)
        if key == "flying_power":
            return sum(power_of(c) for c in creatures if "flying" in keywords_of(c))
        if key == "land_names":
            return len({p.get("name") for p in table.battlefield if p["land"] and p.get("name")})
        if key == "opp_life":
            return max(0, damage - damage_turn_start)
        return 0

    def cut_holds(rule: dict) -> bool:
        """Whether the condition of a "costs {N} less if ..." rule is met right now."""
        cond, word = rule["cond"], rule.get("word", "")
        if cond == "legendary":
            return any("Legendary" in ((c.get("card") or {}).get("type_line") or "") for c in creatures)
        if cond == "power4":
            return any(power_of(c) >= 4 for c in creatures)
        if cond == "mv4":
            return any(p["card"].get("mv", 0) >= 4 for p in permanents)
        if cond == "another_spell":
            return spells_this_turn >= 1
        if cond == "noncreature_spell":
            return "noncreature" in cast_kinds
        if cond == "drew_two":
            return table.drawn >= 2
        if cond == "gained3":
            return gained >= 3
        if cond == "died":
            return deaths_turn > 0
        if cond == "delirium":
            return yard_types() >= 4
        if cond == "toughness10":
            return sum(toughness_of(c) for c in creatures) >= 10
        if cond == "type":
            return any(word in {s.lower() for s in c["subtypes"]} for c in creatures) or any(word in type_words(p["card"]) for p in permanents)
        return False

    def affinity_count(what: str) -> int:
        if what == "artifacts":
            return artifact_count()
        if what == "creatures":
            return len(creatures)
        if what == "artifact creatures":
            return sum(1 for c in creatures if "Artifact" in c["subtypes"] or "artifact" in type_words(c.get("card") or {}))
        word = (what[:-3] + "f") if what.endswith("ves") else what.rstrip("s")
        return sum(1 for c in creatures if word in {s.lower() for s in c["subtypes"]}) + sum(1 for p in table.battlefield if p["land"] and word in p.get("types", ()))

    def popular_color() -> str:
        """The color most of the deck's creatures are (what a "choose a color" anthem would name)."""
        count = Counter(col for c in deck if c.get("creature") for col in (c.get("devo") or {}))
        return count.most_common(1)[0][0] if count else "?"

    def popular(kind: str) -> str:
        """What a "choose a type" cost reducer would name: the card type, or creature type, the deck has most of."""
        words = Counter()
        for c in deck:
            if kind == "type":
                words.update(type_words(c) & {"artifact", "creature", "enchantment", "instant", "sorcery"})
            elif c.get("creature") and "\u2014" in (c.get("type_line") or ""):
                words.update(w.lower() for w in re.findall(r"[A-Za-z]+", (c.get("type_line") or "").split("\u2014")[-1]))
        return words.most_common(1)[0][0] if words else ""

    def cut_of(card: dict, skip_delve: bool = False) -> int:
        """The generic mana a spell costs less right now: its own rules (a count, a condition, affinity, delve, convoke,
        improvise) and what the permanents out say about it (the first creature spell each turn, a chosen type)."""
        cut = 0
        for rule in card.get("cost_rules") or ():
            if "affinity" in rule:
                cut += affinity_count(rule["affinity"])
            elif "improvise" in rule:
                cut += sum(1 for p in permanents if "Artifact" in (p["card"].get("type_line") or "") and not p["creature"])
            elif "convoke" in rule:
                cut += sum(1 for c in creatures if c["ready"] > turn_now)  # ones too new to attack
            elif "delve" in rule:
                continue
            elif "count" in rule:
                cut += (rule["less"] or 1) * cut_count(rule["count"])
            elif "cond" not in rule or cut_holds(rule):
                cut += rule["less"] or 0
        for perm in permanents:
            for rule in perm["profile"]["discounts"]:
                less = rule["less"]
                if "first" in rule:
                    kind = rule["first"]
                    mine = lambda c: c.get("creature") and ("legendary" in type_words(c) or kind == "creature")
                    if not (mine(card) and not any(mine(c) for c in cast_this_turn)):
                        continue
                elif "nth" in rule:
                    if len(cast_this_turn) + 1 != rule["nth"]:
                        continue
                elif "from_yard" in rule:
                    if not any(card is c for c in yard):
                        continue
                elif "colorless" in rule:
                    if card.get("devo") or card.get("mv", 0) < rule["mv_min"]:
                        continue
                elif "per_life" in rule:
                    if not card.get("creature"):
                        continue
                    less *= cut_count("opp_life")
                elif "chosen" in rule:
                    perm.setdefault("chosen", popular(rule["chosen"]))
                    if rule["chosen"] == "type" and perm["chosen"] not in type_words(card):
                        continue
                    if rule["chosen"] == "creature_type" and not (card.get("creature") and perm["chosen"] in {w.lower() for w in re.findall(r"[A-Za-z]+", (card.get("type_line") or "").split("\u2014")[-1])}):
                        continue
                cut += less
        if any("delve" in r for r in card.get("cost_rules") or ()) and not skip_delve:
            cut += delve_cut(card, cut)
        return cut

    def delve_cut(card: dict, other: int) -> int:
        """Cards in the graveyard that pay for a delve spell's generic mana (they are exiled when it is cast)."""
        generic = max(0, card.get("mv", 0) - sum(card.get("pips", {}).values()) - other)
        return min(len([c for c in yard if c is not card]), generic)

    table.discount_for = cut_of
    table.yard_sink = lambda cards: (yard.extend(cards), milled.extend(cards))
    table.discard_hook = discard
    table.regrow_hook = regrow
    table.most_opponent_lands = lambda: min(opp_lands, default=0)  # "your opponents control": every one of them
    table.lowest_life = lambda: min(LIFE - damage, LIFE + life_banked + gained - lost)  # the opponents' life is what the goldfish has hit

    def command_zone() -> dict | None:
        """The commander's profile while it is still in the command zone (eminence works from there)."""
        return commander["profile"] if commander and commander_cast is None else None

    def life_pips(pips: dict) -> dict:
        """{color: symbols} of a cost that would be paid with life instead."""
        out: dict = {}
        left = (LIFE_PIPS_BUDGET - life_paid) // 2
        for p in permanents:
            color = p["profile"]["life_pips"]
            n = min(pips.get(color, 0), LIFE_PIPS_PER_SPELL, left) if color and color not in out else 0
            if n:
                out[color] = n
                left -= n
        return out

    def cost_of(card: dict, tax: int = 0) -> tuple[dict, int]:
        """(colored pips, total mana) to cast a card now, after cost reducers and paying life for mana."""
        toll = card.get("toll") or {}
        if discounted[0] == turn_now and "Artifact" in (card.get("type_line") or "") and card["mv"] > sum(card["pips"].values()):
            card = {**card, "mv": card["mv"] - 1}
        if card.get("delirium_less") and delirious():
            card = {**card, "mv": max(sum(card["pips"].values()), card["mv"] - 2)}
        cheaper = 2 if card.get("variant") == "unearth" and hive("convergence") and any(c.get("cmd") for c in creatures) else 0
        pips, mv = dict(card["pips"]), card["mv"] - max(0, min(cheaper, card["mv"] - max(1, sum(card["pips"].values())))) + tax + toll.get("mana", 0) + card.get("_kicks", 0) * card.get("multikick", 0) + card.get("_squad", 0) * card.get("squad", 0) + card.get("_x", 0) * ((card.get("profile") or {}).get("x_use") or {}).get("per", 1)
        for color, n in toll.get("pips", {}).items():
            pips[color] = pips.get(color, 0) + n
        discounts = [(p["profile"]["discount"], p["card"]) for p in permanents if p["profile"]["discount"]]
        waiting = command_zone()
        if waiting and waiting["discount"] and waiting["discount"]["eminence"]:
            discounts.append((waiting["discount"], commander))
        for d, source in discounts:
            if ((d["other"] and card is source) or (d["noncreature"] and card.get("creature"))
                    or (d["colors"] and not any(card.get("devo", {}).get(c) for c in d["colors"]))
                    or (d["types"] and not any(w in (card.get("type_line") or "") for w in d["types"]))):
                continue
            mv = max(sum(pips.values()), mv - d["less"])
        if (card.get("profile") or {}).get("per_creature_less"):  # Blasphemous Act
            mv = max(sum(pips.values()), mv - len(creatures))
        mv = max(sum(pips.values()), mv - cut_of(card))
        if card is commander:  # Queen's Diamond: a mana of one color for each of its counters, for the commander only
            charged = sum(p.get("charge", 0) for p in hive("commander_charges"))
            if charged:
                color = max(pips, key=pips.get, default=None)
                if color:
                    pips[color] -= min(charged, pips[color])
                mv = max(sum(pips.values()), mv - charged)
        if hive("second_less") and spells_this_turn == 1:  # Alisaie
            mv = max(sum(pips.values()), mv - 2)
        if card.get("arcanum"):  # cast from under Urianger
            mv = max(sum(pips.values()), mv - 2)
        if hive("undaunted"):  # Vox: the first artifact creature and Spacecraft spell each turn cost {1} less for each opponent
            kinds_here = _types_of(card)
            if "artifact" in kinds_here and any(word in kinds_here and ("undaunted", word) not in used_this_turn for word in ("creature", "spacecraft")):
                mv = max(sum(pips.values()), mv - len(standing()))
        for color, n in life_pips(pips).items():
            pips[color] -= n
            mv -= n
        if card.get("creature") and any(p["profile"]["any_creature_mana"] for p in permanents):  # Vizier: any mana pays for a creature
            pips = {}
        return pips, max(0, mv)

    def pay_for(card: dict, sources: list, tax: int = 0) -> list | None:
        nonlocal life_paid, lost
        if card.get("redirect") or card.get("shield_all") or card.get("waits"):
            return None  # Heroic Sacrifice, Ultimate Magic: Holy wait for the blocks
        if any(x.get("override") for x in (card.get("profile") or {}).get("etb_special", ())) and not attackers_to_be(turn_now):
            return None  # Collective Override waits for creatures to attack with
        if held_emblems and "all" in emblem_rules("free_spells") and any(card is c for c in table.hand):  # Tamiyo
            return sources
        if any(p["profile"]["free_spells"] for p in permanents) and any(card is c for c in table.hand):  # Omniscience
            return sources
        pips, mv = cost_of(card, tax)
        paid = _pay(sources, pips, mv, types=_types_of(card))
        phyrexian = card.get("phyrexian")
        if paid is None and phyrexian:  # Dismember, Gitaxian Probe: short of mana, pay 2 life for each Phyrexian symbol instead
            room = (LIFE_PIPS_BUDGET - life_paid) // 2
            for n in range(min(sum(phyrexian.values()), room), 0, -1):
                cheaper, left = dict(pips), n
                for color, count in phyrexian.items():
                    take = min(count, cheaper.get(color, 0), left)
                    cheaper[color] = cheaper.get(color, 0) - take
                    left -= take
                if left:
                    continue
                paid = _pay(sources, cheaper, max(0, mv - n), types=_types_of(card))
                if paid is not None:
                    life_paid += 2 * n
                    lost += 2 * n
                    break
        if paid is not None and any("delve" in r for r in card.get("cost_rules") or ()):
            for gone in [c for c in yard if c is not card][:delve_cut(card, cut_of(card, skip_delve=True))]:
                yard.remove(gone)  # exiled to pay
        return paid

    def survives(c: dict, amount: int) -> bool:
        return "indestructible" in keywords_of(c) or amount < toughness_of(c)

    def reflector_for(amount: int, instead: int) -> dict | None:
        """A creature of yours worth damaging because the damage comes back at the opponents: more than `instead` (what the
        same source would do aimed at a player), and it either lives through it or somebody doesn't."""
        for c in creatures:
            if not c.get("reflect"):
                continue
            back = floored(amount, creature_red(c))
            total = back * (len(standing()) if c["reflect"] == "each" else 1)
            if total > instead and (survives(c, amount) or any(back >= foe["life"] for foe in standing())):
                return c
        return None

    def hurt(c: dict, amount: int, turn: int) -> None:
        """Your own damage on your own creature: what it reflects, and whether that is the end of it."""
        if not any(c is x for x in creatures):
            return
        lives = survives(c, amount)
        if c.get("reflect"):
            back = hit(amount, creature_red(c))
            (deal_each if c["reflect"] == "each" else deal_one)(back)
        if not lives:
            remove_creature(c, turn)

    def aim(amount: int, red_damage: bool, turn: int) -> None:
        """Damage that may go to any target: at a player, or at your reflecting creature when that does more."""
        mirror = reflector_for(amount, floored(amount, red_damage))
        if mirror is None:
            deal_one(hit(amount, red_damage))
        else:
            hurt(mirror, amount, turn)

    def swept(sweep: dict) -> list[dict]:
        return [c for c in creatures if not (sweep["spares"] and sweep["spares"] in c["subtypes"])
                and not (sweep["ground"] and "flying" in keywords_of(c))]

    def sweep_worth(sweep: dict) -> bool:
        """A damage sweeper is only a play here when a reflector turns it on the opponents, hard enough to be worth the board."""
        mirrors = [c for c in swept(sweep) if c.get("reflect")]
        back = max((floored(sweep["amount"], creature_red(c)) for c in mirrors), default=0)
        return back >= 8 or any(0 < back >= foe["life"] for foe in standing())

    def idle_without_mirror(profile: dict) -> bool:
        """A spell that only damages your side (as far as a goldfish goes), with nothing to make that pay right now."""
        if not (profile["creature_burn"] or profile["sweep"]) or _useful({**profile, "creature_burn": 0, "sweep": None}):
            return False
        if profile["sweep"] and sweep_worth(profile["sweep"]):
            return False
        return not (profile["creature_burn"] and reflector_for(profile["creature_burn"], 0))

    def rituals_ready() -> list[tuple[dict, dict | None]]:
        """(spell, the prepared creature offering it or None) for the one-shot mana that could be cast now."""
        held = [(c, None) for c in table.hand if c.get("ritual")]
        offered = [(p["profile"]["prepare"], p) for p in permanents if p.get("prepared") and p["profile"]["prepare"].get("ritual")]
        return sorted(held + offered, key=lambda x: (x[0]["mv"] - len(x[0]["ritual"]["makes"]), x[0]["mv"]))

    def cast_ritual(spell: dict, perm: dict | None, turn: int, sources: list) -> list | None:
        """Casts it, and returns the mana there is afterwards; None when it can't be."""
        nonlocal cast_count
        victim = None
        if spell["ritual"]["sacrifice"]:
            victim = next((c for c in creatures if c["token"]), None)
            if victim is None:
                return None
        paid = pay_for(spell, sources)
        if paid is None:
            return None
        if victim is not None:
            give_up(victim, turn)
        if perm is None:
            table.hand.remove(spell)
            yard.append(spell)
            drawing = spell.get("draw")  # Jeska's Will also exiles cards to play, while you have your commander
            if drawing and (not drawing.get("commander") or any(p["commander"] for p in permanents)):
                table.take(drawing)
        else:
            perm["prepared"] = False
        cast_count += 1
        on_spell_cast(spell, turn)
        return paid + [set(m) for m in spell["ritual"]["makes"]]

    def ritual_into(card: dict, turn: int, sources: list, tax: int = 0) -> list:
        """The mana to cast `card` with, after as much one-shot mana as it takes. Unchanged when that still isn't enough."""
        trial, chosen = sources, []
        for spell, perm in rituals_ready():
            if spell is card or (spell["ritual"]["sacrifice"] and not any(c["token"] for c in creatures)):
                continue
            paid = pay_for(spell, trial)
            if paid is None:
                continue
            trial = paid + [set(m) for m in spell["ritual"]["makes"]]
            chosen.append((spell, perm))
            if pay_for(card, trial, tax) is not None:
                for each_spell, each_perm in chosen:
                    after = cast_ritual(each_spell, each_perm, turn, sources)
                    sources = sources if after is None else after
                break
        return sources

    def attack_extras(attackers: list, sources: list) -> tuple[list, int]:
        """What attacking sets off beyond combat damage: Raid Bombardment's triggers for whatever matches, and damage for
        becoming tapped (not with vigilance). Deals the each-opponent part; returns (mana left, damage at one player)."""
        aimed = 0
        times = 1 + extra_triggers("attack")
        for perm in list(permanents):
            for t in perm["profile"]["attack_hits"]:
                if t["alone"] and len(attackers) != 1:
                    continue
                for c in attackers:
                    size = power_of(c) // (2 if c["ds"] else 1)
                    if (t["max_power"] is not None and size > t["max_power"]) or (t["min_power"] is not None and size < t["min_power"]):
                        continue
                    red = t["damage"] and (creature_red(c) if t["by_attacker"] else perm["profile"]["red"])
                    for _ in range(times):
                        if t["each"]:
                            deal_each(hit(t["amount"], red))
                        else:
                            aimed += hit(t["amount"], red)
        for c in attackers:
            if ((c.get("card") or {}).get("profile") or {}).get("gear_drain"):
                for _ in range(times):
                    deal_each(sum(1 for item in equipment if item["on"] is c))
        for c in attackers:
            if "vigilance" in keywords_of(c):
                continue
            own = (c.get("card") or {}).get("profile") or {}
            taps = [t for t in own.get("tap_hits", []) if not own.get("equipment")]
            taps += [t for item in equipment if item["on"] is c for t in item.get("tap_hits", [])]
            for t in taps:
                if t["cost"]:
                    paid = _pay(sources, {}, t["cost"])
                    if paid is None:
                        continue
                    sources = paid
                amount = hit(t["amount"], creature_red(c))
                if t["each"]:
                    deal_each(amount)
                else:
                    aimed += amount
        return sources, aimed

    def cast_spare_rituals(turn: int, sources: list) -> list:
        """With something watching for the cast (Guttersnipe, Firebrand Archer), a ritual is worth casting for that alone."""
        for spell, perm in rituals_ready():
            kinds = {"a spell", "a noncreature spell", "an instant or sorcery spell"}
            if any(t["spell"] in kinds and (t["each"] or t["one"]) for _, t in trigger_sources("on_cast")):
                after = cast_ritual(spell, perm, turn, sources)
                sources = sources if after is None else after
        return sources

    def unused_for_tapping(perm, sources: list, turn: int) -> list | None:
        """The mana left once `perm` isn't tapped for its own, for a {T} ability; None when that mana was already spent."""
        own = perm["profile"]["mana"]
        entry = perm.get("entry")
        if not own and entry is not None and entry in table.battlefield:  # a land or rock the table runs
            own = {"tap": True, "colors": entry["makes"], "amount": entry["amount"]}
        if not own or not own["tap"] or (perm["creature"] is not None and perm["creature"].get("tapped") != turn):
            return sources
        amount = own["amount"] if own["amount"] != "power" else 1
        rest = list(sources)
        for _ in range(amount):
            mine = next((i for i, s in enumerate(rest) if set(s) == set(own["colors"])), None)
            if mine is None:
                return None
            del rest[mine]
        return rest

    def commander_and_permanent_mana(turn: int) -> list:
        """Mana from permanents the mana table doesn't know about, the commander above all."""
        extra = []
        for perm in hive("charge_taps"):  # Astral Cornucopia: one mana of one color for each counter
            extra += [set("WUBRG") for _ in range(min(perm.get("charge", 0), 20))]
        kept = [c for perm in hive("steward") for c in perm.get("exiled_lands", ())]
        if kept:  # Steward of the Harvest: creatures tap for what the exiled lands made
            colors = set().union(*(set(c.get("makes") or ()) for c in kept))
            for body in [c for c in creatures if colors and c["ready"] <= turn and c.get("tapped") != turn and power_of(c) <= 2]:
                body["tapped"] = turn
                extra.append(set(colors))
        for perm in hive("autogen"):  # a counter each time it taps, and that much mana
            if perm.get("drew_at", (turn,))[0] < turn:
                put_charge(perm, 1)
                extra += [set("WUBRG") for _ in range(min(perm["charge"], 20))]
        for perm in hive("dark_rites"):  # a small token for {B}{B}{B}, when that is what a Vampire in hand is short of
            body = perm["creature"]
            have = sum(e["amount"] for e in table.battlefield if e["ready_turn"] <= turn) + len(extra)
            waiting = any(c.get("kind") != "land" and have < c.get("mv", 0) <= have + 3 and {"vampire", "cleric", "demon"} & set(_types_of(c)) for c in table.hand)
            victim = min((c for c in creatures if c is not body and not c.get("cmd") and (c["token"] and power_of(c) <= 2 or c.get("clavileno"))), key=power_of, default=None)
            if body is not None and body["ready"] <= turn and body.get("tapped") != turn and waiting and victim is not None:
                body["tapped"] = turn
                give_up(victim, turn)
                for _ in range(3):
                    mana = RestrictedMana({"B"})
                    mana.only = frozenset({"vampire", "cleric", "demon"})
                    extra.append(mana)
        if hive("ashaya"):  # the small ones tap as Forests
            extra += [{"G"} for c in creatures if not c["token"] and c["ready"] <= turn and c["power"] <= 1]
        if floating[0]:
            extra += [set("WUBRG") for _ in range(min(floating[0], 12))]
            floating[0] = 0
        for _ in hive("caged_mana"):
            color = popular_color()
            extra += [{color} for e in table.battlefield if e["land"] and e["ready_turn"] <= turn and color in e["makes"]]
        for perm in hive("sceptre"):
            names = [e.get("name") for e in table.battlefield if e["land"]]
            if any(names.count(n) >= 3 for n in set(names)):  # three instead of its usual one
                extra += [set("WUBRG"), set("WUBRG")]
        for perm in hive("szeras"):
            body = perm["creature"]
            have = sum(e["amount"] for e in table.battlefield if e["ready_turn"] <= turn) + len(extra)
            if body is None or body["ready"] > turn or body.get("tapped") == turn:
                continue
            for victim in sorted((p for p in permanents if p["creature"] is not None and p is not perm and not p["commander"] and 2 <= p["card"].get("mv", 0) <= 4),
                                 key=lambda p: power_of(p["creature"])):
                gain = victim["card"]["mv"]
                if any(c.get("kind") != "land" and have < c.get("mv", 0) <= have + gain and c.get("mv", 0) >= gain + 3 for c in table.hand):
                    body["tapped"] = turn
                    give_up_permanent(victim, turn)
                    extra += [{"B"} for _ in range(gain)]
                    break
        if hive("statuary"):  # improvise
            idle = junk_artifacts + clues + sum(1 for p in permanents if "Artifact" in (p["card"].get("type_line") or "") and p["creature"] is None
                                                and p.get("entry") is None and p["card"].get("kind") != "rock")
            for _ in range(min(idle, 12)):
                mana = RestrictedMana({"C"})
                mana.only = frozenset({"nonartifact"})
                extra.append(mana)
        stored = sum(p.get("charge", 0) for p in hive("prism")) + sum(p["creature"]["counters"] for p in hive("crawler_mana") if p["creature"] is not None)
        if stored:  # counters turned into mana only when a card in hand is that far out of reach
            have = sum(e["amount"] for e in table.battlefield if e["ready_turn"] <= turn) + len(extra)
            short = min((c.get("mv", 0) - have for c in table.hand if c.get("kind") != "land" and have < c.get("mv", 0) <= have + stored), default=0)
            for perm in hive("prism"):
                used = min(short, perm.get("charge", 0))
                perm["charge"] = perm.get("charge", 0) - used
                short -= used
                extra += [set("WUBRG") for _ in range(used)]
            for perm in hive("crawler_mana"):
                body = perm["creature"]
                used = min(short, body["counters"]) if body is not None else 0
                if used:
                    body["counters"] -= used
                    short -= used
                    extra += [set("WUBRG") for _ in range(used)]
        if hive("red_bank"):
            extra += [{"R"} for _ in range(red_pool[0])]
        for perm in hive("siege"):  # Frontier Siege, Khans
            if "khans" in perm["profile"]["hive"]["siege"]:
                extra += [{"G"}, {"G"}]
        if hive("monument"):  # an additional {C} for each permanent tapped for {C}
            extra += [{"C"} for e in table.battlefield if e["ready_turn"] <= turn and set(e["makes"]) == {"C"} and e["amount"] > 0]
        if hive("legend_tap"):  # Relic of Legends: the legends that would not attack for much tap for mana (a new one can too)
            for perm in permanents:
                body = perm["creature"]
                if (body is not None and "Legendary" in (perm["card"].get("type_line") or "") and body.get("tapped") != turn
                        and (body["ready"] > turn or power_of(body) <= 2)):
                    body["tapped"] = turn
                    extra.append(set("WUBRG"))
        if hive("bot_mana"):  # Ambulatory Reactor: the small artifact creatures tap when the artifacts in hand need the mana
            short = (sum(c.get("mv", 0) for c in table.hand if "Artifact" in (c.get("type_line") or "") and c.get("kind") != "land")
                     - sum(e["amount"] for e in table.battlefield if e["ready_turn"] <= turn))
            idle = sorted((c for c in creatures if "Artifact" in c["subtypes"] and c["ready"] <= turn and c.get("tapped") != turn and power_of(c) <= 2), key=power_of)
            for body in idle[:max(0, short)]:
                body["tapped"] = turn
                mana = RestrictedMana({"C"})
                mana.only = frozenset({"artifact", "ability"})
                extra.append(mana)
        for perm in permanents:
            own = perm["profile"]["mana"]
            body = perm["creature"]
            if perm["profile"]["charge_mana"] and perm.get("charge"):
                extra += [{perm["profile"]["charge_mana"]} for _ in range(min(perm["charge"], 20))]
            if not own or (own["tap"] and body is not None and body["ready"] > turn) or (own.get("tapped") and perm["drew_at"][0] == turn):
                continue
            n = own["amount"]
            if n == "power":
                n = power_of(body) // (2 if body["ds"] else 1) if body is not None else 0
            if own["tap"] and body is not None:
                if power_of(body) > 2 * n:
                    continue  # worth more attacking
                body["tapped"] = turn
            kind = _NoncreatureMana if own["noncreature_only"] else set
            extra += [kind(own["colors"]) for _ in range(min(n, 20))]
        return extra

    def combo_pieces(combo: dict, turn: int, sources: list):
        """(cards to cast, sources left) when every piece is on the battlefield or castable this turn, else None."""
        casts: list[dict] = []
        left = sources
        for piece in combo["pieces"]:
            if piece in on_battlefield or piece in table.played:
                continue
            if commander and commander_cast is None and piece in commander["keys"]:
                paid = pay_for(commander, left, commander_tax)
                if paid is None:
                    return None
                left = paid
                casts.append(commander)
                continue
            card = next((c for c in table.hand if piece in _name_keys(c.get("name", ""))), None)
            if card is None:
                return None
            paid = pay_for(card, left) if card["kind"] != "land" else left
            if paid is None:
                return None
            left = paid
            casts.append(card)
        if combo.get("equip"):
            left = _pay(left, {}, combo["equip"])
            if left is None:
                return None
        return casts, left

    def toughness_of(c: dict) -> int:
        base = c.get("base") or (c["power"], c["tough"])
        size = base[1] + power_of(c) // (2 if c["ds"] else 1) - base[0]
        if c.get("self_boost"):
            dp, dt = self_boost_of(c)
            size += dt - dp  # power_of already carries the power part
        return size

    def damage_toughness(c: dict) -> int:
        """Toughness as it would be dealt in combat: bonuses that add more or less toughness than power counted."""
        extra = sum(n for n, who, skip in gaps if (skip is None or skip["creature"] is not c) and is_one_of(c, who))
        extra += sum(item.get("tough", 0) for item in equipment if item["on"] is c)
        return max(0, toughness_of(c) + extra)

    def hits_with_toughness(c: dict) -> bool:
        """Whether this creature deals combat damage equal to its toughness (Arcades, High Alert, Doran)."""
        def applies(rule: str | None) -> bool:
            return rule == "all" or (rule == "bigger" and damage_toughness(c) > power_of(c) // (2 if c["ds"] else 1))
        for perm in permanents:
            rule = perm["profile"]["toughness_hits"]
            if applies(rule) or (rule == "self" and perm["creature"] is c) or (rule == "defender" and "defender" in keywords_of(c)):
                return True
        return c.get("by_toughness") == turn_now or any(item["on"] is c and applies(item.get("toughness_hits")) for item in equipment)

    def strike_of(c: dict) -> int:
        """The combat damage a creature deals."""
        return damage_toughness(c) * (2 if c["ds"] else 1) if hits_with_toughness(c) else power_of(c)

    def may_attack(c: dict) -> bool:
        """Whether defender, if it has it, lets it attack."""
        if c.get("needs_artifacts") and artifact_count() < c["needs_artifacts"]:  # Gadrak
            return False
        if c.get("territorial") and len(standing()) == 1 and (turn_now - c.get("born", turn_now)) % 2:  # never the same player twice running
            return False
        if "defender" not in keywords_of(c) or c.get("unwalled") == turn_now:
            return True
        worn = [item for item in equipment if item["on"] is c]
        for perm in permanents:
            rule = perm["profile"]["walls_attack"]
            if rule == "all" or (rule == "wall" and "Wall" in c["subtypes"]) or (rule == "modified" and (c["counters"] or worn)):
                return True
        if any(item.get("walls") for item in worn):
            return True
        own = next((p["profile"]["own_attack"] for p in permanents if p["creature"] is c), None)
        if own == "big_friend":
            return any(power_of(x) // (2 if x["ds"] else 1) >= 4 for x in creatures)
        if own == "big_self":
            return power_of(c) // (2 if c["ds"] else 1) >= 5
        if own in ("countered", "three_counters"):
            return c["counters"] >= (3 if own == "three_counters" else 1)
        if own == "artifacts":
            return artifact_count() >= 3
        if own == "no_hand":
            return not table.hand
        if own == "landfall":
            return entered > 0
        return bool(own == "geared" and worn) or own in cast_kinds

    def pay_past_defender(turn: int, sources: list, asleep: list, pumped: dict) -> list:
        """Before attacking: pay what lets creatures with defender attack this turn (Wakestone Gargoyle, Walking Wall)."""
        for perm in list(permanents):
            ability = perm["profile"]["unwall"]
            if not ability or (ability["total"] and sum(power_of(x) // (2 if x["ds"] else 1) for x in creatures) < ability["total"]):
                continue
            stuck = [c for c in creatures if (c["ready"] <= turn or ability["haste"]) and c.get("tapped") != turn
                     and not any(c is x for x in asleep) and not may_attack(c)
                     and (ability["who"] != "self" or c is perm["creature"])]
            worth = lambda c: damage_toughness(c) if ability["toughness"] or hits_with_toughness(c) else power_of(c) + ability["pump"]
            stuck = sorted((c for c in stuck if worth(c) > 0), key=worth, reverse=True)
            groups = [stuck] if ability["who"] == "all" and stuck else [[c] for c in stuck]
            for group in groups:
                paid = _pay(sources, ability["pips"], ability["mana"])
                if paid is None:
                    break
                sources = paid
                for c in group:
                    c["unwalled"] = turn
                    wake(c, turn)
                    if ability["toughness"]:
                        c["by_toughness"] = turn
                    if ability["pump"]:
                        pumped[id(c)] = pumped.get(id(c), 0) + ability["pump"] * (2 if c["ds"] else 1)
        return sources

    def keywords_of(c: dict) -> set:
        out = set(c["kw"])
        if c.get("linked") == turn_now:
            out.add("lifelink")
        if c.get("slips") == turn_now or any(p["creature"] is c for p in hive("six_block") + hive("wraith_form")):  # their blockers come in fours at most
            out.add("unblockable")
        if c.get("deadly") == turn_now:
            out.add("deathtouch")
        if c.get("menaced") == turn_now:
            out.add("menace")
        if c.get("swung") == turn_now and any(p["creature"] is c for p in hive("fs_attacking")):
            out.add("first strike")
        if any(p["creature"] is c for p in hive("gate_vigil")) and gates():
            out.add("vigilance")
        if "Demon" in c["subtypes"] and hive("demon_lord"):
            out |= {"menace", "lifelink"}
        if c.get("flies") == turn_now:
            out.add("flying")
        if c.get("first") == turn_now:
            out.add("first strike")
        if c.get("vaulted") == turn_now:
            out |= {"deathtouch", "lifelink"}
        if hive("blessed_vigil") and has_blessing() and popular("creature").capitalize() in c["subtypes"]:
            out.add("vigilance")
        for p in permanents:
            out |= p["profile"]["team_kw"]
            for types, words in p["profile"]["hive"].get("kw_for", ()):
                if types & c["subtypes"]:
                    out |= words
        for item in equipment:
            if item["on"] is c:
                out |= item.get("kw", frozenset())
        if c.get("lifelink") or global_lifelink:
            out.add("lifelink")
        if c["ds"]:
            out.add("double strike")
        if hive("formation") and BLOCKS and any(p["creature"] is c for p in hive("formation")) and _blockers_at(turn_now)[2] < c["power"] + c["bonus"] + c["counters"] + c.get("temp", 0):
            out.add("unblockable")
        if hive("etched") and any(p["creature"] is c for p in hive("etched")) and artifact_count() >= 3:
            out.add("unblockable")
        if c.get("claws") == turn_now:
            out.add("double strike")
        if c.get("evaded") == turn_now:  # "target creature can't be blocked this turn"
            out.add("unblockable")
        return out

    def pick_variants(turn: int, sources: list) -> None:
        """Swap a card in hand for its kicked or teamwork version on a turn that can pay for it: kicked when the other plays still fit
        beside it, teamwork when creatures that couldn't attack can be tapped. (Warp is cast with what is left: see cast_warps.)"""
        idle_power = sum(power_of(x) for x in creatures if x["ready"] > turn and x.get("tapped") != turn)
        for i, c in enumerate(list(table.hand)):
            for v in c.get("variants") or ():
                if v["variant"] in ("warp", "encore", "unearth") or (v["variant"] == "team" and idle_power < v["tap_power"]) or pay_for(v, sources) is None:
                    continue
                if v["variant"] == "evoke" and pay_for(c, sources) is not None:
                    continue  # it can be cast in full: that is the better play
                if v["variant"] == "foretell" and foretold.get(id(c), turn) >= turn:
                    continue  # it has to have been foretold on an earlier turn
                if v["variant"] == "kick":
                    room, others = len(sources) - cost_of(v)[1], 0
                    for other in sorted((x["mv"] for x in table.hand if x is not c and x.get("profile") and x["mv"] <= len(sources))):
                        if others + other <= len(sources):
                            others += other
                    if room < others:
                        continue  # kicking would cost a cheaper play its mana
                table.hand[i] = {**v, "base": c}
                break

    def foretell_spare(turn: int, sources: list) -> list:
        """Exile cards face down for {2} with mana nothing else used, when they can't be cast this turn: next turn they cost their foretell price."""
        for c in table.hand:
            if id(c) in foretold or not any(v["variant"] == "foretell" for v in c.get("variants") or ()) or pay_for(c, sources) is not None:
                continue
            paid = _pay(sources, {}, 2)
            if paid is None:
                break
            sources = paid
            foretold[id(c)] = turn
        return sources

    def idle_rocks(turn: int, mana_left: int) -> list:
        """Mana rocks that could attack instead of tapping: their mana has to be spare."""
        return [e for e in table.battlefield if e.get("artifact") and not e["land"] and not e.get("treasure") and not e.get("once")
                and e["ready_turn"] <= turn and 0 < e["amount"] <= mana_left]

    def quiet_artifacts() -> list:
        """Permanents that are artifacts and not creatures."""
        return [p for p in permanents if p["creature"] is None and p.get("vehicle") is None and "Artifact" in (p["card"].get("type_line") or "")
                and not (p["profile"] or {}).get("equipment")]

    def stand_up(power: int, kw: frozenset, turn: int, sources: list, counters: int = 0, passing: bool = True) -> tuple[bool, list]:
        """Turn a quiet artifact or a spare mana rock into an attacker (for this turn, or for good). Returns (done, sources left)."""
        body = {"power": power, "subtypes": {"Artifact"}, "ds": False, "ready": turn, "bonus": 0, "counters": counters, "token": False,
                "decayed": False, "tough": power, "kw": kw, "born": turn}
        if passing:
            body["animated"] = True
        quiet = [p for p in quiet_artifacts() if not p.get("stood") == turn]
        if quiet:
            quiet[0]["stood"] = turn
            if not passing:
                quiet[0]["creature"] = body
        else:
            rocks = idle_rocks(turn, len(sources))
            rock = min((e for e in rocks if e.get("stood") != turn), key=lambda e: e["amount"], default=None)
            if rock is None:
                return False, sources
            sources = sources[rock["amount"]:]
            rock["stood"] = turn
            if not passing:
                table.battlefield.remove(rock)  # it attacks from now on instead of making mana
        creatures.append(body)
        return True, sources

    def artifact_moves(turn: int, sources: list) -> list:
        """Before combat: things that make something an artifact, or an artifact a creature."""
        for card in [c for c in table.hand if c.get("trick") == "rise_shine"]:
            paid, times = _pay(sources, {"U": 2}, 6) if card["trick_overload"] else None, len(quiet_artifacts())  # overload: each of them
            if paid is not None:
                times += len(idle_rocks(turn, len(paid)))
            if paid is None or times < 2:
                paid, times = _pay(sources, {"U": 1}, 2), 1
            if paid is None or not (quiet_artifacts() or idle_rocks(turn, len(paid))):
                continue  # nothing it could stand up with the mana left over
            sources = paid
            table.hand.remove(card)
            on_spell_cast(card, turn)
            yard.append(card)
            for _ in range(times):
                done, sources = stand_up(0, frozenset(), turn, sources, counters=card["trick_counters"], passing=False)
                if not done:
                    break
        for card in [c for c in table.hand if c.get("trick") == "iron_man"]:  # a 4/4 flyer for the turn, and a card
            able = [c for c in creatures if c["ready"] <= turn and may_attack(c) and power_of(c) < 3]
            if not able and not quiet_artifacts() and not idle_rocks(turn, len(sources) - card.get("mv", 3)):
                continue
            paid = pay_for(card, sources)
            if paid is None:
                continue
            sources = paid
            table.hand.remove(card)
            on_spell_cast(card, turn)
            yard.append(card)
            table.draw(card["trick_draw"])
            done, sources = stand_up(4, frozenset({"flying"}), turn, sources)
            if not done and able:
                small = min(able, key=power_of)
                small["temp"] = small.get("temp", 0) + max(0, 4 - power_of(small))
        for perm in list(permanents):
            profile = perm["profile"] or {}
            if profile.get("art_flyer") and ((perm.get("vehicle") or perm.get("creature") or {}).get("charge", 0) >= 2):  # Synthesizer Labship
                done, sources = stand_up(2, frozenset({"flying"}), turn, sources)
                if not done:
                    small = next((c for c in creatures if "Artifact" in c["subtypes"] and c is not perm["creature"] and power_of(c) < 2), None)
                    if small is not None:
                        small["temp"] = small.get("temp", 0) + 2 - power_of(small)
            if profile.get("art_mimic") and sources and perm["creature"] is not None and perm["creature"]["ready"] <= turn:  # Shuri
                model = max((c for c in creatures if "Artifact" in c["subtypes"] and not c.get("animated")), key=power_of, default=None)
                if model is not None and power_of(model) > power_of(perm["creature"]) + 1:
                    done, left = stand_up(model["power"] + model["counters"], model["kw"], turn, sources[1:])
                    if done:
                        sources = left
                        perm["creature"]["tapped"] = turn
            if profile.get("art_lender") and sources:  # Liquimetal Torque: worth it when artifact creatures get something
                paid_off = any(q["profile"]["type_anthem"] and q["profile"]["type_anthem"][0][0] == "subtype" and "Artifact" in q["profile"]["type_anthem"][0][1]
                               or any("Artifact" in (t.get("types") or ()) for t in q["profile"]["team_hits"]) for q in permanents if q["profile"])
                plain = [c for c in creatures if "Artifact" not in c["subtypes"] and c["ready"] <= turn and may_attack(c)]
                if paid_off and plain:
                    chosen = max(plain, key=power_of)
                    chosen["subtypes"] = set(chosen["subtypes"]) | {"Artifact"}
                    chosen["art_lent"] = True
                    sources = sources[1:]
            if profile.get("food_burn") and perm["creature"] is not None and perm["creature"]["ready"] <= turn:  # Ragost
                sources = serve_food(turn, sources, perm["creature"])
        return sources

    def take_food() -> bool:
        """Sacrifice an artifact that is least missed: junk, a Clue, an artifact token, a Treasure."""
        nonlocal junk_artifacts, clues
        if junk_artifacts:
            junk_artifacts -= 1
            gave_up(turn_now, token=True)
        elif clues:
            clues -= 1
            gave_up(turn_now, token=True, clue=True)
        else:
            token = min((c for c in creatures if c["token"] and "Artifact" in c["subtypes"]), key=power_of, default=None)
            treasure_entry = next((e for e in table.battlefield if e.get("treasure")), None)
            if token is not None and power_of(token) <= 2:
                give_up(token, turn_now)
            elif treasure_entry is not None:
                table.battlefield.remove(treasure_entry)
                gave_up(turn_now, token=True)
            else:
                return False
        return True

    def serve_food(turn: int, sources: list, ragost: dict) -> list:
        """{1}, {T}, sacrifice a Food: 3 to each opponent. Life gained untaps Ragost at the end step for a second helping."""
        if not sources or not take_food():
            return sources
        sources = sources[1:]
        ragost["tapped"] = turn
        deal_each(3)
        untaps = any(p["profile"]["food_untap"] for p in permanents)
        if untaps and len(sources) >= 3 and gained == gained_before[0] and any(p["profile"]["food_ping"] for p in permanents) and take_food():
            sources = sources[2:]  # {2} and a Food for 3 life, so that it untaps
            gain_life(3)
        if untaps and gained > gained_before[0] and sources and take_food():
            sources = sources[1:]
            deal_each(3)
        return sources

    gained_before: list = [0]  # `gained` starts each turn at 0, so any gain is above this

    def relic_worth(card: dict) -> float:
        """How good an artifact card is to get back: what it does on being cast, else its price (a land, a plain rock)."""
        return castable_value(card) if card.get("profile") else card.get("mv", 0)

    def partition_use(perm: dict) -> bool:
        """Reconnaissance Partition: a counter for a basic land tapped, while short of lands, else for a card."""
        modes = perm["profile"]["hive"]["partition"]
        if not perm.get("charge") or not modes:
            return False
        basic = next((c for c in table.library if c["kind"] == "land" and c.get("basic")), None)
        if "land" in modes and basic is not None and (sum(1 for e in table.battlefield if e["land"]) < 6 or "draw" not in modes):
            table.library.remove(basic)
            table.battlefield.append(table.land_entry(basic, turn_now, True))
            land_arrived(basic, turn_now)
        else:
            table.draw(1)
        perm["charge"] -= 1
        return True

    def hive_moves(turn: int, sources: list) -> list:
        """What the collective's artifacts do with the mana and creatures left after the spells."""
        for perm in hive("partition"):
            body = perm["creature"]
            if body is not None and body["ready"] <= turn and body.get("tapped") != turn and partition_use(perm):
                body["tapped"] = turn
        for perm in hive("charge_army"):  # Maturation Chamber: worth it from two counters
            paid = _pay(sources, {}, 4) if perm.get("charge", 0) >= 2 else None
            if paid is not None:
                sources = paid
                make_tokens([(perm["charge"], 1, frozenset({"Artifact", "Borg"}), False, 1, frozenset())], turn)
        if hive("bot_sac") and len(table.hand) <= 2:  # a 1-power token for a card when the hand runs low
            small = next((c for c in creatures if c.get("token") and "Artifact" in c["subtypes"] and power_of(c) <= 1), None)
            paid = _pay(sources, {}, 1) if small is not None else None
            if paid is not None:
                sources = paid
                give_up(small, turn)
                table.draw(1)
        if len(table.hand) <= 1 and sum(e["amount"] for e in table.battlefield) >= 8:  # Stonespeaker: a card, once there is mana to spare
            for perm in hive("flood_cash"):
                paid = _pay(sources, {}, 4)  # its own two mana, and {2}
                if paid is not None:
                    sources = paid
                    give_up_permanent(perm, turn)
                    table.draw(1)
        for entry in [e for e in table.battlefield if (e.get("card") or {}).get("ruins") and e["ready_turn"] <= turn]:  # Academy Ruins
            relic = max((c for c in yard if "Artifact" in (c.get("type_line") or "") and c.get("kind") != "land" and c.get("mv", 0) >= 3),
                        key=relic_worth, default=None)
            rest = list(sources)
            own = next((i for i, x in enumerate(rest) if set(x) == set(entry["makes"])), None)
            if relic is None or own is None:
                continue
            rest.pop(own)
            paid = _pay(rest, {"U": 1}, 2)
            if paid is not None:
                sources = paid
                yard.remove(relic)
                table.library.insert(0, relic)
        return sources

    arcanum: list = []  # the cards exiled under Urianger
    foe_life: dict = {}  # each opponent's life as the turn began

    def start_of_turn(turn: int) -> None:
        """What the permanents do before the turn's spells: Urianger's two taps, Archaeomancer's Map, the life to compare against."""
        for card in [c for c in table.hand if c.get("arcanum")]:  # not played last turn: it stays exiled
            table.hand.remove(card)
            arcanum.append(card)
        for foe in standing():
            foe_life[id(foe)] = foe["life"]
        teller = next((p for p in hive("arcanum_draw") if p["creature"] is not None and p["creature"]["ready"] <= turn), None)
        if teller is not None:
            if len(arcanum) >= 2 and teller["profile"]["hive"].get("arcanum_play"):
                for card in arcanum:
                    table.hand.append({**card, "arcanum": True})
                arcanum.clear()
                teller["creature"]["tapped"] = turn
            elif table.library:
                arcanum.append(table.library.pop(0))
                teller["creature"]["tapped"] = turn
        lands_in[0] = 0
        left_this_turn.clear()
        nontoken_dead[0] = 0
        for c in creatures:
            if c.pop("war_ds", False):
                c["ds"] = False
        for perm in hive("eons"):
            perm["eons"] = perm.get("eons", 0) + 2
            mill(perm["eons"])
        if hive("eons_draw") and not table.library:
            necro_return(turn)
        for perm in hive("trazyn"):  # the artifact cards in the graveyard lend their activated abilities
            printed = perm.setdefault("printed", perm["profile"])
            lent = [a for c in yard if "Artifact" in (c.get("type_line") or "") for a in ((c.get("profile") or {}).get("activated") or [])]
            perm["profile"] = {**printed, "activated": printed["activated"] + lent}
        batch_upkeep(turn)
        second_upkeep(turn)
        fourth_upkeep(turn)
        for _ in hive("tyrant_win"):
            if artifact_count() >= 20:
                deal_each(1000)
        for _ in hive("horn"):
            if table.library and table.library[0].get("creature") and popular("creature").capitalize() in (table.library[0].get("type_line") or ""):
                table.draw(1)
        for _ in hive("canonized"):
            if devotion_to(["W", "B"]) >= 7:
                make_tokens([(1, 4, frozenset({"Vampire", "Demon"}), False, 3, frozenset({"flying"}))], turn)
        for _ in hive("prophet"):
            if has_blessing() and table.library:
                top = table.library[0]
                table.draw(1)
                deal_each(top.get("mv", 0))
                gain_life(top.get("mv", 0))
        for key in ("reactor_tick", "cannon_charge"):
            for perm in hive(key):
                put_charge(perm, 1)
        binned[0] = 0
        for perm in hive("beacon"):  # a commander that has been taxed twice comes to hand instead
            nonlocal_beacon(perm, turn)
        for perm in hive("upkeep_land"):  # The Gitrog Monster eats a land or goes
            lands = [e for e in table.battlefield if e["land"]]
            if len(lands) >= 3:
                give_up_land(lands[-1], turn)
            elif perm in permanents:
                give_up_permanent(perm, turn)
        sunk = next((c for c in yard if c.get("dredge")), None)  # Dakmor Salvage, Life from the Loam instead of the draw
        if sunk is not None and turn > 1 and table.hand and len(table.library) >= sunk["dredge"] and not any(c.get("kind") == "land" for c in table.hand[:-1]):
            table.library.insert(0, table.hand.pop())
            mill(sunk["dredge"])
            yard.remove(sunk)
            table.hand.append(sunk)
        for perm in hive("station_drop"):
            if (perm.get("vehicle") or perm.get("creature") or {}).get("charge", 0) >= perm["profile"]["hive"]["station_drop"]:
                table.extra_now += 1
        if hive("map"):  # a land from hand each time an opponent gets ahead on lands
            for _ in range(len(standing())):
                spare = next((c for c in table.hand if c["kind"] == "land"), None)
                ahead = table.most_opponent_lands and table.most_opponent_lands() > sum(1 for e in table.battlefield if e["land"])
                if spare is None or not ahead:
                    break
                table.hand.remove(spare)
                table.battlefield.append(table.land_entry(spare, turn - 1, False))
                land_arrived(spare, turn)

    def after_combat(turn: int, sources: list) -> list:
        """Emet-Selch's second casting, and Reaper's Scythe taking souls at the end step."""
        sources = vampire_end(turn, sources)
        sources = hero_after_combat(turn, sources)
        sources = villain_end(turn, sources)
        sources = gear_end(turn, sources)
        sources = necron_end(turn, sources)
        sources = turtle_end(turn, sources, [c for c in creatures if c.get("swung") == turn])
        sources = batch_end(turn, sources)
        sources = third_end(turn, sources)
        sources = fourth_end(turn, sources)
        sources = second_end(turn, sources)
        for perm in hive("crawler_grow"):  # {T}: a counter, when it stayed home
            body = perm["creature"]
            if body is not None and body["ready"] <= turn and body.get("tapped") != turn and body.get("swung") != turn:
                body["tapped"] = turn
                add_counters(body, 1)
        for _ in hive("lux_end"):
            if counters_in_play() >= 30:
                deal_each(10)
        for perm in doomed_artifacts:
            if perm in permanents:
                give_up_permanent(perm, turn)
        doomed_artifacts.clear()
        for _ in hive("gadrak_end"):
            treasures(turn, nontoken_dead[0])
        for perm in borrowed:  # back to the command zone
            if perm in permanents:
                return_commander(perm)
        borrowed.clear()
        if hive("siege") and any("khans" in p["profile"]["hive"]["siege"] for p in hive("siege")):  # the second main phase's {G}{G}
            sources = sources + [{"G"}, {"G"}]
        for _ in hive("meren_end"):
            dead = [c for c in yard if c.get("creature") and c.get("profile")]
            if not dead:
                break
            here = [c for c in dead if c.get("mv", 0) <= experience[0]]
            card = max(here or dead, key=castable_value)
            yard.remove(card)
            if here:
                deal_each(resolve(card, turn))
            else:
                table.hand.append(card)
        hurt = sum(1 for foe in standing() if foe["life"] < foe_life.get(id(foe), foe["life"]))
        if hurt and hive("emet"):
            again = max((c for c in yard if re.search(r"Instant|Sorcery", c.get("type_line") or "") and c.get("profile")), key=castable_value, default=None)
            paid = pay_for(again, sources) if again is not None else None
            if paid is not None:
                sources = paid
                yard.remove(again)  # exiled once cast
                on_spell_cast(again, turn)
                deal_each(resolve({**again, "is_copy": True}, turn))
        for item in equipment:
            if item.get("souls"):
                more = hurt + (1 if lost else 0)
                item["bonus"] += more
                if item["on"] is not None:
                    item["on"]["bonus"] += more
        return sources

    landers = [0]  # Lander tokens waiting to be cashed

    def land_moves(turn: int, sources: list) -> list:
        """The sacrifice-lands engines, with the mana the spells left."""
        nonlocal gained
        while landers[0] and (paid := _pay(sources, {}, 2)) is not None:
            basic = next((c for c in table.library if c["kind"] == "land" and c.get("basic")), None)
            if basic is None:
                break
            sources = paid
            landers[0] -= 1
            table.library.remove(basic)
            table.battlefield.append(table.land_entry(basic, turn, True))
            land_arrived(basic, turn)
            gave_up(turn, token=True)
        for entry in [e for e in table.battlefield if (e.get("card") or {}).get("splits")]:  # Myriad Landscape
            paid = _pay(sources, {}, 3)  # its own mana and {2}
            basics = [c for c in table.library if c["kind"] == "land" and c.get("basic")]
            if paid is None or not basics or entry["ready_turn"] > turn:
                continue
            sources = paid
            for basic in [c for c in basics if c["name"] == basics[0]["name"]][:2]:
                table.library.remove(basic)
                table.battlefield.append(table.land_entry(basic, turn, True))
                land_arrived(basic, turn)
            give_up_land(entry, turn)
        for perm in hive("hull_draw"):  # Hearthhull: a land for two cards and another land drop
            ship = perm.get("vehicle") or perm.get("creature") or {}
            spare = land_to_give_up() or next((e for e in table.battlefield if e["land"]), None)
            if ship.get("charge", 0) >= 2 and spare is not None and any(c.get("kind") == "land" for c in table.hand) | (land_to_give_up() is not None):
                paid = _pay(sources, {}, 1)
                if paid is not None:
                    sources = paid
                    give_up_land(spare, turn)
                    table.draw(2)
                    table.extra_now += 1
        for _ in hive("land_for_mana"):  # Evendo: a spare land for {R}{R}, when something in hand is two mana short
            spare = land_to_give_up()
            if spare is not None and any(c.get("kind") != "land" and c.get("mv", 0) == len(sources) + 2 for c in table.hand):
                give_up_land(spare, turn)
                sources = sources + [{"R"}, {"R"}]
        if hive("yard_cast") and "yard_cast" not in used_this_turn and land_to_give_up() is not None:
            back = max((c for c in yard if c.get("permanent") and c.get("kind") != "land" and c.get("profile")), key=castable_value, default=None)
            paid = pay_for(back, sources) if back is not None else None
            if paid is not None:
                sources = paid
                used_this_turn.add("yard_cast")
                give_up_land(land_to_give_up(), turn)
                yard.remove(back)
                on_spell_cast(back, turn)
                deal_each(resolve(back, turn))
        for key in ("regrow_lands", "regrow_sac"):  # Multani, World Breaker: back to hand once the lands can pay for it
            for card in [c for c in yard if (c.get("profile") or {}).get("hive", {}).get(key)]:
                lands = [e for e in table.battlefield if e["land"]]
                paid = _pay(sources, {"G": 1} if key == "regrow_lands" else {}, card["profile"]["hive"][key][0])
                if paid is None or len(lands) < 7:
                    continue
                sources = paid
                yard.remove(card)
                table.hand.append(card)
                if key == "regrow_sac":
                    give_up_land(lands[-1], turn)
                else:
                    for entry in lands[-2:]:
                        table.battlefield.remove(entry)
                        if entry.get("card"):
                            table.hand.append(entry["card"])
        if hive("groundskeeper") and not any(c.get("kind") == "land" for c in table.hand):
            buried = next((c for c in yard if c.get("kind") == "land" and c.get("basic")), None)
            paid = _pay(sources, {"G": 1}, 2) if buried is not None else None
            if paid is not None:
                sources = paid
                yard.remove(buried)
                table.hand.append(buried)
        for key, pip, price in (("land_loot", "R", 2), ("land_life", "G", 1)):  # Soul of Windgrace: spare lands in hand
            while hive(key) and sum(1 for c in table.hand if c.get("kind") == "land") > (1 if key == "land_loot" else 3):
                paid = _pay(sources, {pip: 1}, price)
                if paid is None:
                    break
                sources = paid
                spare = next(c for c in table.hand if c.get("kind") == "land")
                table.hand.remove(spare)
                yard.append(spare)
                lands_to_yard([spare], turn)
                if key == "land_loot":
                    table.draw(1)
                else:
                    gain_life(3)
        if "sacrificed" in used_this_turn:  # Evendo: what it exiled can be played this turn
            for perm in hive("sac_play"):
                for card in perm.pop("pile", []):
                    table.hand.append({**card, "until": turn})
        while hive("top_lands") and table.library and table.library[0].get("kind") == "land" and table.drops_used < table.land_drops:
            card = table.library.pop(0)
            table.battlefield.append(table.land_entry(card, turn, None))
            table.drops_used += 1
            land_arrived(card, turn)
        if hive("coven") and table.library and table.library[0].get("creature") and len({strike_of(c) for c in creatures}) >= 3:
            top = table.library[0]
            paid = pay_for(top, sources) if top.get("profile") else None
            if paid is not None:
                sources = paid
                table.library.pop(0)
                on_spell_cast(top, turn)
                deal_each(resolve(top, turn))
        return sources

    def nonlocal_lost(n: int) -> None:
        nonlocal lost
        lost += n

    def pay_from_yard(card: dict, sources: list) -> list | None:
        """Pay for a spell cast from the graveyard; Lord of the Forsaken makes up the shortfall with life."""
        paid = pay_for(card, sources)
        if paid is not None or not hive("yard_mana"):
            return paid
        blood = [{"C"} for _ in range(min(card.get("mv", 0), 8))]
        paid = pay_for(card, sources + blood)
        if paid is None:
            return None
        nonlocal_lost(sum(1 for b in blood if not any(b is x for x in paid)))
        return [x for x in paid if not any(x is b for b in blood)]

    def cast_from_yard(card: dict, turn: int, sources: list, paid: list) -> list:
        nonlocal cast_count
        yard.remove(card)
        cast_count += 1
        for _ in hive("kelpie_cast"):
            table.draw(1)
        on_spell_cast(card, turn)
        deal_each(resolve(card, turn))
        return paid

    def yard_moves(turn: int, sources: list) -> list:
        """What the graveyard deck does with the mana the spells left."""
        worth = lambda c: castable_value(c) if c.get("profile") else c.get("mv", 0)
        for card in [c for c in yard if (c.get("profile") or {}).get("hive", {}).get("crawl")]:  # Gravecrawler, while a Zombie is out
            paid = pay_from_yard(card, sources) if any("Zombie" in c["subtypes"] for c in creatures) else None
            if paid is not None:
                sources = cast_from_yard(card, turn, sources, paid)
        if hive("kotis_cast") and "kotis" not in used_this_turn and len(yard) >= 4:
            best = max((c for c in yard if c.get("creature") and c.get("profile")), key=castable_value, default=None)
            paid = pay_from_yard(best, sources) if best is not None else None
            if paid is not None:
                used_this_turn.add("kotis")
                for fuel in sorted((c for c in yard if c is not best), key=lambda c: (c.get("kind") != "land", worth(c)))[:3]:
                    yard.remove(fuel)
                sources = cast_from_yard(best, turn, sources, paid)
        if hive("conduit") and not cast_this_turn:
            best = max((c for c in yard if c.get("permanent") and c.get("kind") != "land" and c.get("profile")), key=castable_value, default=None)
            paid = pay_from_yard(best, sources) if best is not None else None
            if paid is not None:
                sources = cast_from_yard(best, turn, sources, paid)
        for card in [c for c in yard if (c.get("profile") or {}).get("hive", {}).get("eternalize")]:
            pips, total = card["profile"]["hive"]["eternalize"]
            paid = _pay(sources, pips, total)
            if paid is not None and card in yard:
                sources = paid
                yard.remove(card)
                deal_each(resolve({**card, "is_token": True, "profile": {**card["profile"], "power": 4, "toughness": 4}}, turn))
        for card in [c for c in yard if (c.get("profile") or {}).get("hive", {}).get("jarad_back")]:
            lands = [e for e in table.battlefield if e["land"]]
            swamp = next((e for e in lands if "swamp" in e.get("types", ())), None)
            forest = next((e for e in lands if "forest" in e.get("types", ()) and e is not swamp), None)
            if len(lands) >= 7 and swamp is not None and forest is not None and card in yard:
                give_up_land(swamp, turn)
                give_up_land(forest, turn)
                yard.remove(card)
                table.hand.append(card)
        for perm in hive("evoker"):
            land = next((c for c in yard if c.get("kind") == "land"), None)
            held = [c for c in table.hand if c.get("creature") and "until" not in c]
            paid = _pay(sources, {"G": 1}, 1) if land is not None and len(held) >= 2 else None
            if paid is not None:
                sources = paid
                spare = min(held, key=worth)
                table.hand.remove(spare)
                binned[0] += 1
                yard.append(spare)
                land_from_yard(land, turn, True)
        for perm in hive("shigeki_ramp"):
            body = perm["creature"]
            if body is None or body["ready"] > turn or body.get("tapped") == turn or sum(1 for e in table.battlefield if e["land"]) >= 7:
                continue
            paid = _pay(sources, {"G": 1}, 2)
            if paid is not None and len(table.library) >= 8 and perm in permanents:
                sources = paid
                permanents.remove(perm)
                creatures[:] = [c for c in creatures if c is not body]
                table.hand.append(perm["card"])
                top = table.library[:4]
                del table.library[:4]
                land = next((c for c in top if c["kind"] == "land"), None)
                if land is not None:
                    top.remove(land)
                    table.battlefield.append(table.land_entry(land, turn, True))
                    land_arrived(land, turn)
                    land_entered(turn)
                binned[0] += len(top)
                yard.extend(top)
                lands_to_yard([c for c in top if c["kind"] == "land"], turn)
        for card in [c for c in table.hand if (c.get("profile") or {}).get("hive", {}).get("channel")]:
            back = sorted((c for c in yard if c.get("kind") != "land" and "Legendary" not in (c.get("type_line") or "")), key=worth, reverse=True)
            x = min(len(back), (len(sources) - 2) // 2)
            if x >= 2 and (paid := _pay(sources, {"G": 2}, 2 + 2 * x)) is not None:
                sources = paid
                table.hand.remove(card)
                for found in back[:x]:
                    yard.remove(found)
                    table.hand.append(found)
                binned[0] += 1
                yard.append(card)
        for perm in hive("weaver"):
            best = max((c for c in yard if c.get("kind") != "land" and c.get("mv", 0) >= 4), key=worth, default=None)
            paid = _pay(sources, {"B": 1, "G": 1}, 3) if best is not None and len(table.hand) <= 2 else None
            if paid is not None and perm in permanents:
                sources = paid
                kill_permanent(perm, turn, exiled=True)
                yard.remove(best)
                table.hand.append(best)
        for _ in hive("tasigur"):
            for _again in range(3):
                paid = _pay(sources, {}, 4) if len(table.library) > 12 else None
                if paid is None:
                    break
                sources = paid
                mill(2)
                theirs = min((c for c in yard if c.get("kind") != "land"), key=worth, default=None)  # their choice
                if theirs is not None:
                    yard.remove(theirs)
                    table.hand.append(theirs)
        for perm in hive("coliseum"):
            if len(yard) >= 7 and len(table.hand) <= 3 and perm.get("entry") in table.battlefield and (paid := _pay(sources, {"U": 1}, 2)) is not None:
                sources = paid
                entry = perm["entry"]
                permanents.remove(perm)
                give_up_land(entry, turn)
                table.draw(3)
                discard(3)
        for perm in hive("prophet"):  # its mana wasn't needed: it mills instead
            body = perm["creature"]
            if body is not None and body["ready"] <= turn and body.get("tapped") != turn and sources and len(table.library) > 10:
                sources = sources[1:]
                mill(2)
        for perm in hive("steward"):  # a fetch land among them: a spare token goes for a basic
            if any(c.get("fetch_sac") or c.get("splits") for c in perm.get("exiled_lands", ())):
                spare = min((c for c in creatures if c["token"] and c["ready"] <= turn and power_of(c) <= 1), key=power_of, default=None)
                basic = next((c for c in table.library if c["kind"] == "land" and c.get("basic")), None)
                if spare is not None and basic is not None:
                    give_up(spare, turn)
                    table.library.remove(basic)
                    table.battlefield.append(table.land_entry(basic, turn, True))
                    land_arrived(basic, turn)
                    land_entered(turn)
        for _ in hive("anchor"):
            if left_this_turn:
                zombie(turn)
        return sources

    def nonlocal_beacon(perm: dict, turn: int) -> None:
        nonlocal commander_in_hand
        if commander and commander_cast is None and not commander_in_hand and commander_tax >= 2 and perm.get("entry") in table.battlefield:
            entry = perm["entry"]
            permanents.remove(perm)
            give_up_land(entry, turn)
            commander_in_hand = True

    red_pool = [0]        # unspent red mana kept (Leyline Tyrant)
    fresh_red = [0]       # red mana an ability has just added, not yet among the sources
    nontoken_dead = [0]
    borrowed: list = []   # a commander Hellkite Courser put out until the end step
    storm_back: dict = {}  # how often a ramp enchantment has come back to hand

    def dragon_in(c: dict) -> None:
        """A Dragon you control has entered."""
        if "Dragon" not in c["subtypes"] and "Changeling" not in c["subtypes"]:
            return
        for perm in hive("hoard_gold"):
            perm["gold"] = perm.get("gold", 0) + 1
        for card in {id(c): c for c in table.cast_log if c.get("storm_return")}.values():  # Encroaching Dragonstorm: its ramp again
            if sum(1 for x in table.cast_log if x is card) > storm_back.get(id(card), 0):
                storm_back[id(card)] = storm_back.get(id(card), 0) + 1
                table.hand.append(card)
        for card in yard:
            if card.get("dragon_back") and not any(x[1].get("vine") is card for x in owed):
                owed.append((1, {"vine": card, "pips": {"R": 1}}, None))
        for perm in hive("sarkhan_copy"):
            body = perm["creature"]
            if body is not None and body is not c and body["ready"] <= turn_now:
                body["temp"] = max(body.get("temp", 0), c["power"] - body["power"])

    def deal_others(amount: int) -> None:
        """Damage to each opponent but the one that was attacked."""
        nonlocal damage, table_damage
        rest = standing()[:-1]
        for foe in rest:
            foe["life"] -= amount
        table_damage += amount * len(rest)

    def courser(turn: int) -> None:
        nonlocal commander_cast
        if commander and commander_cast is None and commander.get("profile"):
            commander_cast = turn
            deal_each(resolve(commander, turn))
            perm = next((p for p in permanents if p["commander"]), None)
            if perm is not None:
                borrowed.append(perm)
                if perm["creature"] is not None:
                    perm["creature"]["ready"] = perm["creature"]["sick"] = turn

    doomed_artifacts: list = []  # Depthshaker Titan's, sacrificed at the end step

    def counter_combat(turn: int, attackers: list) -> None:
        """Beginning of combat and the attack, for the counters deck."""
        for perm in hive("inspirit"):
            ship = perm.get("vehicle") or perm.get("creature") or {}
            if ship.get("charge", 0) >= 1 or perm.get("charge", 0) >= 1:
                holder = charge_holder(skip=perm)
                if holder is not None:
                    put_charge(holder, 2)
                else:
                    friend = max((c for c in creatures if "Artifact" in c["subtypes"] and c is not perm["creature"]), key=power_of, default=None)
                    add_counters(friend, 1)
        for perm in hive("gavel_charge"):
            put_charge(perm, 1)
        if not attackers:
            return
        for perm in hive("sensor"):
            put_charge(perm, 1)
        for c in attackers:
            if hive("melee") and "Artifact" in c["subtypes"]:  # one opponent attacked: +1/+1
                c["temp"] = c.get("temp", 0) + 1
        metal = sum(1 for c in attackers if "Artifact" in c["subtypes"])
        for _ in hive("alibou"):
            if metal:
                deal_one(metal)
                table.scry(metal)

    def counter_moves(turn: int, sources: list) -> list:
        """The counters deck's uses for the mana the spells left."""
        worth = lambda c: castable_value(c) if c.get("profile") else c.get("mv", 0)
        for item in equipment:  # Gavel of the Righteous: a counter off it pays the equip cost
            holder = item.get("holder")
            if holder is not None and item["on"] is None and creatures and holder.get("charge", 0) >= 1:
                holder["charge"] -= 1
                charge_check()
                attach(item, max(creatures, key=power_of), turn)
        for perm in hive("tapper"):
            body = perm["creature"]
            if body is not None and body["ready"] <= turn and body.get("tapped") != turn and (holder := charge_holder(skip=perm)) is not None:
                body["tapped"] = turn
                put_charge(holder, 1)
        for perm in hive("tapper_sac"):
            near = next((p for p in hive("reactor_win") if 18 <= p.get("charge", 0) < 20), None)
            if near is not None and perm in permanents:
                give_up_permanent(perm, turn)
                put_charge(near, 2)
        for perm in hive("forge_make"):
            if perm.get("charge", 0) >= 3:
                perm["charge"] -= 3
                make_tokens([(1, 9, frozenset({"Artifact", "Golem"}), False, 9, frozenset())], turn)
            elif (paid := _pay(sources, {}, 3)) is not None:
                sources = paid
                put_charge(perm, 1)
        for perm in hive("insight"):
            if (paid := _pay(sources, {}, 2)) is not None and len(table.library) > perm.get("charge", 0) + 4:
                sources = paid
                put_charge(perm, 1)
                table.draw(perm.get("charge", 0))
        for perm in hive("sensor_discover"):
            if perm.get("charge", 0) >= 2 and (paid := _pay(sources, {}, 1)) is not None:
                sources = paid
                perm["charge"] -= 2
                apply_effects(_boosted({**_effects_in(""), "discover": 4}, False), turn, None)
        for key, price, pips in (("moxite", 2, {}), ("defense_move", 5, {"W": 1})):
            for perm in hive(key):
                taker = next((p for k in ("reactor_win", "forge_make", "insight") for p in hive(k)), None)
                donor = max((p for p in permanents if p is not taker and p is not perm and p.get("charge", 0) >= 2
                             and not any(p["profile"]["hive"].get(k) for k in ("reactor_win", "forge_make", "insight"))), key=lambda p: p["charge"], default=None)
                if taker is not None and donor is not None and perm.get("used_at") != turn and (paid := _pay(sources, pips, price)) is not None:
                    sources, perm["used_at"] = paid, turn
                    moved, donor["charge"] = donor["charge"], 0
                    put_charge(taker, moved)
        for perm in hive("moxite"):  # its other mode: counters doing nothing become +1/+1 counters
            idle = max((p for p in hive("cannon_charge") if p.get("charge", 0) >= 2), key=lambda p: p["charge"], default=None)
            if "plus" in perm["profile"]["hive"]["moxite"] and idle is not None and creatures and perm.get("used_at") != turn and (paid := _pay(sources, {}, 2)) is not None:
                sources, perm["used_at"] = paid, turn
                moved, idle["charge"] = idle["charge"], 0
                add_counters(max(creatures, key=power_of), moved)
        for card in [c for c in yard if hive("emry") and "Artifact" in (c.get("type_line") or "") and c.get("profile") and c.get("kind") != "land"][:1]:
            body = hive("emry")[0]["creature"]
            if body is not None and body["ready"] <= turn and body.get("tapped") != turn and (paid := pay_from_yard(card, sources)) is not None:
                body["tapped"] = turn
                sources = cast_from_yard(card, turn, sources, paid)
        while incubators and (paid := _pay(sources, {}, 2)) is not None:
            sources = paid
            size = max(incubators)
            incubators.remove(size)
            add_counters(new_creature(0, {"Phyrexian", "Artifact"}, False, token_ready(turn)), size)
        for perm in hive("oracle_draw"):
            body = perm["creature"]
            if body is not None and body["counters"] >= 4 and (paid := _pay(sources, {}, 1)) is not None:
                sources = paid
                body["counters"] -= 4
                table.draw(3)
                if toughness_of(body) <= 0:
                    kill_permanent(perm, turn)
        for perm in hive("automaton"):
            body = perm["creature"]
            while body is not None and body["counters"] >= 2 and len(table.hand) <= 1 and perm in permanents:
                body["counters"] -= 2
                table.draw(1)
                if toughness_of(body) <= 0:
                    kill_permanent(perm, turn)
        for perm in hive("hulk_feed"):
            body = perm["creature"]
            spare = junk_artifacts > 0 or any(e.get("treasure") for e in table.battlefield)
            if body is not None and spare and (paid := _pay(sources, {}, 2)) is not None and take_food():
                sources = paid
                add_counters(body, 1)
        for perm in hive("counter_shield"):
            body = perm["creature"]
            if body is None or "indestructible" in body["kw"] or counters_in_play() - body["counters"] < 6 or (paid := _pay(sources, {}, 1)) is None:
                continue
            sources = paid
            nonlocal_lost(4)
            left = 3
            for holder in [c for c in creatures if c is not body]:
                taken = min(left, holder["counters"])
                holder["counters"] -= taken
                left -= taken
            for holder in permanents:
                taken = min(left, holder.get("charge", 0))
                if taken:
                    holder["charge"] -= taken
                    left -= taken
            body["kw"] = frozenset(body["kw"]) | {"indestructible"}
        for perm in hive("gardens"):
            entry = perm.get("entry")
            best = max((p for p in permanents if p is not perm and "Artifact" in (p["card"].get("type_line") or "") and not p["card"].get("is_token")
                        and 4 <= p["card"].get("mv", 0) < len(sources)), key=lambda p: worth(p["card"]), default=None)
            if best is not None and entry in table.battlefield and (paid := _pay(sources, {}, best["card"]["mv"] + 1)) is not None:
                sources = paid
                permanents.remove(perm)
                table.battlefield.remove(entry)
                copy_artifact(best["card"], turn, plain=True)
        return sources

    def return_commander(perm: dict) -> None:
        nonlocal commander_cast
        permanents.remove(perm)
        creatures[:] = [c for c in creatures if c is not perm["creature"]]
        commander_cast = None
        refresh()

    def dragon_moves(turn: int, sources: list) -> list:
        """The Dragon deck's uses for the mana the spells left."""
        worth = lambda c: castable_value(c) if c.get("profile") else c.get("mv", 0)
        for perm in hive("monstrous"):
            body = perm["creature"]
            if body is not None and not perm.get("monstrous") and (paid := _pay(sources, {"R": 2}, 7)) is not None:
                sources = paid
                perm["monstrous"] = True
                add_counters(body, perm["profile"]["hive"]["monstrous"])
        for perm in hive("dragon_ping"):
            body = perm["creature"]
            for _ in range(3):
                paid = _pay(sources, {"R": 1}, 4) if body is not None and body["counters"] > 0 else None
                if paid is None:
                    break
                sources = paid
                deal_one(2)
        for perm in hive("hoard_draw"):
            if perm.get("gold") and sources:
                perm["gold"] -= 1
                sources = sources[1:]
                table.draw(1)
        for perm in hive("haven"):
            back = max((c for c in yard if "Dragon" in (c.get("type_line") or "") and c.get("creature")), key=worth, default=None)
            if back is not None and perm.get("entry") in table.battlefield and (paid := _pay(sources, {}, 3)) is not None:
                sources = paid
                entry = perm["entry"]
                permanents.remove(perm)
                give_up_land(entry, turn)
                yard.remove(back)
                table.hand.append(back)
        for perm in hive("hideaway_play"):
            card = perm.get("hidden")
            if card is not None and sum(power_of(c) for c in creatures) >= 10 and (paid := _pay(sources, {"G": 1}, 2)) is not None:
                sources = paid
                perm["hidden"] = None
                if card.get("profile"):
                    free_cast(card, turn)
                else:
                    table.hand.append(card)
        if hive("thundermane") and table.library and table.library[0].get("creature"):
            top = table.library[0]
            if (top.get("profile") or {}).get("power", 0) >= 4 and (paid := pay_for(top, sources)) is not None:
                sources = paid
                table.library.pop(0)
                on_spell_cast(top, turn)
                deal_each(resolve(top, turn))
                if permanents and permanents[-1]["creature"] is not None:
                    permanents[-1]["creature"]["ready"] = permanents[-1]["creature"]["sick"] = turn
        return sources

    def clock_untaps(turn: int) -> None:
        """Unwinding Clock: the artifacts untap on each opponent's turn too, so their tap abilities that work then work again."""
        if not hive("clock"):
            return
        mana = sum(e["amount"] for e in table.battlefield if e.get("artifact") and not e.get("once") and e["ready_turn"] <= turn)
        for _ in range(len(standing())):
            left = mana
            for perm in list(permanents):
                if "Artifact" not in (perm["card"].get("type_line") or "") or perm["creature"] is not None and perm["creature"]["ready"] > turn:
                    continue
                if perm["profile"]["hive"].get("partition"):
                    partition_use(perm)
                for a in perm["profile"]["activated"]:
                    if a["tap"] and not a["sorcery"] and not a["once"] and not a.get("self_sac") and not a.get("land_sac") and a["mana"] <= left:
                        left -= a["mana"]
                        apply_effects(a, turn, perm["creature"])
                        break

    def animate_lands(turn: int, sources: list) -> list:
        """Creature lands (Mishra's Factory, Needle Spires): pay the animation price with mana the spells left over, keeping back the
        land's own mana, since it taps to attack. Animated, it is a creature until the next turn (a land that came in this turn is
        summoning sick, and one that already made mana can't attack)."""
        for entry in [p for p in table.battlefield if (p.get("card") or {}).get("grow_land") and p.get("came", turn) < turn and not p.get("animated") == turn]:
            g = entry["card"]["grow_land"]  # Crawling Barrens: each {4} is two more counters, kept for good; it fights as big as it has grown
            rest = list(sources)
            own = next((i for i, x in enumerate(rest) if set(x) == set(entry["makes"])), None)
            if own is None:
                continue
            rest.pop(own)
            paid = _pay(rest, {}, g["mana"])
            if paid is None:
                continue
            while paid is not None:
                sources, entry["grown"] = paid, entry.get("grown", 0) + g["counters"]
                paid = _pay(sources, {}, g["mana"])
            entry["animated"] = turn
            body = {"power": entry["grown"], "subtypes": {"Land"}, "ds": False, "ready": turn, "bonus": 0, "counters": 0,
                    "token": False, "decayed": False, "tough": entry["grown"], "kw": frozenset(), "born": turn, "land_of": entry}
            creatures.append(body)
            quicken(body)
        for entry in [p for p in table.battlefield if p.get("manland") and p.get("came", turn) < turn and not p.get("animated") == turn]:
            m = entry["manland"]
            if m.get("copy"):  # Hall of Echoes: a copy of the strongest creature you control, as it stands now
                model = max((c for c in creatures if not c.get("land_of")), key=power_of, default=None)
                if model is None:
                    continue
                m = {**m, "power": power_of(model), "tough": toughness_of(model), "kw": frozenset(keywords_of(model) & {"flying", "double strike", "first strike", "haste", "menace", "trample", "lifelink", "deathtouch", "reach", "indestructible"})}
            rest = list(sources)
            own = next((i for i, x in enumerate(rest) if set(x) == set(entry["makes"])), None)
            if own is None:
                continue  # its mana is already spent
            rest.pop(own)
            paid = _pay(rest, m["pips"], m["mana"])
            if paid is None:
                continue
            sources = paid
            entry["animated"] = turn
            body = {"power": m["power"], "subtypes": {"Land", "Robot", "Artifact"} if m.get("robot") else {"Land"}, "ds": "double strike" in m["kw"], "ready": turn, "bonus": 0, "counters": 0,
                    "token": False, "decayed": False, "tough": m["tough"], "kw": m["kw"] - {"double strike"}, "born": turn, "land_of": entry}
            creatures.append(body)
            quicken(body)
        return sources

    def cast_warps(turn: int, sources: list) -> list:
        """Cast cards for their warp price with the mana the full-price plays left over: the card does what it does on entering, then
        leaves at the end step and is back in hand to cast for its full price (a haste creature attacks before it goes)."""
        nonlocal cast_count
        options = [(c, v) for c in [*table.hand, *(x for x in yard if x.get("warp_yard"))] for v in c.get("variants") or ()
                   if v["variant"] == "warp" and id(c) not in warped_once]
        for c, v in sorted(options, key=lambda cv: -castable_value(cv[1])):
            home = table.hand if any(c is x for x in table.hand) else yard
            if not any(c is x for x in home) or pay_for(c, sources) is not None:
                continue  # affordable for its full price: that is the better cast, and it is made in the main loop
            paid = pay_for(v, sources)
            if paid is None:
                continue
            sources = paid
            warped = {**v, "base": c}
            home.remove(c)
            cast_count += 1
            on_spell_cast(warped, turn)
            deal_each(resolve(warped, turn))
        return sources

    def harness_up(turn: int, sources: list) -> list:
        """The Soul Stone: with seven mana left over and a small creature to give up, it is harnessed for good (its own tap is part of the price)."""
        for perm in permanents:
            h = perm["profile"]["harness"]
            if not h or not h.get("back") or perm.get("harnessed") or not any(c.get("profile") for c in yard if c.get("creature")):
                continue
            fodder = weak_creatures()
            if not fodder:
                continue
            paid = _pay(sources, {h["pip"]: 1} if h["pip"] else {}, h["mana"])
            if paid is None:
                continue
            sources = paid
            remove_creature(fodder[0], turn, exiled=True)
            perm["harnessed"] = True
        return sources

    def harnessed_upkeep(turn: int) -> None:
        for perm in [p for p in permanents if p.get("harnessed")]:
            dead = [c for c in yard if c.get("creature") and c.get("profile")]
            if not dead:
                continue
            back = max(dead, key=lambda c: c["profile"]["power"])
            yard.remove(back)
            deal_each(resolve(back, turn))

    def cast_encores(turn: int, sources: list) -> list:
        """Encore: exile a creature card from the graveyard for its encore price: a copy for each opponent, hasty, sacrificed at the end
        step. What each copy does on entering happens each time. Not a cast, so nothing that counts spells sees it."""
        for c in [x for x in yard if x.get("creature") and x.get("variants")]:
            v = next((v for v in c["variants"] if v["variant"] in ("encore", "unearth")), None)
            paid = pay_for(v, sources) if v else None
            if paid is None or c not in yard:
                continue
            sources = paid
            yard.remove(c)
            for _ in range(max(1, opponents) if v["variant"] == "encore" else 1):  # unearth: the card itself, once
                deal_each(resolve({**v, "base": c}, turn))
        return sources

    def use_yard(turn: int, sources: list) -> list:
        """"{4}{B}{B}, Exile this card from your graveyard: ...": a card in the graveyard is used once for its effect."""
        for c in [x for x in yard if (x.get("profile") or {}).get("yard_use")]:
            use = c["profile"]["yard_use"]
            if use["counters"] and use["counters"]["target"] and not creatures:
                continue  # nothing to put the counters on: keep the card for later
            if use.get("regrow") and not any(x is not c and (use["regrow"] != "creature" or x.get("creature")) for x in yard):
                continue
            paid = _pay(sources, use["pips"], use["mana"])
            if paid is None or c not in yard:
                continue
            sources = paid
            yard.remove(c)
            apply_effects(use, turn, None)
        return sources

    def cast_from_hand(card: dict, turn: int, sources: list, cost: tuple | None = None, as_itself: bool = True) -> list | None:
        """For the referee: cast a card it chose (removal, goad). Returns the mana left, or None when it can't be paid.
        `as_itself` False: only what the referee does with it happens, and the card goes to the graveyard."""
        nonlocal cast_count
        paid = pay_for(card, sources) if cost is None else _pay(sources, *cost, types=_types_of(card))
        if paid is None:
            return None
        table.hand.remove(card)
        cast_count += 1
        on_spell_cast(card, turn)
        if as_itself and card.get("profile"):
            deal_each(resolve(card, turn))
        if not card.get("permanent", True):
            yard.append(card)
        return paid

    def crown(mine: bool) -> None:
        nonlocal monarch
        monarch = mine

    def pay_life(amount: int) -> None:
        nonlocal lost
        lost += amount

    if link:  # what the other side and the referee need from this one
        link.bind(SimpleNamespace(
            creatures=creatures, permanents=permanents, table=table, yard=yard, commander=commander, equipment=equipment,
            power_of=power_of, strike_of=strike_of, toughness_of=toughness_of, keywords_of=keywords_of, remove_creature=remove_creature,
            gain_life=gain_life, lose_life=pay_life, pay_for=pay_for, cast_cost=cost_of, on_spell_cast=on_spell_cast, refresh=refresh,
            they_lost=they_lost, together=together, new_turn=flip_deaths.clear,
            make_tokens=make_tokens, bring_back=lambda card: (yard.remove(card), deal_each(resolve(card, turn_now))),
            damage=lambda: damage, commander_damage=lambda: cmd_damage, net_life=lambda: life_banked + gained - lost,
            held=lambda: last_sources, turn=lambda: turn_now, cast_from_hand=cast_from_hand, monarch=lambda: monarch, crown=crown,
            poison=lambda: poison, add_poison=lambda n: add_poison(n, False), commander_out=lambda: commander_cast is not None))
        yield

    for turn in range(1, (link.max_turn if link else MAX_TURN) + 1):
        turn_now = turn
        theirs_at_start = table_damage
        milled.clear()
        for car in vehicles:  # last turn's crew stops being creatures; the crew untaps with everyone else
            car.pop("crewed", None)
            if any(car is x for x in creatures):
                creatures.remove(car)
        creatures[:] = [c for c in creatures if not c.get("land_of") and not c.get("animated")]  # a creature land or an animated artifact is itself again
        for c in creatures:
            if c.pop("art_lent", False):
                c["subtypes"] = set(c["subtypes"]) - {"Artifact"}
        for perm in list(permanents):  # a werewolf turns over at the upkeep after a turn with no spells (every turn but yours is quiet here)
            flip = perm["profile"]["transform"]
            if flip and flip.get("quiet") and perm["profile"]["back"] and perm["creature"] is not None and perm["creature"].get("born", turn) < turn:
                transform(perm)
        for perm in permanents:
            if perm.get("vehicle") is not None:
                perm["creature"] = None
        life_banked += gained - lost
        gained = lost = 0
        if TRACE:
            history.append((damage, cast_count, life_banked, len(table.hand), len(table.battlefield), table_damage, len(creatures), len(table.mana_sources(turn))))
        used_this_turn.clear()
        damage_before[0] = damage
        clock_untaps(turn)  # what happened on the opponents' turns since your last one
        start_of_turn(turn)
        if link:
            for c in creatures:
                c["away"] = False  # untap
        flip_deaths.clear()
        red_noncombat = 0
        spells_this_turn = 0
        instants_turn[0] = 0
        cast_this_turn.clear()
        deaths_turn = 0
        damage_turn_start = damage
        for c in creatures:  # double strike lent for last turn's attack
            if c.pop("lent_ds", False):
                c["ds"] = False
        cast_kinds.clear()
        for c in creatures:
            c["temp"] = 0  # prowess and exalted wear off
        lands_before = sum(1 for p in table.battlefield if p["land"])
        if watches_lands:
            for i in range(opponents):
                if (i < seat or turn > 1) and rng.random() < OPPONENT_LAND_CHANCE:
                    opp_lands[i] += 1
            for perm in permanents:  # Land Tax: three basic lands into the hand at upkeep when an opponent is ahead on lands
                if perm["profile"]["land_tax"] and opp_ahead():
                    for _ in range(perm["profile"]["land_tax"]):
                        found = next((c for c in table.library if c["kind"] == "land" and c.get("basic")), None)
                        if found is None:
                            break
                        table.library.remove(found)
                        table.hand.append(found)
        table.land_drops = drops_allowed()
        table.skip_draw = any(p["profile"]["skip_draw"] for p in permanents)
        if turn == 1:
            for leyline in [c for c in table.hand if c.get("opening_free")]:  # a Leyline in the opening hand starts on the battlefield
                table.hand.remove(leyline)
                deal_each(resolve(leyline, turn))
        table.untapped_lands = any(p["profile"]["lands_untapped"] for p in permanents)
        table.double_draws = any(p["profile"]["double_draws"] for p in permanents)
        miracle = table.library[0] if table.library and not table.skip_draw and hive("molecule") else None
        table.begin_turn(turn)
        villain_upkeep(turn, miracle)
        harnessed_upkeep(turn)
        for perm in [p for p in permanents if p["profile"]["sac_grow"] and p["creature"] is not None]:  # Redcap Gutter-Dweller
            fodder = [c for c in weak_creatures() if c["token"] and c is not perm["creature"] and power_of(c) <= 1]
            if fodder:
                give_up(fodder[0], turn)
                add_counters(perm["creature"], 1)
                table.draw(1)
        for cards in emblem_rules("draw_step"):  # Sarkhan
            table.draw(cards)
        for entry in [e for e in table.battlefield if e.get("saga") and e["land"] and turn - e["came"] == 2]:  # Urza's Saga, chapter III: a cheap artifact, then the Saga goes
            table.battlefield.remove(entry)
            if entry["saga"]["fetch"]:
                found = max((c for c in table.library if c.get("kind") == "rock" and c["mv"] <= 1), key=lambda c: c["amount"], default=None)
                if found is not None:
                    table.library.remove(found)
                    table.battlefield.append({"makes": found["makes"], "amount": found["amount"], "ready_turn": turn + (1 if found.get("tapped") else 0), "land": False,
                                              "artifact": True, "only": found.get("only"), "upgrade": found.get("upgrade")})
                    artifact_entered(turn, card=found)
        for due in [c for t, c in rebounds if t < turn]:  # Rebound: cast it again for free at the upkeep, then it goes to the graveyard
            rebounds[:] = [(t, c) for t, c in rebounds if c is not due]
            free_cast({**due, "is_copy": True, "rebound": False}, turn)
            yard.append(due)
        for card in list(paradigms):  # "at the beginning of each of your first main phases, you may cast a copy of this spell without paying its mana cost"
            free_cast({**card, "is_copy": True, "paradigm": False}, turn)
        extra_mana = commander_and_permanent_mana(turn) + (emblem_mana(turn) if held_emblems else [])
        sources = cube_up(turn, table.mana_sources(turn) + extra_mana)
        mana_at_start = len(sources)
        turn_pool = list(sources)  # every source this turn, to see afterwards which pain lands were spent
        for played in table.lands_played:
            land_arrived(played, turn)
        entered = sum(1 for p in table.battlefield if p["land"]) - lands_before
        drops_left = table.land_drops - len(table.lands_played)
        while drops_left > 0 and any(p["profile"]["recast"] or p["profile"]["yard_lands"] for p in permanents):
            land = next((c for c in yard if c.get("kind") == "land"), None)  # a land drop from the graveyard
            if land is None:
                break
            yard.remove(land)
            tapped = table.enters_tapped(land, turn)
            table.battlefield.append(table.land_entry(land, turn, tapped))
            if not tapped:
                sources = sources + [source_of(land)]
                turn_pool.append(sources[-1])
            land_arrived(land, turn)
            table.drops_used += 1
            drops_left -= 1
            entered += 1
        for _ in range(entered):  # landfall, for what is already out
            land_entered(turn)
        table_casts(turn)
        if turn > 1:  # the opponents' draw steps since our last turn
            before_theirs = damage
            opponents_draw(1 + extra_draws, extra_draws)
            table.draw(extra_draws)  # "each player" includes us
            table.draw(len(standing()) * sum(p["profile"]["their_draw_step"] for p in permanents))  # The Theorist: a card for each opponent's draw step
            deal_each(sum(hit(p["profile"]["opp_upkeep"], p["profile"]["opp_upkeep_red"]) for p in permanents)
                      + sum(emblem_rules("opp_upkeep")))  # and the emblems they hold
            for foe in standing():  # our own draw step counts for Ob Nixilis too
                drain_foe(foe, foe.get("per_draw", 0))
            for cards in emblem_rules("their_draw_step"):  # Teferi
                table.draw(cards * opponents)
            for made in emblem_rules("each_end_tokens"):  # made on their end steps, so they can attack now
                for _ in range(opponents):
                    make_tokens([made], turn - 1)
            if link:
                for count in emblem_rules("edict"):  # Sorin
                    link.edict(count)
            if damage > before_theirs:  # they lost life on their own turns (Valgavoth), once for each opponent
                for perm in list(permanents):
                    for t in perm["profile"]["opp_lost"]:
                        for _ in range(opponents):
                            apply_effects(t, turn, perm["creature"])
            for perm in list(permanents):  # Sauron: assumed one spell from each opponent a turn cycle
                if perm["profile"]["opp_cast"]:
                    for _ in range(opponents):
                        apply_counters(perm["profile"]["opp_cast"], turn - 1, perm["creature"])
            life_banked += gained - lost
            gained = lost = 0  # what happened on their turns isn't "this turn"
            used_this_turn.clear()
        if wipe_turn and turn == wipe_turn and not wiped:
            wiped = True
            guard = next((c for c in table.hand if c.get("protect")), None)
            paid = pay_for(guard, sources) if guard and creatures else None
            if paid is not None:  # a protection spell in hand: the board survives
                sources = paid
                table.hand.remove(guard)
                yard.append(guard)
                if guard.get("burst"):
                    add_counters(max(creatures, key=power_of), 1)
            else:
                held = []
                for perm in hive("land_shield"):
                    body = perm["creature"]
                    paid = land_shield(body, sources) if body is not None else None
                    if paid is not None:
                        sources = paid
                        held.append((body, body["kw"]))
                        body["kw"] = frozenset(body["kw"]) | {"indestructible"}
                wipe_board(turn)
                for body, words in held:
                    body["kw"] = words
        if spot_chance and turn >= 3 and creatures and rng.random() < spot_chance:   # an opponent has removal
            # the opponent with removal spends it on a creature that is part of a combo, waiting ones first, before the biggest creature
            wanted = [set(combo_waiting[0] or ()) if combo_turn == turn else set(), set().union(*(set(c["pieces"]) for c in combos))]
            victim = next((p for pieces in wanted for p in permanents if (p["creature"] is not None or p["card"].get("creature"))
                           and _name_keys(p["card"].get("name", "")) & pieces), None)
            target = victim["creature"] if victim is not None else max(creatures, key=power_of, default=None)
            for _ in hive("crime"):  # Patrolling Peacemaker: the removal spell is a crime
                proliferate()
            if target is not None and "Dragon" in target["subtypes"]:  # Thunderbreak Regent answers
                for _ in hive("regent"):
                    deal_one(3)
            shielded = land_shield(target, sources) if target is not None else None
            if shielded is not None:
                sources = shielded
            elif victim is not None:
                kill_permanent(victim, turn)
            elif creatures:
                remove_creature(max(creatures, key=power_of), turn)  # otherwise it takes your best creature
            refresh()
        return_returning(turn)  # what died on the opponents' turns is back by their end steps
        if combo_turn == turn:
            combo_turn = None
            if all(p in on_battlefield or p in table.played for p in combo_waiting[0] or ()):    # every piece lived
                combo_goes_off(turn, combo_one[0])
                if table_turn:
                    break
        become_prepared("upkeep")
        for perm in list(permanents):
            treasures(turn, perm["profile"]["each_turn_treasure"])
            for _ in range(perm["profile"]["each_turn_tempt"]):
                tempt(turn)
        chapter_pump.clear()
        for saga in [p for p in permanents if p.get("lore") is not None]:
            if saga in permanents:
                deal_each(next_chapter(saga, turn))
        sources, fresh_red[0] = sources + [{"R"}] * fresh_red[0], 0
        discard(sum(p["profile"]["each_turn_discard"] for p in permanents))
        make_tokens(each_turn_tokens, turn)
        for perm in list(permanents):  # "at the beginning of your upkeep, if you control six or more lands, create a 5/5 Dragon"
            for t in perm["profile"]["end_if"]:
                if t["when"] == "upkeep" and turn_cond_holds(t["cond"], turn, perm):
                    apply_effects(t, turn, perm["creature"])
        for perm in list(permanents):
            gain_life(perm["profile"]["each_turn_gain"])
            lost += perm["profile"]["each_turn_lose"] + (perm.get("burden", 0) if perm["profile"]["burden_lose"] else 0)
        each_turn_counters("start", turn)
        for perm in list(permanents):
            scaled = perm["profile"]["each_turn_scaling"]
            if scaled:
                (deal_one if scaled.get("one") else deal_each)(hit(scaling_value(scaled["kind"]), scaled["red"]))
            mill(perm["profile"]["each_turn_mill"])
        # a known combo that wins the game: cast whatever pieces are missing and it goes off (next turn if a
        # creature piece needs to lose summoning sickness first)
        def try_combos() -> bool:
            nonlocal sources, commander_cast, cast_count, combo_fired, combo_turn, kill_turn, table_turn
            for combo in combos:
                found = combo_pieces(combo, turn, sources)
                if found is None:
                    continue
                casts, sources = found
                sick = False
                for card in sorted(casts, key=lambda c: c is commander):    # the commander last: its discard can't take a piece still in hand
                    if card is commander:
                        commander_cast = turn
                    else:
                        table.hand.remove(card)
                        if card["kind"] == "land":
                            table.played.update(_name_keys(card.get("name", "")))
                    if card is commander or card.get("kind") == "land" or not re.search(r"Instant|Sorcery", card.get("type_line") or ""):
                        on_battlefield.update(_name_keys(card.get("name", "") if card is not commander else commander["name"]))
                    sick = sick or (card.get("creature") and not (card.get("profile") or {}).get("haste") and not hasty_all())
                    if card.get("kind") != "land":
                        on_spell_cast(card, turn)
                    if card.get("profile"):
                        deal_each(resolve(card, turn))
                    cast_count += 1
                combo_fired = True
                combo_used[0] = combo["pieces"]
                if sick:
                    combo_turn, combo_one[0] = turn + 1, combo.get("one", False)
                    combo_waiting[0] = combo["pieces"]
                else:
                    combo_goes_off(turn, combo.get("one", False))
                return True
            return False

        def missing_pieces(combo: dict) -> list[str]:
            return [p for p in combo["pieces"] if p not in on_battlefield and p not in table.played
                    and not any(p in _name_keys(c.get("name", "")) for c in table.hand)
                    and not (commander and commander_cast is None and p in commander["keys"])]

        def tutor_target(card: dict):
            """What a tutor would fetch: the one missing piece of the nearest combo, else the best damage card."""
            allowed, most = card["tutor"]["types"], card["tutor"]["max_mv"]

            def fetches(c: dict) -> bool:
                return ((allowed is None or any(t in c["type_line"] for t in allowed))
                        and all(t in c["type_line"] for t in card["tutor"]["every"])
                        and (most is None or c.get("mv", 0) <= most))

            for combo in combos:
                missing = missing_pieces(combo)
                if len(missing) == 1:
                    hit = next((c for c in table.library if missing[0] in _name_keys(c.get("name", "")) and fetches(c)), None)
                    if hit is not None:
                        return hit
            # haste alone is not a damage card
            pool = [c for c in table.library if c.get("profile") and fetches(c)
                    and (c["profile"]["creature"] or _useful({**c["profile"], "global_haste": False}))]
            return max(pool, key=castable_value, default=None)

        def cast_tutors() -> None:
            nonlocal sources, cast_count
            for card in sorted((c for c in table.hand if c.get("tutor")), key=lambda c: c["mv"]):
                target = tutor_target(card)
                if target is None:
                    continue
                victim = None
                if card["tutor"].get("sacrifice"):  # the price is a creature: the smallest one (a token first), never the commander
                    victim = next(iter(sorted(weak_creatures(), key=lambda c: (not c["token"], power_of(c)))), None)
                    if victim is None:
                        continue
                paid = pay_for(card, sources, card["tutor"]["activate"])
                if paid is None:
                    continue
                sources = paid
                table.hand.remove(card)
                table.library.remove(target)
                table.hand.append(target)
                if victim is not None:  # last: its death triggers can reshuffle the library or the hand
                    give_up(victim, turn)
                cast_count += 1
                on_spell_cast(card, turn)
                yard.append(card)

        try_combos()
        if table_turn:
            break
        if combos or any(c.get("tutor") for c in table.hand):
            cast_tutors()
            try_combos()
            if table_turn:
                break
        # Entomb, Buried Alive: the best creatures of the library go to the graveyard, but only when something is in hand to bring them back
        for spell in [c for c in table.hand if c.get("entomb")]:
            if not any(c is spell for c in table.hand):
                continue  # the first one's cast discarded or played it
            if not any(c.get("reanimate") for c in table.hand):
                break
            pool = sorted((c for c in table.library if c.get("profile") and c["profile"]["creature"]), key=lambda c: -c["profile"]["power"])[:spell["entomb"]]
            if not pool:
                continue
            paid = pay_for(spell, sources)
            if paid is None:
                continue
            sources = paid
            table.hand.remove(spell)
            cast_count += 1
            on_spell_cast(spell, turn)
            yard.append(spell)
            for put in pool:
                if any(put is x for x in table.library):  # a card the cast set off may have drawn it
                    table.library.remove(put)
                    yard.append(put)
            rng.shuffle(table.library)
        # bring creatures back from the graveyard (destroyed or milled)
        for spell in [c for c in table.hand if c.get("reanimate")]:
            if not any(spell is h for h in table.hand):  # an earlier one's creatures arriving moved it (a discard, a cast)
                continue
            dead = [c for c in yard if c.get("creature")]
            milling = spell.get("reanimate_mill", 0) if len(table.library) > spell.get("reanimate_mill", 0) else 0  # Breach the Multiverse mills first
            if not dead and not milling:
                break

            def pick_revived() -> list:
                found = [c for c in yard if c.get("creature")]
                ranked = sorted(found, key=lambda c: -(c["profile"]["power"] if c.get("profile") else 0))
                return found if spell["reanimate"] in ("mass", "swap") else ranked[:2] if spell["reanimate"] == "two" else ranked[:1]
            revived = pick_revived()
            if not milling and sum(c["profile"]["power"] for c in revived if c.get("profile")) < spell["mv"]:
                continue  # not worth the turn's mana: wait for something bigger in the graveyard
            if spell["reanimate"] == "swap" and sum(c["profile"]["power"] for c in revived if c.get("profile")) <= sum(power_of(c) for c in creatures) + 4:
                continue  # Living Death gives up the board for the graveyard: only when the graveyard is the bigger one
            price = None
            if spell["reanimate"] == "two":  # Victimize: a creature of yours goes first, a token before a card, never the commander
                price = next(iter(sorted(weak_creatures(), key=lambda c: (not c["token"], power_of(c)))), None)
                if price is None:
                    continue
            paid = pay_for(spell, sources)
            if paid is None:
                continue
            sources = paid
            if price is not None:
                give_up(price, turn)
            table.hand.remove(spell)
            cast_count += 1
            on_spell_cast(spell, turn)
            yard.append(spell)
            if milling:
                mill(milling)
                revived = pick_revived()
            if spell["reanimate"] == "swap":  # exile theirs first, then everything on the battlefield is sacrificed, then they come back
                for back in revived:
                    yard.remove(back)
                wipe_board(turn)
                for back in revived:
                    if back.get("profile"):
                        deal_each(resolve(back, turn))
                continue
            for back in revived:
                if not any(back is y for y in yard):
                    continue  # a death trigger moved it
                yard.remove(back)
                lost += back.get("mv", 0) if spell.get("reanimate_cost") else 0  # Reanimate
                if back.get("profile"):
                    deal_each(resolve(back, turn))
                    if spell.get("reanimate_gear") and permanents and permanents[-1]["card"] is back and permanents[-1]["creature"] is not None:
                        wearer = permanents[-1]["creature"]  # Unfinished Business: up to two pieces come back already on it
                        for gear in [c for c in yard if "Equipment" in (c.get("type_line") or "") and c.get("profile")][:2]:
                            yard.remove(gear)
                            deal_each(resolve(gear, turn))
                            if equipment and equipment[-1].get("card") is gear:
                                equipment[-1]["on"] = wearer
                    if spell.get("reanimate_weaker") and permanents and permanents[-1]["card"] is back and permanents[-1]["creature"] is not None:
                        permanents[-1]["creature"]["bonus"] -= 1  # Animate Dead's -1/-0
        if link:  # answer the other board first
            sources = link.answers(turn, sources)
        pick_variants(turn, sources)
        # commander first, then the best damage per mana
        if commander and commander_cast is None and commander["profile"]:
            tax = 0 if commander_in_hand else commander_tax
            if pay_for(commander, sources, tax) is None:
                sources = ritual_into(commander, turn, sources, tax)
            paid = pay_for(commander, sources, tax)
            if paid is not None:
                sources, commander_cast, commander_in_hand = paid, turn, False
                on_spell_cast(commander, turn)
                deal_each(resolve(commander, turn))
        def wheels(card: dict) -> bool:
            return not card["permanent"] and any(a["group_draw"] and a["group_draw"]["lose"] for a in card["profile"]["etb_special"])

        castable = [c for c in table.hand if c.get("profile")]
        # best value per mana, one-shot burn last: it takes the mana left once the permanents are down (and their triggers see it)
        # a sweeper that will come back at the opponents goes first, before the mana is spent on things it would destroy
        castable.sort(key=lambda c: (not (c["profile"]["sweep"] and sweep_worth(c["profile"]["sweep"])), bool(c["profile"]["x_use"]),
                                     c["profile"]["storm"], wheels(c),
                                     bool((c["profile"]["burn"] or c["profile"]["creature_burn"] or c["profile"]["sweep"] or c["profile"]["pump_one"])
                                          and not c["permanent"]), -castable_value(c)))
        pump = sum(chapter_pump)
        pump_ones: list[int] = []  # tricks cast this turn: each is +N for the best attacker
        free_once = len([x for x in emblem_rules("free_spells") if x == "once"])  # Chandra: the dearest card each turn
        dearest = max(castable, key=lambda c: c["mv"], default=None) if free_once else None
        for c in castable:
            p = c["profile"]
            if c not in table.hand:  # a wheel threw it away
                continue
            if c.get("multikick"):  # as many kicks as the mana left allows
                kicks = max(0, (len(sources) - cost_of({**c, "_kicks": 0})[1]) // c["multikick"])
                while kicks and pay_for({**c, "_kicks": kicks}, sources) is None:
                    kicks -= 1
                c["_kicks"] = kicks
            if c.get("squad"):  # pay the squad cost as often as the mana left allows
                more = max(0, (len(sources) - cost_of({**c, "_squad": 0})[1]) // c["squad"])
                while more and pay_for({**c, "_squad": more}, sources) is None:
                    more -= 1
                c["_squad"] = more
            if p["x_use"]:  # X takes what mana is left: a creature from 1, anything else from 2
                per = p["x_use"]["per"]
                x = (len(sources) - cost_of({**c, "_x": 0})[1]) // per
                least = 1 if p["creature"] or p["x_use"].get("charges") else 2
                while x >= least and pay_for({**c, "_x": x}, sources) is None:
                    x -= 1
                if x < least:
                    continue
                c["_x"] = x
            if wheels(c) and not draw_punishers and len(table.hand) > 3:
                continue  # hold the wheel until a punisher is out, unless the hand is nearly empty
            if not c["permanent"] and p["etb_special"] and all(x["counters"] for x in p["etb_special"]) and not _useful({**p, "etb_special": []}):
                if all(x["counters"]["target"] for x in p["etb_special"]) and not creatures:
                    continue  # nothing to put the counters on
                if all(x["counters"]["proliferate"] and not x["counters"]["target"] for x in p["etb_special"]) and not (
                        any(x["counters"] for x in creatures) or any(q["profile"]["loyalty"] for q in permanents)):
                    continue
            if p["extra_draws"] and not p["creature"] and not p["draw_punish"] and not draw_punishers:
                continue  # giving opponents cards is only a plan once it hurts them
            if not link and p["pact"] and not _useful({**p, "pact": None}):
                continue  # nobody to make sacrifice
            if p["no_lands"] and sum(1 for e in table.battlefield if e["land"]) < 7:
                continue  # not before the lands are down: it stops the land drops
            if p["pump"] and len([x for x in creatures if x["ready"] <= turn]) < 2:
                continue
            if p["pump_one"] and not [x for x in creatures if x["ready"] <= turn]:
                continue  # nothing to attack with
            if (p["aura"] or p["aura_bite"] or (p["reflect"] and not p["creature"])) and not creatures:
                continue
            if p["doubles"] and not p["creature"] and not any(
                    has_trigger(x, p["doubles"]["event"]) for x in [*(y for y in table.hand if y is not c), *(q["card"] for q in permanents)]):
                continue  # nothing to double yet
            if p["outlet"] and not p["creature"] and not outlet_plan(p["outlet"], None, turn)[0]:
                continue  # an outlet that is only an outlet waits until there is something worth feeding it
            if idle_without_mirror(p):
                continue
            if len(yard) < c.get("needs_yard", 0):
                continue
            given_up = None
            if (c.get("toll") or {}).get("sacrifice"):  # "as an additional cost, sacrifice a creature"
                given_up = draw_fodder("creature")
                if given_up is None:
                    continue
            if p["mass_polymorph"] and (len(weak_creatures()) < 2 or any(power_of(x) > 3 for x in creatures if not x.get("cmd"))):
                continue
            if c is not dearest and pay_for(c, sources) is None:
                sources = ritual_into(c, turn, sources)
                if c not in table.hand:
                    continue
            paid = sources if c is dearest else pay_for(c, sources)
            if paid is None:
                continue
            sources = paid
            table.hand.remove(c)
            if given_up:
                given_up()
            cast_count += 1
            if p["pump"]:
                pump += p["pump"]
            if p["pump_one"]:
                pump_ones.append(p["pump_one"])
            on_spell_cast(c, turn)
            floor_mv = next((q["profile"]["cascade"] for q in permanents if q["profile"]["cascade"]), 0)
            if floor_mv and c["mv"] >= floor_mv and not c.get("devo"):
                cascade(c["mv"], turn)  # "cascade, cascade"
                cascade(c["mv"], turn)
            copies = min(spells_this_turn - 1, 12) if p["storm"] else 0
            if held_emblems and re.search(r"Instant|Sorcery", c.get("type_line") or ""):
                copies += sum(min(spells_this_turn - 1, 12) for _ in emblem_rules("storm_spells"))
                copies += sum(n for n, red_only in emblem_rules("copies") if not red_only or c.get("devo", {}).get("R"))
            deal_each(resolve(c, turn))
            for _ in range(copies):  # one copy for each spell cast before it this turn
                deal_each(resolve({**c, "is_copy": True}, turn))
        sources = cast_warps(turn, sources)
        sources = harness_up(turn, sources)
        sources = cast_encores(turn, sources)
        sources = use_yard(turn, sources)
        sources = foretell_spare(turn, sources)
        for c in table.hand:
            c.pop("_x", None)
        table.hand[:] = [c.get("base") or c for c in table.hand]  # a kicked or warped version that wasn't cast goes back to being the card
        sources = cast_spare_rituals(turn, sources)
        sources = cast_prepared(turn, sources)
        play_from_top(turn)
        # Muldrotha: one permanent spell of each type from the graveyard each turn
        if any(p["profile"]["recast"] for p in permanents):
            for kind in ("Artifact", "Creature", "Enchantment", "Planeswalker"):
                options = sorted((c for c in yard if c.get("profile") and kind in (c.get("type_line") or "")
                                  and not (c.get("toll") or {}).get("sacrifice") and len(yard) > c.get("needs_yard", 0)),
                                 key=lambda c: -castable_value(c))
                for c in options:
                    paid = pay_for(c, sources)
                    if paid is None or (c["profile"]["aura"] and not creatures):
                        continue
                    sources = paid
                    yard.remove(c)
                    cast_count += 1
                    on_spell_cast(c, turn)
                    deal_each(resolve(c, turn))
                    break
        # two-faced cards that turn over for mana
        for perm in list(permanents):
            flip = perm["profile"]["transform"]
            if flip and "mana" in flip and perm["profile"]["back"]:
                paid = _pay(sources, {}, flip["mana"])
                if paid is not None:
                    sources = paid
                    transform(perm)
        # equip: put loose Equipment on the carrier, and move a piece over when whoever has it can't attack (or, in a
        # voltron deck, isn't the commander). A living weapon stays with its germ.
        for item in equipment:
            carrier = (trigger_carrier(turn) if item.get("trigger_double") else None) or gear_carrier(turn) if creatures else None
            holder = item["on"]
            if carrier is None or holder is carrier:
                continue
            if holder is not None and (item.get("living_weapon") or carrier["ready"] > turn
                                       or not (holder["ready"] > turn or (voltron and carrier.get("cmd")))):
                continue
            paid = _pay(sources, {}, equip_price(item, carrier))
            if paid is not None:
                sources = paid
                attach(item, carrier, turn)
                used_this_turn.add("hojo")
                if "hojo_draw" not in used_this_turn and hive("hojo_draw"):  # equipping targets your creature
                    used_this_turn.add("hojo_draw")
                    table.draw(1)
        # Skullclamp: pay the equip cost to put it on a creature it kills (toughness 1), for the cards its death draws, when the
        # creature is a small token or worth more dead than attacking. One that isn't a 1-toughness creature is left alone.
        for perm in [p for p in permanents if p["profile"]["clamp"]]:
            clamp = perm["profile"]["clamp"]
            for _ in range(8):
                victim = min((c for c in creatures if not c.get("cmd") and toughness_of(c) <= clamp["shrinks"]
                              and ((c["token"] and power_of(c) <= 2) or death_value(c, turn) > power_of(c) * OUTLET_ATTACKS)),
                             key=power_of, default=None)
                paid = _pay(sources, {}, clamp["equip"]) if victim is not None else None
                if paid is None:
                    break
                sources = paid
                give_up(victim, turn)
                for _ in range(1 + extra_triggers("death")):
                    apply_effects(clamp["effects"], turn)
        # a creature that doesn't untap by itself (Grimgrin, Leviathan) is untapped for what it costs, when it is out of its
        # summoning sickness: a small creature or token to give up, or the Islands (the attack's own Islands too)
        for perm in [p for p in permanents if p["profile"]["untap_by"] and p["creature"] is not None]:
            way, c = perm["profile"]["untap_by"], perm["creature"]
            if c.get("floor", 0) <= turn or c.get("sick", 0) > turn:
                continue
            if way["creature"]:
                victim = min((x for x in creatures if x is not c and not x.get("cmd") and ((x["token"] and power_of(x) <= 2)
                                                                                   or death_value(x, turn) > power_of(x) * OUTLET_ATTACKS)),
                             key=power_of, default=None)
                if victim is None:
                    continue
                give_up(victim, turn)
            else:
                lands = [x for x in table.battlefield if x["land"] and x["makes"] == {"U" if way["land"] == "island" else "?"}]
                need = way["count"] + perm["profile"]["attack_lands"]
                if len(lands) < need:
                    continue
                for x in lands[:need]:
                    table.battlefield.remove(x)
            c["floor"], c["ready"] = turn, max(c["sick"], turn)
            add_counters(c, way["counter"])
        def builds(a: dict, perm: dict) -> bool:
            return a["cost"] > 0 or (a["cost"] == 0 and a.get("gain", 0) > 0 and perm["profile"]["loyalty_gain"] == "life")

        # planeswalkers: one loyalty ability each. Save up for a big ultimate when there is one; otherwise the most
        # valuable ability the loyalty can pay for without spending the planeswalker on something small
        given = [a for p in permanents for a in p["profile"]["grants"]]
        for perm in [p for p in permanents if p["profile"]["loyalty"] and not hive("no_loyalty")]:  # The Immortal Sun stops yours too
            if perm not in permanents:
                continue
            abilities = perm["profile"]["loyalty"]["abilities"] + given
            current = starting_loyalty(perm)
            options = [a for a in abilities if current + a["cost"] >= 0 and (not a["polymorph"] or weak_creatures())]
            ultimate = next((a for a in abilities if a["cost"] <= -6 and effect_value(a) > 0), None)
            if ultimate and ultimate in options:
                options = [ultimate]
            else:
                if ultimate and any(builds(a, perm) for a in options):
                    options = [a for a in options if builds(a, perm) or a["polymorph"]]
                options = [a for a in options if current + a["cost"] > 0] or options
            if options:
                best = max(options, key=lambda a: (effect_value(a), a["cost"]))
                pw_loyalty[id(perm)] = current + best["cost"]
                apply_effects(best, turn)
                for watcher in [w for w in permanents if w["profile"]["loyalty_tokens"]]:
                    make_tokens([watcher["profile"]["loyalty_tokens"]], turn)
                if pw_loyalty[id(perm)] <= 0 and perm in permanents:
                    kill_permanent(perm, turn)
        sources, fresh_red[0] = sources + [{"R"}] * fresh_red[0], 0
        for entry in [e for e in table.battlefield if e.get("saga") and e["land"] and e["saga"]["construct"] and turn - e["came"] == 1 and not e.get("built")]:
            paid = _pay(sources, {}, 3)  # chapter II: {2}, {T}: a Construct that is as big as the artifacts you control (it counts itself)
            if paid is not None:
                sources = paid
                entry["built"] = True
                before = len(creatures)
                make_tokens([(1, 0, frozenset({"Construct", "Artifact"}), False, 0, frozenset())], turn)
                for body in creatures[before:]:
                    body["cda"] = "artifacts"
        # repeatable activated abilities spend the mana the plays left over; a creature's {T} ability is used only
        # when it is worth more than the creature's attack
        pumped: dict[int, int] = {}  # id(creature) -> power an activated ability added this turn
        uses = []
        for perm in permanents:
            for a in perm["profile"]["activated"]:
                uses.append((effect_value(a) / max(0.5, a["mana"]), perm, a))
        activations = 0
        turned: set[int] = set()    # permanents already tapped for an ability this turn
        for _, perm, a in sorted(uses, key=lambda u: -u[0]):
            if perm not in permanents or (a["polymorph"] and not weak_creatures()):
                continue
            if a.get("raise") and not raisable():
                continue
            if a.get("prepare_all") and len(unprepared()) < 2:
                continue
            if a.get("prepare_one") and not unprepared():
                continue
            if a["counters"] and a["counters"]["proliferate"] == "walker_types" and not proliferations(a["counters"]):
                continue
            body = perm["creature"]
            if (id(perm), id(a)) in spent_abilities:
                continue
            only = a.get("only_target")
            chosen = [c for c in creatures if may_target(c, only, turn)] if only else []
            if only and not chosen:
                continue
            if a.get("rummage") and not spare_to_discard():
                continue
            if a.get("land_sac") and land_to_give_up() is None:
                continue
            if a.get("story_cost") and not perm.get("story"):
                continue
            if a.get("yard_cost") and len(yard_fodder(a["yard_cost"])) < a["yard_cost"][0]:
                continue
            if a.get("min_dead") and sum(1 for c in yard if c.get("creature")) < a["min_dead"]:
                continue
            if a.get("tap_two") and len(untapped_bodies(body, turn)) < 2:
                continue
            if a.get("adapt") and body is not None and body["counters"] > 0:
                continue
            if a.get("put_land") and not any(c["kind"] == "land" for c in table.hand):
                continue
            if a.get("min_lands") and sum(1 for x in table.battlefield if x["land"]) < a["min_lands"]:
                continue
            if a.get("min_toughness") and not any(toughness_of(x) >= a["min_toughness"] for x in creatures):
                continue
            if a.get("self_sac") and body is not None and (effect_value(a) < strike_of(body) or body["ready"] <= turn and may_attack(body)):
                continue  # a creature that can attack is worth more than the ability it would give up
            if a["tap"]:
                if id(perm) in turned or body is not None and (body["ready"] > turn or effect_value(a) < strike_of(body)):
                    continue
                repeats = 1
            else:
                repeats = 1 if a["once"] or a.get("self_sac") else 6
            for _ in range(repeats):
                if activations >= 12:
                    break
                if a.get("raise") and not raisable():
                    break
                if a.get("rummage") and not spare_to_discard():
                    break
                if a.get("land_sac") and land_to_give_up() is None:
                    break
                if a.get("story_cost") and not perm.get("story"):
                    break
                price = a.get("life", 0) or (max(1, len(deck_colors)) if a.get("life_colors") else 0)
                if price and life_paid + price > LIFE_PIPS_BUDGET:
                    break  # the life the deck is willing to spend on its own mana and abilities is used up
                free = unused_for_tapping(perm, sources, turn) if a["tap"] else sources
                if free is None:
                    break  # it was tapped for the mana that has been spent
                if a.get("yard_cost") and len(yard_fodder(a["yard_cost"])) < a["yard_cost"][0] or a.get("tap_two") and len(untapped_bodies(body, turn)) < 2:
                    break
                due = max(0, a["mana"] - discount_for(a["less_per"])) if a.get("less_per") else a["mana"]
                paid = _pay(free, a.get("pips", {}), due) if due else free
                if paid is None:
                    break
                sources = paid
                activations += 1
                if body is not None and (id(perm), "ability_draw") not in used_this_turn and any(p["profile"]["ability_draw"] for p in permanents):
                    watcher = next(p for p in permanents if p["profile"]["ability_draw"])
                    if (id(watcher), "ability_draw") not in used_this_turn:
                        used_this_turn.add((id(watcher), "ability_draw"))
                        table.draw(1)
                lost += price
                life_paid += price
                if a["tap"]:
                    turned.add(id(perm))
                    if body is not None:
                        body["tapped"] = turn
                if a.get("rummage"):
                    discard(1)  # the price comes first
                if a.get("land_sac"):
                    give_up_land(land_to_give_up(), turn)  # the price: a land
                if a.get("story_cost"):
                    perm["story"] -= 1
                if a.get("page_cost"):
                    perm["pages"] = perm.get("pages", 0) + 1
                    if perm["pages"] >= 4 and perm["profile"]["pages"] == "tome" and perm in permanents:
                        permanents.remove(perm)
                        gain_life(4)
                if a.get("yard_cost"):
                    for spent_card in yard_fodder(a["yard_cost"])[:a["yard_cost"][0]]:
                        yard.remove(spent_card)
                if a.get("tap_two"):  # the two that would hit least
                    for helper in sorted(untapped_bodies(body, turn), key=strike_of)[:2]:
                        helper["tapped"] = turn
                if a["pump"]:
                    if body is None or body["ready"] > turn or body.get("tapped") == turn:
                        break
                    amount = artifact_count() + a.get("heartwood", 0) if a["pump"] == "artifacts" else a["pump"]
                    pumped[id(body)] = pumped.get(id(body), 0) + amount * (2 if body["ds"] else 1)
                if only:  # the counters go on one of the creatures it names
                    apply_effects({**a, "counters": {**a["counters"], "target": 0}}, turn, body)
                    add_counters(max(chosen, key=lambda c: (may_attack(c), strike_of(c))), a["counters"]["target"])
                else:
                    apply_effects(a, turn, body)
                    if a.get("burden"):  # a burden counter, then a card for each one the permanent has
                        perm["burden"] = perm.get("burden", 0) + 1
                        table.draw(perm["burden"])
                if a.get("boast"):
                    for raider in hive("raider"):
                        add_counters(raider["creature"], 1)
                if a["once"] == "game":
                    spent_abilities.add((id(perm), id(a)))
                if a.get("self_sac") and perm in permanents:  # the price was the permanent itself
                    kill_permanent(perm, turn)
                    gone = perm["card"]
                    gave_up(turn, token=bool(gone.get("is_token")), land=gone if gone.get("kind") == "land" else None,
                            entry=perm.get("entry"), buried=True)
                    if perm.get("entry") in table.battlefield:
                        table.battlefield.remove(perm["entry"])  # and the mana it made
                    break
        for c in [c for c in yard if (c.get("profile") or {}).get("yard_return")]:  # "{1}{B}: Return this card from your graveyard to the battlefield"
            back = c["profile"]["yard_return"]
            paid = _pay(sources, back["pips"], back["mana"])
            if paid is None or c.get("is_token"):
                continue
            sources = paid
            yard.remove(c)
            if back["to"] == "hand":
                table.hand.append(c)
            else:
                deal_each(resolve(c, turn))
        sources = cast_prepared(turn, sources)
        for c in [c for c in yard if c.get("again") and (c.get("profile") or c.get("draw"))]:
            again = c["again"]
            spare = None
            if again.get("retrace"):  # discard a land: only one the table can do without (a land drop is worth more early)
                spare = next((x for x in table.hand if x["kind"] == "land"), None)
                if spare is None or sum(1 for e in table.battlefield if e["land"]) < 5:
                    continue
                again = {**again, "pips": cost_of(c)[0], "mv": cost_of(c)[1]}
            if len(yard) - 1 < again["exiles"] or (c.get("profile") and wheels(c) and not draw_punishers and len(table.hand) > 3):
                continue
            paid = _pay(sources, again["pips"], again["mv"], types=_types_of(c))
            if paid is None or c not in yard:
                continue
            sources = paid
            if spare is not None:
                table.hand.remove(spare)
                yard.append(spare)
                yard.remove(c)
                yard.append(c)  # it stays in the graveyard for the next retrace
            else:
                yard.remove(c)  # exiled
            for other in [x for x in yard if not x.get("again")][:again["exiles"]]:
                yard.remove(other)
            cast_count += 1
            on_spell_cast(c, turn, paid_here=False)
            if c.get("profile"):
                deal_each(resolve({**c, "is_copy": True}, turn))
            else:
                table.take(c["draw"])
                riders(c, turn)
        for _ in range(min(sum(p["profile"]["extort"] for p in permanents) * spells_this_turn, 20)):
            paid = _pay(sources, {"W": 1}, 1) or _pay(sources, {"B": 1}, 1)
            if paid is None:
                break
            sources = paid
            deal_each(1)
            gain_life(opponents)
        for perm in [p for p in permanents if p["profile"]["fling"] and p["creature"] is not None]:
            size = power_of(perm["creature"]) // (2 if perm["creature"]["ds"] else 1)
            if any(size >= foe["life"] for foe in standing()):
                paid = _pay(sources, {}, perm["profile"]["fling"])
                if paid is not None:
                    sources = paid
                    deal_one(size)
                    give_up_permanent(perm, turn)
        while clues:
            paid = _pay(sources, {}, 2)
            if paid is None:
                break
            sources = paid
            clues -= 1
            gave_up(turn, token=True, clue=True)
            table.draw(1)
        if extra_turns:  # untap and draw: everything can attack, and does so once more below
            table.draw(extra_turns)
            for c in creatures:
                wake(c, turn)
        each_turn_counters("combat", turn)
        if held_emblems:
            emblems_at_combat(turn)
        extra = 0
        if link and link.hasted():  # "All creatures have haste" on the other side of the table
            for c in creatures:
                wake(c, turn)
        asleep = [p["creature"] for p in permanents if p["profile"]["devotion_gate"]
                  and devotion_to(p["profile"]["devotion_gate"][0]) < p["profile"]["devotion_gate"][1]]
        sources = pay_past_defender(turn, sources, asleep, pumped)
        flexible = any(p["profile"]["cast_milled"] for p in permanents)  # hold the mana: attacking may mill something to cast
        if not flexible:
            spent = table.cast_draw_spells(free_mana(sources))  # card draw with the mana the damage plays left over
            sources = sources[spent:]
            table_casts(turn)
        sources = animate_lands(turn, sources)
        sources = artifact_moves(turn, sources)
        sources = hive_moves(turn, sources)
        sources = land_moves(turn, sources)
        sources = yard_moves(turn, sources)
        sources = dragon_moves(turn, sources)
        sources = counter_moves(turn, sources)
        sources = vampire_moves(turn, sources)
        sources = villain_moves(turn, sources)
        sources = gear_moves(turn, sources)
        sources = necron_moves(turn, sources)
        sources = turtle_moves(turn, sources)
        sources = batch_moves(turn, sources)
        sources = second_moves(turn, sources)
        sources = third_moves(turn, sources)
        sources = fourth_moves(turn, sources)
        if hive("living_legend"):  # the first tap each turn is undone
            for c in creatures:
                if c.get("tapped") == turn and c.get("untapped_once") != turn:
                    c["tapped"], c["untapped_once"] = None, turn
        attackers = [c for c in creatures if c["ready"] <= turn and c.get("tapped") != turn and not any(c is x for x in asleep)
                     and may_attack(c)]
        if vehicles and not link:
            attackers = station_up(attackers, turn)
            attackers = crew_vehicles(attackers, turn, asleep)
        if link:
            attackers = link.choose_attackers(attackers)
            for foe in standing():  # Garruk: +5/+5 for attacking its holder
                for c in attackers if foe.get("apex") else []:
                    c["temp"] = c.get("temp", 0) + foe["apex"]
        counter_combat(turn, attackers)
        sources = vampire_attack(turn, attackers, sources)
        sources = hero_attack(turn, attackers, sources)
        sources = villain_attack(turn, attackers, sources)
        sources = gear_attack(turn, attackers, sources)
        sources = necron_attack(turn, attackers, sources)
        sources = turtle_attack(turn, attackers, sources)
        sources = batch_attack(turn, attackers, sources)
        sources = second_attack(turn, attackers, sources)
        sources = third_attack(turn, attackers, sources)
        sources = fourth_attack(turn, attackers, sources)
        if ozolith_bank and attackers and any(p["profile"]["ozolith_move"] for p in permanents):  # the beginning of combat: all of it onto the best attacker
            max(attackers, key=power_of)["counters"] += ozolith_bank
            ozolith_bank = 0
        pump += sum((c["land_of"].get("manland") or {}).get("team", 0) for c in attackers if c.get("land_of"))  # Restless Prairie: the rest get +1/+1
        for perm in permanents:  # {4}{W}: creatures you control get +1/+1 until end of turn, for as long as there is mana
            for sink in perm["profile"]["team_pump"] if attackers else ():
                for _ in range(12):
                    paid = _pay(sources, sink["pips"], sink["mana"])
                    if paid is None:
                        break
                    sources = paid
                    if sink["amount"] == "greatest":  # each payment reads the power the earlier ones made
                        pump += max((power_of(c) for c in creatures), default=0) + pump
                    elif sink.get("types"):  # Lathliss: only the Dragons
                        for c in attackers:
                            if sink["types"] in c["subtypes"]:
                                pumped[id(c)] = pumped.get(id(c), 0) + sink["amount"] * (2 if c["ds"] else 1)
                    elif sink["amount"] == "towns":
                        pump += sum(1 for x in table.battlefield if x["land"] and "town" in x.get("types", ()))
                    else:
                        pump += sink["amount"]
        for _ in hive("wolf_run") if attackers else ():  # all the mana left, on the biggest attacker
            size = len(sources) - 3
            paid = _pay(sources, {"R": 1, "G": 1}, size + 2) if size >= 1 else None
            if paid is not None:
                sources = paid
                pump_ones.append(size)
        for bonus in pump_ones:  # a trick goes on the attacker that hits hardest
            ready_now = [c for c in attackers if any(c is x for x in creatures)]
            if ready_now:
                best = max(ready_now, key=lambda c: power_of(c) + pumped.get(id(c), 0))
                pumped[id(best)] = pumped.get(id(best), 0) + bonus * (2 if best["ds"] else 1)
        if any(p["commander"] and p["creature"] is not None and any(p["creature"] is c for c in attackers) for p in permanents):
            turn_page()
        if hive("two_spells_ds") and sum(1 for c in cast_this_turn if not c.get("creature")) >= 2:  # Lyse
            for perm in hive("two_spells_ds"):
                body = perm["creature"]
                if body is not None and not body["ds"]:
                    body["ds"] = body["lent_ds"] = True
        for kind in [p["profile"]["attack_ds"] for p in permanents if p["profile"]["attack_ds"]]:  # Atarka
            for c in attackers:
                if kind in c["subtypes"] and not c["ds"]:
                    c["ds"] = c["lent_ds"] = True
        for c in attackers:
            c["swung"] = turn  # "whenever ~ attacks, it gets +1/+1 for each ...": counted from here on
        for perm in list(permanents):  # "Whenever you draw a card ...": the cards drawn so far this turn, from when it came in
            if not perm["profile"]["draw_trigger"] or perm not in permanents:
                continue
            came_turn, came_drawn = perm["drew_at"]
            before = max(came_drawn if came_turn == turn else 0, perm.get("drew_done", (0, 0))[1] if perm.get("drew_done", (0, 0))[0] == turn else 0)
            for t in perm["profile"]["draw_trigger"]:
                times = max(0, table.drawn - before) if t["when"] == "each" else int(before < 2 <= table.drawn)
                times *= 1 + len(hive("krang_double"))
                if t.get("needs_other") and not any(t["needs_other"] in c["subtypes"] for c in creatures if c is not perm["creature"]):
                    times = 0
                for _ in range(times):
                    apply_effects(t, turn, perm["creature"])
            perm["drew_done"] = (turn, table.drawn)
        for perm in list(permanents):  # "At the beginning of combat on your turn, if ...": a counter on itself, a card, a pump for one creature
            for t in perm["profile"]["end_if"]:
                if t["when"] == "combat" and perm in permanents and turn_cond_holds(t["cond"], turn, perm):
                    apply_effects(t, turn, perm["creature"])
                    others = [c for c in attackers if any(c is x for x in creatures) and c is not perm["creature"]]
                    if t["boost"] and others:
                        best = max(others, key=lambda c: power_of(c) + pumped.get(id(c), 0))
                        pumped[id(best)] = pumped.get(id(best), 0) + t["boost"] * (2 if best["ds"] else 1)
        for perm in permanents:  # the beginning of combat: "another target creature you control gets +1/+0 until end of turn"
            if perm["creature"] is None and not perm["profile"]["combat_pump"] and not perm["profile"]["combat_counters"]:
                continue
            for rule in perm["profile"]["combat_pump"]:
                chosen = sorted((c for c in attackers if any(c is x for x in creatures) and not (rule["other"] and c is perm["creature"])),
                                key=lambda c: power_of(c) + pumped.get(id(c), 0), reverse=True)[:rule["targets"]]
                for c in chosen:
                    gain = rule["power"] if rule["power"] is not None else (power_of(perm["creature"]) if perm["creature"] else 0)
                    pumped[id(c)] = pumped.get(id(c), 0) + gain * (2 if c["ds"] else 1)
            if perm["profile"]["combat_counters"] and perm["creature"] is not None:
                swift = perm["profile"]["combat_counters"] == "haste"
                others = [c for c in creatures if c is not perm["creature"] and (c["ready"] <= turn or swift)]
                if others:
                    chosen = max(others, key=lambda c: power_of(c) * (2 if c["ready"] > turn else 1))  # a new body also gets to swing
                    add_counters(chosen, power_of(perm["creature"]))
                    if chosen["ready"] > turn and not any(chosen is a for a in attackers):  # "That creature gains haste until end of turn": it swings today
                        chosen["ready"] = turn
                        chosen["swung"] = turn
                        attackers.append(chosen)
        blocked: dict = {}   # id(attacker) -> (damage the blockers soak up, whether the attacker dies); filled once the attack is settled

        def dealt(c: dict) -> int:
            if hits_with_toughness(c):  # a +X/+0 until end of turn does nothing for it
                return strike_of(c)
            thor = sum(1 for p in hive("thor") if p["creature"] is not c) * (2 if c["ds"] else 1)
            raph = 2 if c["counters"] and hive("raph_double") else 1
            return (power_of(c) + pump * (2 if c["ds"] else 1) + pumped.get(id(c), 0) + (thor if power_of(c) > 0 else 0)) * raph * (2 if hive("violence") else 1)

        def swing(c: dict) -> int:
            """One attacker's combat damage: it hits one player, so anything past a full life total is wasted."""
            return min(LIFE, max(0, dealt(c) - blocked.get(id(c), (0, False))[0]))

        def blockers_facing(group: list) -> tuple[int, int, int]:
            """(ground blockers, flyer blockers, size) the attack meets. Attackers aimed at different opponents meet different ones,
            and the attack is spread over as many as it takes to get through their life."""
            if link or not BLOCKS:
                return 0, 0, 0
            ground, fliers, size = _blockers_at(turn)
            ground = max(0, ground - sum(1 for p in hive("wasp") if any(c is p["creature"] for c in group)))  # tapped as the Wasp attacks
            ground = max(0, ground - len(hive("puppet")))  # Puppet Master: one of theirs can't block
            if no_block[0] == turn:  # Summon: Kujata
                ground = max(0, ground - no_block[1])
            ground = max(0, ground - sum(1 for p in hive("foe_sac") if any(c is p["creature"] for c in group)))  # one of theirs is sacrificed
            ground = max(0, ground - sum(1 for item in equipment if item.get("shuriken") and any(item["on"] is c for c in group)))
            foes = max(1, min(len(standing()), 1 + sum(power_of(c) for c in group) // LIFE))
            return ground * foes, fliers * foes, size

        def block_plan(group: list, ground: int, fliers: int, size: int) -> dict:
            """Who blocks whom: the biggest attackers first, each by a plain creature of `size`. {id: (soaked, attacker dies)}"""
            plan: dict = {}
            for c in sorted(group, key=dealt, reverse=True):
                words = keywords_of(c)
                if "unblockable" in words or ("skulk" in words and size > power_of(c)):
                    continue
                need = 2 if "menace" in words else 1
                flying = "flying" in words
                if not flying and ground >= need:
                    ground -= need
                elif fliers >= need and (flying or ground < need):
                    fliers -= need
                else:
                    continue
                hit = dealt(c)
                strike = hit // 2 if c["ds"] else hit
                first = "first strike" in words or "double strike" in words
                blocker = max(0, size - ("blockshrink" in words))  # Extraction Integrant: -1/-1 as it blocks
                dies = (blocker * need >= toughness_of(c) and "indestructible" not in words
                        and not (first and strike >= blocker * need))
                if "trample" in words:
                    soaked = min(hit, 1 * need if "deathtouch" in words else blocker * need)
                else:
                    soaked = hit
                plan[id(c)] = (soaked, dies)
            return plan

        def can_regenerate(c: dict) -> bool:
            """Whether there is mana left to regenerate this creature if a block would kill it."""
            mine = next((p for p in permanents if p["creature"] is c), None)
            regen = mine["profile"]["regenerate"] if mine else None
            return bool(regen) and _pay(sources, regen["pips"], regen["mana"]) is not None

        def hold_back(group: list) -> list:
            """Creatures that would only die to a block stay home, unless this is the lethal swing, or every attacker pings
            and the one that dies is a token or small."""
            ground, fliers, size = blockers_facing(group)
            if not ground and not fliers:
                return group
            for _ in range(5):
                plan = block_plan(group, ground, fliers, size)
                through = sum(min(LIFE, max(0, dealt(c) - plan.get(id(c), (0, False))[0])) for c in group)
                if standing() and through >= min(f["life"] for f in standing()):
                    break
                pings = bool(attack_pings)
                stay = [c for c in group if plan.get(id(c), (0, False))[1]
                        and not (pings and (c["token"] or power_of(c) <= 2)) and not can_regenerate(c)]
                if not stay:
                    break
                group = [c for c in group if not any(c is x for x in stay)]
            return group

        if attackers and BLOCKS and not link:
            attackers = hold_back(attackers)
        for c in attackers:
            mine = next((p for p in permanents if p["creature"] is c), None)
            if mine and mine["profile"]["attack_counter"]:
                add_counters(c, mine["profile"]["attack_counter"])
            if c.get("stays"):  # it doesn't untap on its own: tapped again until it is paid for
                c["floor"] = c["ready"] = turn + 99
        attack_damage = 0

        if attackers:
            if len(attackers) == 1:  # exalted
                attackers[0]["temp"] = attackers[0].get("temp", 0) + sum(1 for p in permanents if "exalted" in p["profile"]["keywords"]) + sum(
                    sum(1 for c in creatures if "Vampire" in c["subtypes"] and c is not p["creature"]) for p in hive("vamp_exalted"))
            declared = list(attackers)  # a token put into combat never "attacked", so attack triggers don't see it
            for perm in list(permanents):  # mobilize: warriors that come in attacking and are gone after combat
                if perm["profile"]["mobilize"] and any(perm["creature"] is c for c in attackers):
                    for _ in range(perm["profile"]["mobilize"]):
                        attackers = attackers + [new_creature(1, {"Warrior"}, False, turn, decayed=True)]
            for perm in list(permanents):  # the attack triggers of whatever is attacking
                if perm["creature"] is not None and any(perm["creature"] is c for c in attackers):
                    for trigger in perm["profile"]["on_attack"] * (1 + extra_triggers("attack") + staffed(perm["creature"])):
                        if trigger.get("needs") and not attack_met(trigger["needs"], perm["creature"], attackers):
                            continue
                        if trigger["cost"]:
                            paid = _pay(sources, {}, trigger["cost"])
                            if paid is None:
                                continue
                            sources = paid
                        if trigger.get("x_draw"):
                            spare = len(sources) - trigger["x_draw"]
                            paid = _pay(sources, {}, len(sources)) if spare > 0 else None
                            if paid is not None:
                                sources = paid
                                table.draw(spare)
                        if trigger.get("passing"):  # in attacking, gone after combat
                            doubled = 2 ** sum(1 for p in permanents if p["profile"]["token_boost"])
                            for count, power, types, _decayed, tough, kw in trigger["tokens"]:
                                for _ in range(min(count * doubled, 12)):
                                    attackers = attackers + [new_creature(power, set(types), "double strike" in kw, turn,
                                                                          decayed=True, tough=tough, kw=kw)]
                            apply_effects({**trigger, "tokens": []}, turn, perm["creature"])
                        else:
                            apply_effects(trigger, turn, perm["creature"])
            for item in equipment:  # "whenever equipped creature attacks": the bearer's gear
                if item.get("swings") and item["on"] is not None and any(item["on"] is c for c in declared):
                    for trigger in item["swings"] * (1 + extra_triggers("attack")):
                        if trigger.get("alone") and sum(1 for c in declared if any(c is x for x in creatures)) != 1:
                            continue
                        apply_effects(trigger, turn, item["on"])
            for perm in list(permanents):  # "Whenever you attack, ...": once for the attack, whichever creature goes
                for trigger in perm["profile"]["you_attack"] * (1 + extra_triggers("attack")):
                    if trigger.get("alone"):
                        lone = [c for c in attackers if any(c is x for x in creatures)]
                        if len(attackers) == 1 and lone:
                            c = lone[0]
                            extra = trigger["alone_pump"] + (0 if c["ds"] or not trigger["double"] else power_of(c) + pumped.get(id(c), 0))
                            pumped[id(c)] = pumped.get(id(c), 0) + extra * (2 if c["ds"] else 1)
                        continue
                    if "team" not in trigger:  # a plain effect (The Chief Warg's card, a counter trade), not a pump
                        apply_effects(trigger, turn, perm["creature"])
                        continue
                    pump += trigger["team"]
                    if trigger["one"] or trigger["one_x"]:
                        bigger = [c for c in attackers if any(c is x for x in creatures)]
                        if bigger:
                            best = max(bigger, key=lambda c: power_of(c) + pumped.get(id(c), 0))
                            pumped[id(best)] = pumped.get(id(best), 0) + (len(attackers) if trigger["one_x"] else trigger["one"]) * (2 if best["ds"] else 1)
                    apply_effects(trigger["effects"], turn, perm["creature"])
            for perm in list(permanents):
                body = perm["creature"]
                sacrifice = perm["profile"]["attack_sacrifice"]
                if sacrifice and perm in permanents and any(body is c for c in attackers):
                    offer_sacrifice(perm, sacrifice["many"], turn)
                tribe = perm["profile"]["tribe_mill_cast"]
                if tribe and perm in permanents:
                    swinging = sum(1 for c in attackers if tribe in c["subtypes"])
                    for _ in range(1 + extra_triggers("attack") if swinging else 0):
                        seen = table.library[:swinging]
                        mill(swinging)
                        spells = [c for c in seen if c.get("kind") != "land" and any(c is y for y in yard)]
                        if spells:  # the best of your own; what the opponents milled isn't known
                            best = max(spells, key=lambda c: (bool(c.get("profile")), c.get("mv", 0)))
                            yard.remove(best)
                            free_cast(best, turn)
            attackers = [c for c in attackers if any(c is x for x in creatures)]  # some may have been sacrificed
            if tempted >= 2 and attackers:  # the ring-bearer attacks: draw, then discard
                table.draw(1)
                discard(1)
            if BLOCKS and not link:
                blocked.update(block_plan(attackers, *blockers_facing(attackers)))
                sources = ninja_in(turn, attackers, blocked, sources)
                stopped = [c for c in attackers if id(c) in blocked and "Hero" in c["subtypes"]]
                if stopped and hive("she_hulk"):
                    for c in stopped:
                        add_counters(c, len(hive("she_hulk")) * (2 if "menace" in keywords_of(c) else 1))
                    blocked.clear()
                    blocked.update(block_plan(attackers, *blockers_facing(attackers)))
            attack_damage = 0 if link else sum(swing(c) for c in attackers if "infect" not in keywords_of(c))
            for _ in range(1 + extra_triggers("attack") if cheat else 0):
                options = [c for c in table.hand if c.get("profile") and c["profile"]["creature"]
                           and ({t.lower() for t in c["profile"]["subtypes"]} & cheat)]
                if not options:
                    break
                best = max(options, key=lambda c: c["profile"]["power"])
                table.hand.remove(best)
                card = {**best, "profile": {**best["profile"], "haste": True}}
                entering = new_creature(best["profile"]["power"], best["profile"]["subtypes"], best["profile"]["double_strike"], turn, token=False,
                                        tough=best["profile"]["toughness"], kw=best["profile"]["keywords"])
                if link:
                    attackers = attackers + [entering]
                else:
                    attack_damage += 0 if "infect" in keywords_of(entering) else swing(entering)
                deal_each(resolve({**card, "profile": {**card["profile"], "creature": False}}, turn, creature=entering))
            through = through_cmd = 0
            if link:  # blocks, deaths on both sides, lifelink
                through, through_cmd = link.combat(attackers, swing)
                attackers = [c for c in attackers if any(c is x for x in creatures)]
                attack_damage = through
            declared = [c for c in declared if any(c is x for x in attackers)]
            attack_damage += sum(hit(*p) for p in attack_pings) * len(declared) * (1 + extra_triggers("attack"))
            sources, aimed = attack_extras(declared, sources)
            attack_damage += aimed
            extra = extra_combat_once + extra_turns
            granted = 0     # extra combats from permanents' own triggers, at most two a turn
            solo = {}       # id(creature) -> combats only it gets (it untaps only itself, or Genji Glove's wearer)
            for perm in permanents:
                ec = perm["profile"]["extra_combat"]
                if not ec or ec["when"] not in ("attack", "self") or not attackers:
                    continue
                body = perm["creature"]
                if ec["when"] == "self" and not any(body is c for c in attackers):
                    continue
                if ec["cost"]:
                    paid = _pay(sources, {}, ec["cost"])
                    if paid is None:
                        continue
                    sources = paid
                if ec["solo"]:
                    if not link:
                        solo[id(body)] = solo.get(id(body), 0) + ec["count"]
                elif granted < 2:
                    granted += ec["count"]
            extra += granted
            if hive("moraug_combat"):  # a combat for each land that came in, everything untapped for it
                extra += min(lands_in[0], 3)
            for cost in extra_combat_costs:  # Aggravated Assault style: pay again and again
                while extra < 3 + extra_combat_once + extra_turns + granted:
                    paid = _pay(sources, {}, cost)
                    if paid is None:
                        break
                    sources = paid
                    extra += 1
            for item in equipment:
                wearer = item["on"]
                if item.get("combat") and any(wearer is c for c in attackers):
                    if item["combat"] == "all":
                        extra += 1
                    elif not link:
                        solo[id(wearer)] = solo.get(id(wearer), 0) + 1
            for _ in emblem_rules("extra_solo") if attackers and not link else []:  # Zariel
                best = max(attackers, key=swing)
                solo[id(best)] = solo.get(id(best), 0) + 1
            if hive("wereworm") and sum(power_of(c) for c in attackers) >= 12:
                extra += 1
            if hive("fomo") and delirious() and any(p["creature"] is not None and any(p["creature"] is a for a in attackers) for p in hive("fomo")):
                extra += 1
            for perm in hive("anzrag_block"):
                body = perm["creature"]
                if not any(c is body for c in attackers) or not BLOCKS or not any(_blockers_at(turn)[:2]):
                    continue
                if id(body) in blocked:
                    extra += 1
                elif hive("anzrag_lure") and (paid := _pay(sources, {"R": 2, "G": 2}, 7)) is not None:
                    sources, extra = paid, extra + 1
            if hive("tifa") and any(power_of(c) >= 7 and swing(c) > 0 for c in attackers):
                extra += 1
            attack_damage *= 1 + min(extra, 4)
            attack_damage += sum(swing(c) * solo.get(id(c), 0) for c in attackers if "infect" not in keywords_of(c))
            for _ in hive("moraug_grow"):  # +1/+0 for each time it has attacked: 1 in the first combat, 2 in the second, ...
                if not link:
                    n = 1 + min(extra, 4)
                    attack_damage += sum((2 if c["ds"] else 1) * n * (n + 1) // 2 for c in attackers if "infect" not in keywords_of(c))
        else:
            solo = {}

        def times(c: dict) -> int:
            return 1 + min(extra, 4) + solo.get(id(c), 0)

        extra_turns = 0
        extra_combat_once = 0
        if not link:  # poison from what got through (the referee counts it in a duel)
            for c in attackers:
                words = keywords_of(c)
                if c.get("cmd"):
                    continue  # counted with its commander damage below, against the same opponent
                if "infect" in words:
                    add_poison(min(swing(c), POISON_KILL) * times(c), False)
                elif "toxic" in words:
                    perm = next((p for p in permanents if p["creature"] is c), None)
                    add_poison((perm["profile"]["toxic"] if perm else 1) * times(c), False)
        def team_matches(rule: dict, c: dict) -> bool:
            return (any(c is x for x in creatures) and (not rule["types"] or bool(rule["types"] & c["subtypes"])) and (not rule["nontoken"] or not c.get("token"))
                    and (not rule["kw"] or rule["kw"] in keywords_of(c)))

        def team_fire(when: str, who: list) -> None:
            for perm in [p for p in permanents if p["profile"]["team_hits"]]:
                for rule in perm["profile"]["team_hits"]:
                    if rule["when"] == when:
                        matching = [c for c in who if team_matches(rule, c)]
                        if rule.get("draw_damage"):
                            table.draw(min(10, sum(swing(c) for c in matching)))
                            continue
                        if rule.get("counter_self"):
                            for c in matching:
                                add_counters(c, rule["counter_self"])
                            continue
                        for _ in range(len(matching) if rule["per_creature"] else min(1, len(matching))):
                            apply_effects(rule, turn, perm["creature"])

        team_fire("attack", attackers)
        connected = bool(attackers) and (not link or through > 0) and (link or not blocked or any(swing(c) > 0 for c in attackers))
        if connected:  # combat damage dealt: without a duel nothing blocks
            team_fire("hit", [c for c in attackers if link or swing(c) > 0])
            if any("Army" in c["subtypes"] for c in attackers):
                for perm in [p for p in permanents if p["profile"]["army_tempts"]]:
                    tempt(turn)
            if tempted >= 4:
                deal_each(RING_LIFE)
            treasures(turn, sum(p["profile"]["connect_treasure"] for p in permanents
                                if p["creature"] is None or any(p["creature"] is c for c in attackers)))
            for perm in [p for p in permanents if p["profile"]["hit_draw"] and p["creature"] is not None
                         and any(p["creature"] is c for c in attackers) and (link or swing(p["creature"]) > 0)]:
                drawn, tossed = perm["profile"]["hit_draw"]
                table.draw(drawn)
                if tossed:
                    discard(tossed)
            for item in equipment:  # "whenever equipped creature deals combat damage to a player": the Swords
                bearer = item["on"]
                if item.get("hits") and bearer is not None and any(bearer is c for c in attackers) and any(bearer is c for c in creatures) and (link or swing(bearer) > 0):
                    for trigger in item["hits"] * times(bearer):
                        apply_effects(trigger, turn, bearer)
            for perm in [p for p in permanents if p["profile"]["team_hit_draw"]]:
                rule = perm["profile"]["team_hit_draw"]
                hitters = [c for c in attackers if any(c is x for x in creatures) and (link or swing(c) > 0) and (not rule["counters"] or c["counters"] > 0)]
                table.draw(len(hitters) if rule["each"] else min(1, len(hitters)))
            for perm in [p for p in permanents if p["profile"]["hit_effects"] and p["creature"] is not None
                         and any(p["creature"] is c for c in attackers) and (link or swing(p["creature"]) > 0)]:
                for trigger in perm["profile"]["hit_effects"] * times(perm["creature"]):
                    apply_effects(trigger, turn, perm["creature"])
            for perm in [p for p in permanents if p["profile"]["connect_draw"]]:
                table.draw(perm["profile"]["connect_draw"])
                if perm["creature"] is not None:
                    remove_creature(perm["creature"], turn, exiled=True)  # leaves without dying
                    table.library.insert(rng.randrange(len(table.library) + 1), perm["card"])
            if held_emblems and attack_damage > 0:
                for colors in emblem_rules("connect_fetch"):
                    fetch_into_play("creature", turn, colors)
                for _ in range(min(len(attackers), len(standing())) if emblem_rules("connect_kills") else 0):
                    if standing():
                        deal_one(standing()[-1]["life"])  # Vraska: whoever it connects with loses
                for least in emblem_rules("connect_up_to"):  # Lolth, for the one player attacked
                    deal_one(max(0, least - attack_damage))
        for c in [] if link else attackers:
            if "lifelink" in keywords_of(c) or c.get("vaulted") == turn:  # printed, or granted by anything else
                gain_life(dealt(c) * times(c))
        for c in [] if link else [c for c in attackers if c.get("bat_card") and not blocked.get(id(c))]:  # the Bat gives its card back
            card = c.pop("bat_card")
            remove_creature(c, turn, exiled=True)
            deal_each(resolve(card, turn))
        if not link:
            for c in [c for c in attackers if any(c is x for x in creatures) and swing(c) > 0]:
                hero_hits(turn, c, swing(c) * times(c))
            for p in hive("gloom"):
                if p["creature"] is not None and id(p["creature"]) in blocked:
                    deal_one(2)
                    gain_life(2)
            for p in hive("hercules"):
                body = p["creature"]
                if body is not None and id(body) in blocked and not blocked[id(body)][1]:
                    add_counters(body, blockers_facing(attackers)[2] * (2 if "menace" in keywords_of(body) else 1))
            sources = shield_blocked(turn, attackers, blocked, sources)
        for c in [c for c in attackers if blocked.get(id(c), (0, False))[1]]:  # what a block killed
            mine = next((p for p in permanents if p["creature"] is c), None)
            regen = mine["profile"]["regenerate"] if mine else None
            if regen and (paid := _pay(sources, regen["pips"], regen["mana"])) is not None:  # {1}{B}: Regenerate: it lives, tapped
                sources = paid
                continue
            remove_creature(c, turn)
            table.battlefield[:] = [x for x in table.battlefield if x is not c.get("land_of")]  # the land goes with it
        for c in [c for c in attackers if c["decayed"]]:  # sacrificed at end of combat
            give_up(c, turn)
        for perm in list(permanents):  # "at the beginning of your end step, you may sacrifice a Zombie. If you do, draw"
            offer = perm["profile"]["sacrifice"]
            if not offer or perm not in permanents:
                continue
            kind = offer["type"].capitalize()
            spare = [c for c in creatures if (offer["type"] == "creature" or kind in c["subtypes"]) and not c.get("cmd")
                     and c is not perm["creature"] and (c["token"] or power_of(c) <= 2)]
            # worth losing an attacker only when deaths pay off or the hand is running out
            if spare and (len(table.hand) <= 2 or any(d["each"] or d["one"] for _, d in own_watchers())):
                give_up(min(spare, key=lambda c: (not c["token"], c["decayed"], power_of(c))), turn)
                apply_effects(offer, turn)
        if any(p["profile"]["cast_milled"] for p in permanents):  # Coram: a land and a spell from what was milled this turn
            fresh = [c for c in milled if any(c is x for x in yard)]
            land = next((c for c in fresh if c.get("kind") == "land"), None)
            if land is not None and not entered:
                tapped = table.enters_tapped(land, turn)
                land_from_yard(land, turn, tapped)
                if not tapped:
                    sources = sources + [source_of(land)]
                    turn_pool.append(sources[-1])
            for c in sorted((c for c in fresh if c.get("profile")), key=lambda c: -castable_value(c)):
                paid = pay_for(c, sources)
                if paid is None or (c["profile"]["aura"] and not creatures):
                    continue
                sources = paid
                yard.remove(c)
                cast_count += 1
                on_spell_cast(c, turn)
                deal_each(resolve(c, turn))
                break
        if flexible:
            sources = sources[table.cast_draw_spells(free_mana(sources)):]
            table_casts(turn)
        table.land_drops = drops_allowed()
        for land in table.play_extra(turn):  # Exploration came down this turn, or an "additional land" spell was cast
            land_arrived(land, turn)
            land_entered(turn)
        each_turn_drain = sum(hit(*d) for d in each_turn_drains)
        damage += attack_damage + each_turn_drain
        table_damage += attack_damage + each_turn_drain * opponents  # attackers hit one opponent at a time
        combat_life += attack_damage
        for foe in standing():
            foe["life"] -= each_turn_drain
        bled(attack_damage + each_turn_drain * opponents)
        by_commander = 0  # life the commander's hits took
        for c in [] if link else [c for c in attackers if c.get("cmd")]:
            words, hit_for = keywords_of(c), swing(c)
            perm = next((p for p in permanents if p["creature"] is c), None)
            toxic = (perm["profile"]["toxic"] if perm else 1) if "toxic" in words else 0
            for _ in range(times(c)):  # one combat, one opponent: nothing carries over to the next
                venom = min(hit_for, POISON_KILL) if "infect" in words else toxic
                poison += venom
                table_poison += venom
                if standing():
                    foe = standing()[0]
                    foe["cmd"] -= hit_for
                    foe["poison"] -= venom
                    if "infect" not in words:
                        foe["life"] -= hit_for
                if "infect" not in words:
                    by_commander += hit_for
        spread("life", max(0, attack_damage - by_commander), reversed(standing()))
        if attackers and not link:
            for foe in standing():  # Garruk: each attacker is bigger against its holder
                drain_foe(foe, foe.get("apex", 0) * sum(times(c) for c in attackers))
        sources = after_combat(turn, sources)
        sources = pay_owed(turn, sources)
        sources = use_outlets(turn, sources)
        red_pool[0] = min(sum(1 for x in sources if "R" in x), 20) if hive("red_bank") else 0
        fresh_red[0] = 0  # mana added during combat or later empties with the turn
        if any(p["profile"]["draw_on_loss"] for p in permanents):
            table.draw(min(table_damage - theirs_at_start, 20))
        if gained >= 2:
            become_prepared("life")
        if deaths_turn >= 2:
            become_prepared("deaths")
        if deaths_turn >= 3:
            become_prepared("deaths3")
        temple = next((s for s in table.battlefield if s.get("temple")), None)
        if temple and red_noncombat >= temple["needs"]:
            paid = _pay(sources, {"R": 2}, 4)  # {2}{R}, and the land itself taps
            if paid is not None:  # Ojer turns back over
                sources = paid
                table.battlefield.remove(temple)
                deal_each(resolve(temple["temple"], turn))
        each_turn_counters("end", turn)
        for perm in [p for p in permanents if p["profile"]["sac_ten"]]:  # Bolas's Citadel: when it finishes every opponent off
            fodder = junk_artifacts + sum(1 for c in creatures if not c.get("cmd") and not c.get("land_of")) + sum(
                1 for q in permanents if q is not perm and q["creature"] is None and not q.get("emblem") and not q["card"].get("kind") == "land")
            if standing() and fodder >= perm["profile"]["sac_ten_cost"] and all(f["life"] <= perm["profile"]["sac_ten"] for f in standing()):
                deal_each(perm["profile"]["sac_ten"])
                break
        if held_emblems:
            emblems_at_end(turn, attackers, sources)
        if monarch:
            table.draw(1)
        if any(p["profile"]["life_draw"] for p in permanents):  # Necropotence: four cards for four life while the life lasts (thirty over a game), then one a turn like a draw step
            pay = 4 if necro_life < NECRO_LIFE else 1
            necro_life += pay
            lost += pay
            table.draw(pay)
        for perm in [p for p in permanents if p["profile"]["braids"]]:  # Braids: a Food, a token or a spare land for a card and life lost by each opponent
            spare_land = next((e for e in table.battlefield if e["land"] and not e.get("manland") and not e.get("saga")), None) if sum(1 for e in table.battlefield if e["land"]) > 8 else None
            if junk_artifacts > 0:
                junk_artifacts -= 1
                gave_up(turn, token=True)
            elif weak_creatures() and weak_creatures()[0]["token"] and power_of(weak_creatures()[0]) <= 1:
                give_up(weak_creatures()[0], turn)
            elif spare_land is not None:
                give_up_land(spare_land, turn)
            else:
                continue
            deal_each(perm["profile"]["braids"])
            table.draw(1)
        for perm in [p for p in permanents if p["profile"]["end_double"]]:  # Archfiend of Despair: what they lost this turn, lost again
            deal_each(damage - damage_before[0])
        for perm in [p for p in permanents if p["profile"]["drawn_army"]]:  # Elenda and Azor: 4 life for a Vampire for each card drawn this turn
            if table.drawn >= 2 and life_paid + 4 <= LIFE_PIPS_BUDGET:
                life_paid += 4
                lost += 4
                make_tokens([(table.drawn, 1, frozenset({"Vampire", "Knight"}), False, 1, frozenset({"lifelink"}))], turn)
        for perm in [p for p in permanents if p["profile"]["end_step_life"]]:  # Betor
            others = [c for c in creatures if c is not perm["creature"]]
            if gained and others:
                add_counters(max(others, key=power_of), gained)
            options = [c for c in yard if c.get("creature") and c.get("profile") and 0 < lost and c.get("mv", 0) <= lost]
            if options:
                card = max(options, key=castable_value)
                yard.remove(card)
                deal_each(resolve(card, turn))
        for perm in list(permanents):  # "at the beginning of your end step, if you gained life this turn, ..."
            for t in perm["profile"]["end_if"]:
                if t["when"] == "end" and turn_cond_holds(t["cond"], turn, perm):
                    apply_effects(t, turn, perm["creature"])
        for perm in [p for p in permanents if p["profile"]["fleeting"]]:
            goes_home = perm["profile"]["fleeting"] == "returns"
            kill_permanent(perm, turn, exiled=goes_home)
            if goes_home and not perm["commander"]:
                home = perm["card"].get("base") or perm["card"]
                if perm["card"].get("variant") == "warp":
                    warped_once.add(id(home))  # cast from exile later, for its full price
                table.hand.append(home)
        return_returning(turn)
        sources = end_of_turn_hand(sources)
        lost += pain_paid(turn_pool, sources, cast_this_turn)
        spent_before = table.treasures_spent
        table.settle(turn, mana_at_start - len(sources), len(extra_mana))
        if table.treasures_spent > spent_before:  # Mirkwood Bats: a Treasure given up is a token sacrificed
            for perm in list(permanents):
                if perm["profile"]["token_drain"]:
                    deal_each(perm["profile"]["token_drain"] * (table.treasures_spent - spent_before))
        if attackers:
            cmd_damage += through_cmd * (1 + min(extra, 4)) if link else sum(swing(c) * times(c) for c in attackers if c.get("cmd"))
        if link:
            last_sources[:] = sources
            if link.beaten():  # their one opponent is dead
                kill_turn = table_turn = turn
        else:
            if kill_turn is None and (damage >= LIFE or cmd_damage >= COMMANDER_DAMAGE or poison >= POISON_KILL):
                kill_turn = turn
            if table_turn is None and not standing():
                table_turn = turn
        if table_turn:
            break
        if removals_left and commander_cast == turn:
            cmd_perm = next((p for p in permanents if p["commander"]), None)
            if cmd_perm:
                kill_permanent(cmd_perm, turn)
                removals_left -= 1
        if link:
            yield
    how = None  # what finished the table: a combo, poison, commander damage, attacking, or other damage and life loss
    if table_turn and not link:
        dead = [f for f in pod if f["life"] <= 0 or f["cmd"] <= 0 or f["poison"] <= 0]
        causes = Counter("poison" if f["poison"] <= 0 else "commander" if f["cmd"] <= 0 else "life" for f in dead)
        how = ("combo" if combo_whole[0] else "combo_one") if combo_won else (causes.most_common(1)[0][0] if causes else None)
        if how == "life":
            how = "combat" if combat_life * 2 >= table_damage else "drain"
    board = None
    if TRACE:
        board = {"creatures": sorted((power_of(c), len(c["subtypes"]), bool(c["token"])) for c in creatures), "yard": sorted(c["name"] for c in yard),
                 "permanents": sorted((p["card"]["name"], (p["creature"] or {}).get("counters", 0)) for p in permanents),
                 "loyalty": sorted(pw_loyalty.values()), "hand": len(table.hand), "lands": len(table.battlefield),
                 "life": life_banked + gained - lost, "history": history}
    return {"kill_turn": kill_turn, "table_turn": table_turn, "commander_turn": commander_cast, "cast": cast_count, "board": board,
            "damage": damage, "combo_kill": combo_fired and kill_turn is not None, "how": how,
            "combo": combo_used[0] if how in ("combo", "combo_one") else None,
            "combo_used": combo_used[0], "combo_whole": combo_whole[0], "kill_turn_first": kill_turn}


_OWN_LIFE_RE = re.compile(r"your life total is|you have the lowest life", re.I)
_ONE_FOE_RE = re.compile(r"target (?:opponent|player)|one opponent|one player")


def _transform_cost(names: list[str], gameplay: dict) -> int | None:
    """Mana to turn each of these cards to its other face with its own activated ability; None when one has no such price."""
    total = 0
    for name in names:
        text = (gameplay.get(normalize_name(name)) or {}).get("oracle_text") or ""
        cost = re.search(r"^((?:\{[0-9WUBRGC/]+\})+)(?:, \{T\})?: [^\n]*\b[Tt]ransform\b", text, re.M)
        if not cost:
            return None
        total += sum(int(x) if x.isdigit() else 1 for x in re.findall(r"\{([^}]+)\}", cost.group(1)))
    return total


def _combos_for(combos_included: list[dict] | None) -> list[dict]:
    """The deck's already-assembled combos that kill (infinite damage or life loss, an outright win, infinite combat), as
    {"pieces": [normalized names], "one": it takes out a single opponent rather than the table, "equip": mana to put its
    Equipment on}. Whole-table ones first, then fewest pieces. Combos that need your own life to be low are left out."""
    out = []
    gameplay = gameplay_data_in_index() if combos_included else {}
    for combo in combos_included or []:
        wins = [f for f in (str(p).lower() for p in combo.get("produces") or []) if any(w in f for w in _WIN_FEATURES)]
        if not wins or not combo.get("uses") or _OWN_LIFE_RE.search(combo.get("notes") or ""):
            continue
        pieces = [normalize_name(n) for n in combo["uses"]]
        flip = _transform_cost(combo.get("back_faces") or [], gameplay)
        if flip is None:
            continue    # a piece has to be on its other side and there is no price we can pay to turn it over
        equip = flip
        for piece in pieces:
            info = gameplay.get(piece) or {}
            if "Equipment" in (info.get("type_line") or ""):
                cost = re.search(r"^equip ((?:\{[^}]+\})+)", (info.get("oracle_text") or "").lower(), re.M)
                if cost:
                    equip += sum(int(x) if x.isdigit() else 1 for x in re.findall(r"\{([^}]+)\}", cost.group(1)))
        # "near-infinite" is as much as one draw of half a library: next to "target opponent loses", it is that opponent only
        aimed = any(_ONE_FOE_RE.search(f) for f in wins)
        one = all(_ONE_FOE_RE.search(f) or (aimed and f.startswith("near-infinite")) for f in wins)
        out.append({"pieces": pieces, "equip": equip, "one": one})
    return sorted(out, key=lambda c: (c["one"], len(c["pieces"])))


_PROTECT_RE = re.compile(r"(?:gain|gains|get|gets|has|have)[^.]*(?:indestructible|hexproof|protection from|shroud)|phases? out|\bregenerate\b")
_REANIMATE_RE = re.compile(r"(?:return|put) (?:target |up to \w+ target |all |each )?(?:other )?creature cards? [^.]*from (?:your|a|any|all) graveyards?[^.]*(?:to|onto) the battlefield"
                           r"|choose two target creature cards in your graveyard\. sacrifice a creature\. if you do, return the chosen cards to the battlefield"  # Victimize
                           r"|return enchanted creature card to the battlefield under your control"  # Animate Dead
                           r"|for each player, choose (?:up to one target |a )creature(?: or planeswalker)? card in that player's graveyard\. put those cards onto the battlefield under your control"  # Afterlife from the Loam, Breach the Multiverse
                           r"|each player exiles all creature cards from their graveyard, then sacrifices all creatures they control, then puts all cards they exiled this way onto the battlefield")  # Living Death


def _back_profile(entry: CardEntry, info: dict, stats: dict) -> dict | None:
    """The other face of a two-faced card, read like any card (None when Scryfall couldn't be asked)."""
    back = (stats.get(normalize_name(entry.name)) or {}).get("b")
    if not back or not back.get("x"):
        return None
    face = SimpleNamespace(name=back["n"], type_line=back["tl"], cmc=entry.cmc, mana_cost=entry.mana_cost or info.get("mana_cost"))
    return _profile(face, {"oracle_text": back["x"]}, {normalize_name(back["n"]): {"p": back.get("p")}})


def _ritual_of(type_line: str, text: str) -> dict | None:
    """{"makes": [one set of colors per mana], "sacrifice": needs a creature} for an instant or sorcery that adds mana
    (Dark Ritual, Jeska's Will, a charm with a mana mode); None otherwise. Mana with strings on what it may be spent on
    isn't counted."""
    if not ("Instant" in type_line or "Sorcery" in type_line) or "spend this mana only" in text.lower():
        return None
    for line in re.sub(r"\([^)]*\)", "", text).lower().split("\n"):
        plain = _RITUAL_RE.match(line.strip())
        hand = _HAND_RITUAL_RE.match(line.strip())
        untap = re.search(r"\buntap up to (one|two|three|four|five) lands\b", line)
        if untap and not plain and not hand:  # Frantic Search: the lands that paid for it come back, as much mana as it cost to untap
            return {"makes": [set() for _ in range(_NUMBER_WORD_N[untap.group(1)])], "sacrifice": False}
        if not plain and not hand:
            continue
        makes = ([set("WUBRG") & {sym.upper()} for sym in re.findall(r"\{([wubrgc])\}", plain.group(1))] if plain
                 else [{hand.group(1).upper()} for _ in range(RITUAL_OPPONENT_HAND)])
        return {"makes": makes, "sacrifice": "as an additional cost to cast this spell, sacrifice a creature" in text.lower()}
    return None


def _prepared_spell(entry: CardEntry, stats: dict, punishes: bool) -> dict | None:
    """The spell a prepare creature lets you cast a copy of, or None when it does nothing the clock follows."""
    face = (stats.get(normalize_name(entry.name)) or {}).get("b")
    if not face or not face.get("x") or not face.get("m"):
        return None
    text = re.sub(r"\([^)]*\)", "", face["x"]).lower()
    cost = face["m"]
    mv = sum(int(x) if x.isdigit() else 1 for x in re.findall(r"\{([^}]+)\}", cost))
    pips = _color_pips(cost)
    side = SimpleNamespace(name=face["n"], type_line=face["tl"], cmc=mv, mana_cost=cost)
    profile = _profile(side, {"oracle_text": face["x"]}, stats)
    wheel = 7 if "discard their hand and draw seven cards" in text else 0
    if wheel and profile and not punishes:
        profile = _without_group_draw(profile)
    drawn = _THEY_DRAW_RE.search(text)
    spell = {"name": face["n"], "type_line": face["tl"], "mv": mv, "pips": {col: max(1, int(-(-n // 1))) for col, n in pips.items()},
             "devo": pips, "creature": False, "permanent": False, "kind": "spell", "profile": profile, "is_copy": True,
             "cards": 0 if wheel else _num(drawn.group(1)) if drawn else 1 if "search your library for a card" in text else 0,
             "ramp": bool(re.search(r"search your library for [^.]*land card[^.]*onto the battlefield", text)),
             "regrow": "return target creature card from your graveyard to your hand" in text, "wheel": wheel,
             "ritual": _ritual_of(face["tl"], face["x"])}
    return spell if profile or spell["cards"] or spell["ramp"] or spell["regrow"] or wheel or spell["ritual"] else None


def _only_to_graveyard(text: str) -> bool:
    """Entomb and Buried Alive search, but nothing reaches your hand, library top or the battlefield."""
    return ("into your graveyard" in text or "put them into your graveyard" in text) and not re.search(
        r"into your hand|on top|onto the battlefield", text)


def _toll_of(text: str) -> dict | None:
    """What casting costs on top of the mana cost: {"sacrifice": True} for a creature, or {"mana", "pips"} where there is
    mana to pay instead of the other thing (behold, a discard, exiling cards) or in place of tapping two creatures or lands."""
    found = re.search(r"as an additional cost to cast this spell, ([^.]*)\.", text)
    what = found.group(1) if found else ""
    if what == "sacrifice a creature":
        return {"sacrifice": True}
    instead = re.search(r"\bor pay ((?:\{[^}]+\})+)", what)
    if instead:
        symbols = re.findall(r"\{([^}]+)\}", instead.group(1))
        return {"mana": sum(int(s) if s.isdigit() else 1 for s in symbols),
                "pips": {x.upper(): symbols.count(x) for x in "wubrg" if x in symbols}}
    if what.startswith("tap two untapped creatures"):
        return {"mana": 2, "pips": {}}
    return None


def _searched_types(text: str) -> set[str] | None:
    """The card types a tutor is limited to ("search your library for a planeswalker card"), or None for any card."""
    found = re.search(r"search your library(?: and/or graveyard)? for (?:an? |up to \w+ )?([a-z ,]*?)cards?\b", text)
    words = set(re.findall(r"[a-z]+", found.group(1))) if found else set()
    types = {w.capitalize() for w in words & {"creature", "artifact", "enchantment", "instant", "sorcery", "planeswalker", "land"}}
    return types or None


def _variants_of(e: CardEntry, info: dict, card: dict) -> list[dict]:
    """The other ways to cast this card that the table can pick on a turn it can pay for them: the kicked card (Burst
    Lightning for 4 damage), the warped one (cast cheaply, exiled at the end step, back in hand to cast again), the
    teamwork one (cast by tapping creatures that couldn't attack anyway). Each is the whole card read again from its own text."""
    text = info.get("oracle_text") or ""
    plain = re.sub(r"[ \t]*\([^)]*\)", "", text)  # reminder text off, so a line ends at its cost
    cost = e.mana_cost or info.get("mana_cost") or ""
    cmc = int(e.cmc or info.get("cmc") or 0)
    out: list[dict] = []

    def build(new_cost: str, new_cmc: int, new_text: str, kind: str, **extra):
        twin = copy.copy(e)
        twin.mana_cost, twin.cmc, twin.quantity = new_cost, new_cmc, 1
        made = _prepare([twin], None, overrides={normalize_name(e.name): {**info, "oracle_text": new_text, "mana_cost": new_cost, "cmc": new_cmc}}, variants=False)[0]
        if not made:
            return
        made = made[0]
        made.update(extra, variant=kind)
        effect_keys = ("profile", "draw", "tutor", "ritual", "reanimate", "look", "treasure", "lose", "gain")
        if kind in ("foretell", "evoke", "encore", "unearth"):
            if not any(made.get(k) for k in effect_keys):
                return  # a card the goldfish gets nothing from: nothing to save mana on
        elif kind != "warp" and all(made.get(k) == card.get(k) for k in effect_keys):
            return  # the goldfish sees no difference: not worth the extra mana
        out.append(made)

    def mana(symbols: str) -> int:
        return sum(int(x) if x.isdigit() else 1 for x in re.findall(r"\{([^}]+)\}", symbols) if x.lower() != "x")

    kick = _KICKER_RE.search(plain)
    if kick:
        build(cost + kick.group(1), cmc + mana(kick.group(1)), _paid_text(text), "kick")
    team = _TEAMWORK_RE.search(plain)
    if team:
        build(cost, cmc, _paid_text(text), "team", tap_power=int(team.group(1)))
    over = _OVERLOAD_RE.search(plain)
    if over:  # every "target" becomes "each"
        build(over.group(1), mana(over.group(1)), re.sub(r"\btarget\b", "each", _OVERLOAD_RE.sub("", plain)), "overload")
    fore = _FORETELL_RE.search(plain)
    if fore:
        build(fore.group(1), mana(fore.group(1)), _paid_text(_FORETELL_RE.sub("", plain)), "foretell")
    evoke = _EVOKE_RE.search(plain)
    if evoke and card["permanent"]:  # cast for its evoke price: what it does on entering, then it is sacrificed
        build(evoke.group(1), mana(evoke.group(1)), _EVOKE_RE.sub("", plain), "evoke")
        if out and out[-1].get("variant") == "evoke":
            made = out[-1]
            if made.get("profile"):
                made["profile"] = {**made["profile"], "fleeting": "dies"}
            bodiless = {**made["profile"], "creature": False, "power": 0, "crew": 0, "station": 0} if made.get("profile") else None
            if not (made.get("draw") or (bodiless and _useful(bodiless))):  # a body that is given up at once is worth nothing: Shriekmaw's removal is for the other side
                out.pop()
    encore = _ENCORE_RE.search(plain)
    if encore and card["permanent"] and card.get("profile") and card.get("creature"):  # from the graveyard: a hasty copy for each opponent, sacrificed at the end step
        build(encore.group(1), mana(encore.group(1)), _ENCORE_RE.sub("", plain), "encore", is_token=True)
        if out and out[-1].get("variant") == "encore":
            out[-1]["profile"] = {**out[-1]["profile"], "haste": True, "fleeting": "dies"}
    unearth = _UNEARTH_RE.search(plain)
    if unearth and card["permanent"] and card.get("profile") and card.get("creature"):  # from the graveyard: back with haste, exiled at the end step
        build(unearth.group(1), mana(unearth.group(1)), _UNEARTH_RE.sub("", plain).replace("enters from a graveyard,", "enters,"), "unearth")
        if out and out[-1].get("variant") == "unearth":
            out[-1]["profile"] = {**out[-1]["profile"], "haste": True, "fleeting": "dies"}
    warp = _WARP_RE.search(plain)
    if warp and card["permanent"] and card.get("profile"):
        bare = _WARP_RE.sub("", plain)
        build(warp.group(1), mana(warp.group(1)), bare, "warp", warp_life=int(warp.group(2) or 0))
        if out and out[-1].get("variant") == "warp" and out[-1].get("profile"):
            out[-1]["profile"] = {**out[-1]["profile"], "fleeting": "returns"}
    return out


def _choose_types(deck: list[dict], commander: dict | None) -> None:
    """Cavern of Souls: any color for a creature spell of the chosen type, which is the creature type most of the deck's creatures
    (and the commander) share. The land's mana then upgrades to any color for spells with that word."""
    caverns = [c for c in deck if c.get("chosen_type_mana")]
    if not caverns:
        return
    kinds = [w.lower() for c in [*deck, *([commander] if commander else [])] if c.get("creature")
             for w in re.findall(r"[A-Za-z]+", (c.get("type_line") or "").split("//")[0].split("\u2014", 1)[1] if "\u2014" in (c.get("type_line") or "").split("//")[0] else "")
             if w.lower() not in ("creature", "artifact", "enchantment", "legendary")]
    if not kinds:
        return
    chosen = max(set(kinds), key=lambda k: (kinds.count(k), k))
    for c in caverns:
        c["upgrade"] = {"only": frozenset({chosen}), "makes": frozenset("WUBRG")}


_REMOVAL_TRIVIA_RE = re.compile(r"^(?:surveil|scry) \d+$|^the ring tempts you$|^amass \w+ \d+$|^recruit$|^if that spell's mana value was \d+ or less, recruit$|^kicker .*$|^flashback .*$")
_REMOVAL_SENTENCE_RE = re.compile(r"^(?:destroy|exile) target (?:nonartifact, nonblack |nonland |nontoken )?(?:creature|permanent|artifact|enchantment|planeswalker|land)[^.]*$"
                                  r"|^return target (?:nonland |nontoken )?(?:creature|permanent)[^.]* to its owner's hand$|^counter target [a-z ,']*(?:spell|ability)$")


def _only_removal_with_trivia(low: str) -> bool:
    """A spell that only removes, bounces or counters a permanent or spell and then scries, surveils, tempts the Ring or amasses: with
    nothing on the other side to remove, the extras are all a goldfish could get, and they aren't worth the mana."""
    sentences = [x.strip() for x in re.split(r"[.\n]", re.sub(r"\([^)]*\)", "", low)) if x.strip()]
    return bool(sentences) and bool(_REMOVAL_SENTENCE_RE.match(sentences[0])) and all(_REMOVAL_TRIVIA_RE.match(x) for x in sentences[1:])


def _prepare(entries: list[CardEntry], combos_included: list[dict] | None, overrides: dict | None = None, variants: bool = True):
    """The shuffled-deck inputs both simulations share: (deck cards, commander, deck colors, combos, cards whose
    power had to be estimated)."""
    gameplay = gameplay_data_in_index()
    if overrides:  # a card read from other text: its kicked or warped version
        gameplay = {**gameplay, **overrides}
    creature_names = [e.name for e in entries if any(w in (e.type_line or "") for w in ("Creature", "Planeswalker", "Vehicle", "Spacecraft"))]
    walkers = {e.name for e in entries if "Planeswalker" in (e.type_line or "")}
    two_faced = {e.name for e in entries if (gameplay.get(normalize_name(e.name)) or {}).get("layout") in ("transform", "prepare")}
    stats = ensure_card_stats(creature_names + sorted(two_faced - set(creature_names)), walkers, two_faced)
    budget_alt = budget_alt_data_in_index()
    tags_by_name, _ = _card_tag_index(budget_alt["groups"])
    labels = budget_alt["tag_labels"]
    punishes = any(_DRAW_PUNISH_RE.search(line) for e in entries
                   for line in ((gameplay.get(normalize_name(e.name)) or {}).get("oracle_text") or "").lower().split("\n"))
    by_toughness = any(_TOUGHNESS_HIT_RE.search(((gameplay.get(normalize_name(e.name)) or {}).get("oracle_text") or "").lower())
                       for e in entries)
    deck: list[dict] = []
    commander = None
    deck_colors: set[str] = set()
    estimated = 0
    for e in entries:
        info = gameplay.get(normalize_name(e.name)) or {}
        cost = e.mana_cost or info.get("mana_cost") or ""
        deck_colors |= set(_color_pips(cost))
        profile = _profile(e, info, stats)
        if not profile and by_toughness and "Creature" in (e.type_line or info.get("type_line") or ""):
            plain = _profile(e, info, stats, keep=True)
            profile = plain if plain["toughness"] > 0 else None
        draws_for_all = bool(profile and (profile["extra_draws"] or any((a.get("group_draw") or {}).get("cards", 0) > 0 for a in profile["etb_special"] + profile["activated"])))
        if draws_for_all and not punishes:
            profile = _without_group_draw(profile)
            draws_for_all = False
        if profile and profile["estimated"]:
            estimated += 1
        pips = {col: max(1, int(-(-n // 1))) for col, n in _color_pips(cost).items()}
        type_line = e.type_line or info.get("type_line") or ""
        if profile and (profile["transform"] or profile["dies_to"] == "land"):
            profile["back"] = _back_profile(e, info, stats)
        if profile and info.get("layout") == "prepare":
            profile["prepare"] = _prepared_spell(e, stats, punishes)
        base = {"type_line": type_line, "mv": int(e.cmc or info.get("cmc") or 0), "name": e.name, "pips": pips, "devo": _color_pips(cost), "creature": "Creature" in type_line,
                "permanent": categorize(type_line) not in ("Instants", "Sorceries")}
        if e.section == "commander":
            if commander is None:
                mana_cost, to_pay, _ = castable_cost(cost, int(e.cmc or info.get("cmc") or 0))
                commander = {**base, "profile": profile, "mv": to_pay, "kind": "spell", "keys": _name_keys(e.name),
                             "pips": {col: max(1, int(-(-n // 1))) for col, n in _color_pips(mana_cost).items()},
                             "not_counted": _not_counted(e, info, stats, profile)}
            else:
                commander["not_counted"].append({"card": e.name.split(" // ")[0], "text": "The whole card: only one commander is simulated."})
            continue
        card = _classify(e, info)
        price = card["mv"]
        card.update(base)
        if card["kind"] == "landramp" or card.get("paid_mv"):  # a card whose cost is what it takes to cast it (Chalice, kicked once)
            card["mv"] = max(price, card["mv"])
        card["type_line"] = type_line
        card["targets_creature"] = bool(_TARGETS_CREATURE_RE.search((info.get("oracle_text") or "").lower()))
        low_text = (info.get("oracle_text") or "").lower()  # a boost the goldfish aims at its own creature: a pump, counters, protection, an untap, an Aura
        card["targets_own_creature"] = bool(card["targets_creature"] and re.search(r"gets? \+\d|\+1/\+1 counter|hexproof|indestructible|untap target|^enchant creature$|gains? (?:flying|trample|haste|lifelink|first strike|double strike|reach)", low_text, re.M)
                                            and not re.search(r"destroy|exile|damage|gets? -|fights?|sacrifice|gain control|tap target|-\d+/-\d+|its controller|its owner", low_text))
        card["profile"] = profile if card["kind"] == "spell" else None
        card["body_profile"] = profile if card["kind"] in ("dork", "landramp") and "Creature" in type_line else None  # the creature that taps for mana or fetches a land
        if card["kind"] == "rock" and profile and not card.get("cash"):  # an artifact that taps for mana and does something else (the table cashes in a Mind Stone itself)
            kept = {**profile, "mana": None}
            card["body_profile"] = kept if _useful(kept) else None
        # a land's own abilities besides its mana (Eye of Ugin's discount, Reliquary Tower's hand size): set up when it is played
        card["land_profile"] = None
        if card["kind"] == "land" and profile:
            kept = {**profile, "mana": None}
            if kept["hive"].get("evendo"):  # a Planet is a land, never a Spacecraft that flies off
                kept["station"] = 0
                kept["hive"] = {**kept["hive"], "planet_station": bool(re.search(r"^station\b", (info.get("oracle_text") or "").lower(), re.M))}
            if card.get("grow_land"):  # Crawling Barrens: its {4} is the table's (animate_lands), not a sink for a creature that isn't there
                kept["activated"] = []
            card["land_profile"] = kept if _useful(kept) else None
            if any(a.get("land_fetch") and a.get("self_sac") for a in kept["activated"]):
                card["fetch_sac"] = False  # the ability is played itself: the sacrifice happens then
        if card["kind"] == "land":  # a gain land, or a shock or fetch land's life payment
            words = (info.get("oracle_text") or "").lower()
            enters = re.search(r"enters(?: the battlefield)?, you gain (\d+) life", words)
            pays = re.search(r"pay (\d+) life", words)
            card["gain_life"] = int(enters.group(1)) if enters else 0
            card["lose_life"] = int(pays.group(1)) if pays else 0
        if card["profile"] and card.get("draw") and any(a["draw"] and a["tap"] for a in card["profile"]["activated"]):
            tapped_away = re.sub(r"(?m)^\{T\}: Draw (?:a|two|three|four) cards?\b.*$", "", info.get("oracle_text") or "")
            card["draw"] = _draw_info(e, tapped_away, info.get("mana_cost") or "") if tapped_away != (info.get("oracle_text") or "") else card["draw"]
        if card["profile"] and card["profile"]["outlet"] and not card["profile"]["creature"]:
            card["draw"] = None  # an outlet's "draw a card" happens when something is fed to it, not when it lands
        if card["profile"] and draws_for_all:
            card["draw"] = None  # played through the group draw itself, which the opponents feel too
        text = (info.get("oracle_text") or "").lower()
        if re.search(r"\b(?:investigates?|connives?)\b", text):  # the reminder's "draw a card" is counted when it happens
            card["draw"] = _draw_info(e, re.sub(r"\([^)]*\)", "", info.get("oracle_text") or ""), info.get("mana_cost") or "")
        if card["profile"] and card["profile"]["chapters"]:
            card["draw"] = None  # drawn by the chapter that says so
        card["ritual"] = _ritual_of(type_line, info.get("oracle_text") or "") if card["kind"] == "spell" else None
        phyrexian = Counter(x[0] for x in re.findall(r"\{([WUBRG])/P\}", cost))
        card["phyrexian"] = dict(phyrexian) if phyrexian and e.section != "commander" else None
        card["cost_rules"] = _cost_rules_of(info.get("oracle_text") or "", e.name)
        card["hand_rule"] = _hand_rule(info.get("oracle_text") or "")
        card["extra_now"] = _extra_drops_of(info.get("oracle_text") or "")[1] if not card["permanent"] else 0
        card["cycling"] = _cycling_of(info.get("oracle_text") or "")
        card["protect"] = bool("Instant" in type_line and card["mv"] <= 3 and "you control" in text and _PROTECT_RE.search(text))
        if card["protect"] and card["profile"] and card["profile"]["tokens"] and "protection from" in text:  # Borg Incursion: protection from a color stops no board wipe
            card["protect"] = False
        card["reanimate_gear"] = "return up to two target aura and/or equipment cards from your graveyard to the battlefield attached to that creature" in text
        if re.search(r"draw a card for each tapped creature its controller controls|sacrifice another creature\. you gain x life and draw x cards", text):
            card["draw"] = None  # Observed Stasis needs their creature; Disciple of Bolas draws for what it sacrifices
        if _whole_spell(text) in ("iron_man", "rise_shine", "sultai_will"):
            card["trick"] = _whole_spell(text)
            card["trick_draw"] = int(bool(re.search(r"^draw a card\.$", text, re.M)))
            grows = re.search(r"put (\w+) \+1/\+1 counters on each artifact that became a creature this way", text)
            card["trick_counters"] = _num(grows.group(1)) if grows else 0
            card["trick_overload"] = bool(re.search(r"^overload \{4\}\{u\}\{u\}", text, re.M))
        if _whole_spell(text):
            card["draw"] = None  # these draw by what is on the board, in the game itself
        if ((card.get("profile") or card.get("body_profile") or {}).get("hive") or {}).get("partition"):
            card["draw"] = None  # a card only when it taps and gives up a counter
        if card.get("trick") in ("iron_man", "rise_shine"):
            card["profile"] = None  # held until just before combat (artifact_moves)
        reanimates = _REANIMATE_RE.search(text) if card["kind"] == "spell" and "Creature" not in type_line else None
        sac_reanimate = bool(reanimates and "choose two target creature cards" in text)  # Victimize: two come back, for a creature of yours
        if card["profile"] and not card["permanent"] and (card.get("draw") or card["protect"]):
            plain = {**card["profile"], "creature_burn": 0, "sweep": None, "etb_special": [
                x for x in card["profile"]["etb_special"] if x["polymorph"] or x["assimilate"] or x["group_draw"] or x.get("copy_best") or x.get("welcome") or x.get("avalanche") or x.get("pact")]}
            if not _useful(plain):
                for extra in ("treasure", "tempt", "investigate", "monarch", "poison"):
                    card[extra] = sum(x.get(extra, 0) for x in card["profile"]["etb_special"])
                card["lose"], card["gain"] = card["profile"]["lose"], card["profile"]["gain"]  # Read the Bones: draw two, lose 2
                card["proliferate"] = sum((x.get("counters") or {}).get("proliferate", 0) for x in card["profile"]["etb_special"])  # Tezzeret's Gambit
                card["profile"] = None  # a card-draw or protection spell that also hands out counters is kept for the former
        card["look"] = None  # a cantrip that also scries or surveils (Consider, Opt); one with a profile does it as it resolves
        if card.get("draw") and not card["profile"]:
            seen = {"scry": 0, "surveil": 0}
            for ln in (info.get("oracle_text") or "").split("\n"):
                if not re.match(r"^(?:when|whenever|at the beginning)\b", ln.strip().lower()) or re.match(r"^when ~ enters", ln.strip().lower()):
                    for word in seen:
                        seen[word] += _effects_in(ln.strip().lower())[word]
            card["look"] = seen if any(seen.values()) else None
        printed = info.get("oracle_text") or ""
        low_printed = printed.lower()
        if card.get("draw") and not card["profile"] and not card["permanent"] and not card.get("lose"):
            card["lose"] = _effects_in(low_printed)["lose"]  # Sign in Blood, Decorum Dissertation: draw, and lose life
        back_again = _FLASHBACK_RE.search(low_printed) or _ESCAPE_RE.search(low_printed)
        price = low_printed[back_again.end():].split("\n")[0].split("(")[0] if back_again and back_again.re is _FLASHBACK_RE else ""
        if price.startswith(",") and not re.match(r", pay \d+ life", price):
            back_again = None  # "Flashback—{1}{U}, Discard a card": that price isn't paid here, so it isn't cast again
        if back_again and card["kind"] == "spell":  # flashback or escape: castable again from the graveyard
            symbols = re.findall(r"\{([^}]+)\}", back_again.group(1))
            card["again"] = {"pips": {x.upper(): symbols.count(x) for x in "wubrg" if x in symbols},
                             "mv": sum(int(x) if x.isdigit() else 1 for x in symbols),
                             "exiles": _num(back_again.group(2)) if back_again.re is _ESCAPE_RE else 0}
        if card["kind"] == "spell" and not card["permanent"] and _only_removal_with_trivia(low_printed):
            card["profile"], card["draw"] = None, None  # Hour of Defeat, Claim the Precious: the kill is for the other side's creature, and surveil 1 alone isn't worth a turn's mana
        card["storm_return"] = card["kind"] == "landramp" and "when a dragon you control enters, return this enchantment to its owner's hand" in low_printed
        card["redirect"] = ("all damage that would be dealt to you and creatures you control is dealt to the chosen creature instead" in low_printed
                            and "put its counters on up to one target creature you control and draw a card" in low_printed)  # Heroic Sacrifice
        mayhem = re.search(r"^mayhem ((?:\{[^}]+\})+)", low_printed, re.M)
        card["mayhem"] = {"pips": {x.upper(): mayhem.group(1).count("{" + x + "}") for x in "wubrg" if "{" + x + "}" in mayhem.group(1)},
                          "mana": sum(int(x) if x.isdigit() else 1 for x in re.findall(r"\{([^}]+)\}", mayhem.group(1)))} if mayhem else None
        card["multikick"] = 2 if re.search(r"^multikicker \{2\}", low_printed, re.M) else 0
        ninja = re.search(r"^ninjutsu ((?:\{[^}]+\})+)", low_printed, re.M)
        card["ninjutsu"] = {"pips": {x.upper(): ninja.group(1).count("{" + x + "}") for x in "wubrg" if "{" + x + "}" in ninja.group(1)},
                            "mana": sum(int(x) if x.isdigit() else 1 for x in re.findall(r"\{([^}]+)\}", ninja.group(1)))} if ninja else None
        card["shield_all"] = ("permanents you control gain indestructible until end of turn. if ~ was cast from exile, prevent all damage that would be dealt to you this turn" in low_printed.replace("this spell", "~")
                              or "any number of target nonland permanents you control phase out" in low_printed)
        squad = re.search(r"^squad ((?:\{[^}]+\})+)", low_printed, re.M)
        card["squad"] = sum(int(x) if x.isdigit() else 1 for x in re.findall(r"\{([^}]+)\}", squad.group(1))) if squad else 0
        card["squad_pips"] = {x.upper(): squad.group(1).count("{" + x + "}") for x in "wubrg" if "{" + x + "}" in squad.group(1)} if squad else {}
        waits = None
        if "choose up to four target creature cards in your graveyard that were put there from the battlefield this turn. return them to the battlefield" in low_printed:
            waits = "continue"
        elif "put a flying counter on target creature you control. until end of turn, it has base power and toughness 5/5" in low_printed:
            waits = "jump"
        elif "for each opponent, choose up to one target creature that player controls." in low_printed and "deals x damage to each of those creatures. you create a mutagen token for each creature dealt damage this way" in low_printed:
            waits = "shellshock"
        elif all(x in low_printed for x in ("choose two", "put two +1/+1 counters on target attacking or blocking creature you control", "target creature you control deals damage equal to its power to any other target. then sacrifice it")):
            waits = "special_move"
        elif "goad all creatures your opponents control" in low_printed and "for each opponent you attacked this turn" in low_printed:
            waits = "goad"
        elif "target player draws x cards. create a token that's a copy of up to one target creature with mana value x or less" in low_printed:
            waits = "new_hero"
        elif re.search(r"^replicate \{2\}", low_printed, re.M) and "target creature you control deals damage equal to its power to target creature an opponent controls" in low_printed:
            waits = "combo"
        elif "return each creature without a +1/+1 counter on it to its owner's hand" in low_printed:
            waits = "wave"
        card["waits"] = waits
        def priced(pattern: str):
            found = re.search(pattern, low_printed, re.M)
            if not found:
                return None
            return {"pips": {x.upper(): found.group(1).count("{" + x + "}") for x in "wubrg" if "{" + x + "}" in found.group(1)},
                    "mana": sum(int(x) if x.isdigit() else 1 for x in re.findall(r"\{([^}]+)\}", found.group(1)))}
        card["emerge"] = priced(r"^emerge ((?:\{[^}]+\})+)")
        card["morph"] = priced(r"^morph ((?:\{[^}]+\})+)") or priced(r"^disguise ((?:\{[^}]+\})+)")
        card["renew"] = None
        renewing = re.search(r"^(?:renew \u2014 )?((?:\{[^}]+\})+), exile (?:~|this card) from your graveyard: put (an? [^.]*?counters?) on target creature", low_printed, re.M)
        if renewing and not (card.get("profile") or {}).get("yard_use"):  # the plain counter ones are already read there
            card["renew"] = {**priced(r"^(?:renew \u2014 )?((?:\{[^}]+\})+), exile"), "counters": renewing.group(2).count("+1/+1"),
                             "kw": frozenset(re.findall(r"(lifelink|trample|indestructible|flying|deathtouch|first strike) counter", renewing.group(2)))}
        card["cipher"] = bool(re.search(r"^cipher\b", low_printed, re.M))
        waits_n = re.search(r"^suspend (\d+)\u2014", low_printed, re.M)
        card["suspend_n"] = {**priced(r"^suspend \d+\u2014((?:\{[^}]+\})+)"), "counters": int(waits_n.group(1))} if waits_n and priced(r"^suspend \d+\u2014((?:\{[^}]+\})+)") else None
        card["gallia_back"] = priced(r"^((?:\{[^}]+\})+), exile another creature card from your graveyard: return this card from your graveyard to the battlefield tapped")
        card["chaos_back"] = priced(r"^((?:\{[^}]+\})+): return this card from your graveyard to the battlefield transformed")
        card["gate_top"] = "whenever a gate you control enters, you may put this card from your graveyard on top" in low_printed
        card["glimpse"] = "as long as you control a giant, you may cast this card from your graveyard by paying {u}" in low_printed and "if you cast this card this way and it would be put into your graveyard, exile it instead" in low_printed
        card["faceup_tap"] = "is turned face up, you may tap or untap target creature" in low_printed
        card["gollum_back"] = priced(r"^((?:\{[^}]+\})+), sacrifice (?:an artifact or creature|a creature): return this card from your graveyard to your hand")
        card["repriser"] = priced(r"^((?:\{[^}]+\})+): return this card from your graveyard to the battlefield with a finality counter on it\. activate only if an opponent has been dealt noncombat damage")
        card["convoke_back"] = "flashback\u2014tap three untapped creatures you control" in low_printed
        rides = re.search(r"^amass (goblins|orcs|zombies) (\d+)\.", low_printed, re.M)
        card["amass_rider"] = (int(rides.group(2)), rides.group(1)[:-1].capitalize()) if rides and card.get("draw") else None
        card["hunt"] = "draw a card, then you may discard a card. when you discard a nonland card this way" in low_printed
        if card["gollum_back"] and card.get("profile"):  # the sacrifice pays for its own return, not an outlet while it is in play
            card["profile"] = {**card["profile"], "outlet": None}
        if card.get("profile") and "if the sacrificed creature was legendary, amass orcs 2" in low_printed:
            card["profile"] = {**card["profile"], "hive": {**card["profile"]["hive"], "grima": True}}
        if "you may cast this card from your graveyard, but not from anywhere else" in low_printed:
            card["waits"] = "from_yard"
        if "becomes a green and blue fractal with base power and toughness each equal to x plus 1" in low_printed:
            card["waits"] = "fractal"
        if "tokens named cadet, where x is the amount of life you gained this turn" in low_printed:
            card["waits"] = "germinate"
        if "return one or two target creatures and/or enchantments you own to your hand" in low_printed:
            card["waits"] = "get_out"
        card["faceup_dogs"] = "is turned face up, create two tapped 1/1 white dog creature tokens" in low_printed
        card["delirium_less"] = "this spell costs {2} less to cast as long as there are four or more card types" in low_printed
        card["scavenge"] = priced(r"^scavenge ((?:\{[^}]+\})+)")
        card["spawn_cast"] = "if {c} was spent to cast it, create two 0/1 colorless eldrazi spawn" in low_printed
        card["edgar_back"] = "when you discard this card, you may pay {b}. when you do, return target creature card from your graveyard to your hand" in low_printed
        card["eldrazi_back"] = "sacrifice two eldrazi: return this card from your graveyard to your hand" in low_printed
        card["rescue"] = priced(r"^((?:\{[^}]+\})+): return this card from your graveyard to the battlefield attached to target creature you control with power 1 or less")
        card["untap_cast"] = "when you cast this spell, untap all lands you control" in low_printed
        card["land_booster"] = "{3}, exile this card from your hand: target land gains" in low_printed and "you may cast this card for as long as it remains exiled" in low_printed
        card["beam"] = priced(r"^beam me up ((?:\{[^}]+\})+)")
        card["splice_goad"] = "tap and goad the chosen creatures" in low_printed and "splice onto instant or sorcery" in low_printed
        card["flow_extra"] = "if there is an instant card and a sorcery card in your graveyard, instead put two of them into your hand" in low_printed
        card["infusion_dig"] = "if you gained life this turn, you may instead reveal two creature and/or land cards" in low_printed
        if card.get("profile") and "if the sacrificed creature was a human, put a +1/+1 counter on" in low_printed:
            card["profile"] = {**card["profile"], "hive": {**card["profile"]["hive"], "torturer": True}}
        if card.get("profile") and "if five or more mana was spent to cast that spell, this creature also gains double strike" in low_printed:
            card["profile"] = {**card["profile"], "hive": {**card["profile"]["hive"], "firedancer": True}}
        if card.get("profile") and "power is equal to the number of basic land types among lands you control" in low_printed:
            card["profile"] = {**card["profile"], "cda": "domain"}
        if card.get("profile") and "deals 2 damage to each player" in low_printed and "deals 2 damage to each opponent" in low_printed and "roll a d20" in low_printed:  # Farideh's Fireball: one row or the other, 2 each either way
            card["profile"] = {**card["profile"], "drain": 2, "hive": {**card["profile"]["hive"], "farideh": True}}
        if re.search(r"double (?:the power and toughness of target creature you control|target creature's power and toughness) until end of turn", low_printed):
            card["waits"] = "claw"
        if "each player mills x cards. for each creature card put into a graveyard this way" in low_printed:
            card["waits"] = "summons"
        if "put five charge counters on target spacecraft or planet you control" in low_printed:
            card["waits"] = "drill"
        if re.search(r"prevent all combat damage that would be dealt to you this turn\. populate", low_printed):
            card["waits"] = "populate"
        if "as an additional cost to cast this spell, sacrifice a creature.\ncreatures you control gain indestructible until end of turn. put a +1/+1 counter on each creature you control" in low_printed:
            card["waits"] = "duty"
        if "where x is 2 plus the sacrificed creature's mana value. put that card onto the battlefield" in low_printed:
            card["waits"] = "evolve"
        card["draw_counter"] = bool(card.get("draw") and re.search(r"put a \+1/\+1 counter on up to one target creature", low_printed))
        card["transmute"] = priced(r"^transmute ((?:\{[^}]+\})+)")
        card["comes_back"] = "if an opponent was dealt noncombat damage last turn, return" in low_printed
        card["dragon_haste"] = "if that mana is spent on a dragon creature spell, it gains haste until end of turn" in low_printed
        card["faceup_attach"] = "is turned face up, attach it to target creature you control" in low_printed
        if re.search(r"whenever you scry, if you control an island, you may exile (?:~|this card|council's deliberation) from your graveyard\. if you do, draw a card", low_printed):
            card["scry_return"] = True
        if card.get("profile") and "whenever a land you control enters, this token gets +1/+0" in low_printed:
            grown_birds = lambda tokens: [(n, p, k, d, t, frozenset(kw) | ({"chocobo"} if "Bird" in k else frozenset())) for n, p, k, d, t, kw in tokens]
            card["profile"] = {**card["profile"], "tokens": grown_birds(card["profile"].get("tokens") or [])}
            if card["profile"].get("chapters"):  # Summon: Fat Chocobo
                card["profile"]["chapters"] = [ch and {**ch, "profile": {**ch["profile"], "tokens": grown_birds(ch["profile"].get("tokens") or [])}} if ch and ch.get("profile") else ch
                                               for ch in card["profile"]["chapters"]]
        if "each of x target creatures you control connive" in low_printed:
            card["waits"] = "scheme"
        elif "create x tokens that are copies of target artifact or creature you control. those tokens gain haste until end of turn. sacrifice them" in low_printed:
            card["waits"] = "onslaught"
        card["land_back"] = priced(r"^((?:\{[^}]+\})+), discard (?:this card|~): return target land card from your graveyard to the battlefield tapped")
        card["pilots"] = priced(r"^channel \u2014 ((?:\{[^}]+\})+), discard (?:this card|~): create two 1/1 colorless pilot creature tokens")
        card["mayhem"] = card.get("mayhem") or priced(r"^madness ((?:\{[^}]+\})+)")
        card["blitz"] = "{t}, sacrifice" in low_printed and "draw two cards. activate only if an opponent was dealt combat damage by a legendary creature this turn" in low_printed
        card["burst"] = "put a +1/+1 counter on target creature you control. it gains reach, trample, and indestructible until end of turn. untap it" in low_printed
        if "if there are four or more card types among cards in your graveyard, put two +1/+1 counters on the creature you control" in low_printed and "deals damage equal to its power to the creature an opponent controls" in low_printed:
            card["waits"] = "beastie"
        if "if you've cast another instant or sorcery spell this turn. then it deals damage equal to its power" in low_printed:  # Burrog Barrage
            card["waits"], card["profile"] = "barrage", {**(card.get("profile") or {}), "pump_one": 0} if card.get("profile") else card.get("profile")
        if card.get("profile") and "creature token with flying. it gains haste until end of turn." in low_printed:  # Artistic Process
            card["profile"] = {**card["profile"], "tokens": [(n, p, k, d, t, frozenset(kw) | {"haste"}) for n, p, k, d, t, kw in card["profile"]["tokens"]]}
        card["hero_free"] = "if x is 5 or more, you may cast a hero spell from your hand without paying its mana cost" in low_printed
        card["dragon_back"] = "whenever a dragon you control enters, you may pay {r}. if you do, return this card from your graveyard to your hand" in low_printed
        dredge = re.search(r"^dredge (\d)\b", low_printed, re.M)
        card["dredge"] = int(dredge.group(1)) if dredge else 0
        card["rebound"] = bool(re.search(r"^rebound\b", low_printed, re.M)) and card["kind"] in ("spell", "draw", "landramp")
        if re.search(r"^retrace\b", low_printed, re.M) and card["kind"] == "spell" and not back_again:  # cast again from the graveyard by discarding a land card
            card["again"] = {"pips": None, "mv": None, "exiles": 0, "retrace": True}
        card["opening_free"] = bool(re.search(r"^if (?:this card|[^,\n]+(?:, [^,\n]+)?) is in your opening hand, you may begin the game with (?:it|him|her|them) on the battlefield\.", low_printed, re.M)) and bool(card.get("profile"))  # Leyline of Hope
        card["toll"], card["needs_yard"] = None, 0
        if card["profile"]:
            card["toll"] = _toll_of(low_printed)
            card["needs_yard"] = 7 if "you can't cast this spell unless there are seven or more cards in your graveyard" in low_printed else 0
        card["warp_yard"] = "cast this card from your graveyard using its warp ability" in low_printed  # Timeline Culler
        short = e.name.split(" // ")[0].lower()
        card["paradigm"] = bool(re.search(r"(?m)^paradigm\b", low_printed)) and card["kind"] in ("spell", "draw")
        card["self_exile"] = any(ln.strip().rstrip(".").split(". ")[-1] in ("exile " + short, "exile this spell", "exile ~") for ln in low_printed.split("\n"))  # Teferi's Protection
        milled_first = re.search(r"each player mills (\w+) cards", text) if reanimates else None
        card["reanimate_mill"] = _num(milled_first.group(1)) if milled_first else 0
        card["reanimate_cost"] = bool(reanimates and re.search(r"you lose life equal to that card's mana value", text))
        card["reanimate"] = (("swap" if "sacrifices all creatures they control" in text else "mass" if re.search(r"\b(?:all|each) (?:other )?creature cards?", text) else "two" if sac_reanimate else "single") if reanimates else None)
        gated = re.search(r"when [^,]{1,40} enters(?: the battlefield)?, if you control a creature with power (\w+) or greater, draw (a|an|one|two|three) cards?\b", low_printed)
        entomb = re.search(r"search your library for (?:up to (\w+) creature cards?|a card), put (?:that card|them) into your graveyard", low_printed) if card["kind"] == "spell" else None
        card["entomb"] = (_num(entomb.group(1)) if entomb.group(1) else 1) if entomb else 0  # Entomb, Buried Alive
        life_for_free = re.findall(r"(?:^|[.\n] ?)you gain (\d+) life\.", low_printed) if not card["permanent"] and "choose" not in low_printed and "tiered" not in low_printed else []
        card["spell_gain"] = int(life_for_free[0]) if len(life_for_free) == 1 and not card.get("gain") and not (card["profile"] and card["profile"]["gain"]) else 0  # Pull from the Grave: it returns cards, and you gain 2
        card["draw_if"] = {"cond": ("big", _num(gated.group(1))), "net": _num(gated.group(2))} if gated and card["permanent"] else None  # Garruk's Uprising
        card["opening_start"] = bool(re.search(r"if this card is in your opening hand and you're not the starting player, you may begin the game with [^.]{1,40} on the battlefield with a luck counter", low_printed))
        card["reanimate_weaker"] = bool(reanimates and re.search(r"enchanted creature gets -1/-0", text))  # Animate Dead
        labels_here = real_tutor_labels({labels.get(t, t) for t in tags_by_name.get(normalize_name(e.name), ())}, _TUTOR_LABELS, e.name)
        card["tutor"] = None
        search = _search_ability(low_printed) if card["permanent"] else 0
        gives_up = bool(re.search(r"as an additional cost to cast this spell, sacrifice a creature\.", low_printed))  # Diabolic Intent
        if (search is not None and labels_here and card["kind"] == "spell" and "Creature" not in type_line and not _only_to_graveyard(low_printed)
                and ("additional cost to cast this spell, sacrifice" not in low_printed or gives_up)):
            types = {"Creature"} if labels_here == {"tutor-creature"} else {"Artifact"} if labels_here == {"tutor-artifact"} else None
            limit = re.search(r"search your library[^.]*?card with mana value (\d+) or less", low_printed)
            named = re.search(r"search your library[^.]*? for an? (legendary|artifact) creature card", low_printed)
            card["tutor"] = {"types": _searched_types(low_printed) or types, "max_mv": int(limit.group(1)) if limit else None,
                             "every": [named.group(1).capitalize(), "Creature"] if named else [],
                             "activate": search, "sacrifice": gives_up}  # mana for the ability that does the searching; a creature given up to cast it
        if variants:
            card["variants"] = _variants_of(e, info, card)
        deck.extend([dict(card) for _ in range(e.quantity)])
    _choose_types(deck, commander)
    pipped = Counter()
    for x in [*deck, commander]:
        pipped.update((x or {}).get("pips") or {})
    for x in deck:  # a Thriving land: its own color and the other one the deck asks for most
        if x.get("thriving"):
            other = max((c for c in "WUBRG" if c != x["thriving"]), key=lambda c: pipped[c])
            x["makes"] = {x["thriving"], other}
    return deck, commander, deck_colors, _combos_for(combos_included), estimated


def simulate_resilience(entries: list[CardEntry], games: int = 1200, combos_included: list[dict] | None = None) -> dict | None:
    """How the Turn Clock changes when the opponents interact: a board wipe on turn WIPE_TURN (survived if a
    protection spell is in hand; creatures come back if a reanimation spell is), and the commander removed each
    time it is cast (twice). Reports each scenario's median kill turn and kill rate by turn 12 next to the baseline,
    plus how many protection, recursion, draw and threat cards the deck runs."""
    deck, commander, deck_colors, combos, _ = _prepare(entries, combos_included)
    if len(deck) < 40:
        return None

    def run(scenario):
        rng = random.Random(SEED)
        runs = [_play(deck, commander, deck_colors, combos, rng, scenario) for _ in range(games)]
        kills = sorted(r["kill_turn"] for r in runs if r["kill_turn"] is not None)
        index = games // 2
        return {"median_turn": kills[index] if index < len(kills) else None, "kill_rate": round(100.0 * len(kills) / games, 1),
                "by_8": round(100.0 * sum(1 for k in kills if k <= 8) / games, 1),
                "by_10": round(100.0 * sum(1 for k in kills if k <= 10) / games, 1)}

    unique = {c["name"]: c for c in deck}.values()
    threats = [c for c in unique if c.get("profile") and ((c["profile"]["creature"] and c["profile"]["power"] >= 3) or c["profile"]["tokens"] or c["profile"]["drain"] or c["profile"]["scaling"] or c["profile"]["on_cast"] or c["profile"]["landfall"] or c["profile"]["on_attack"] or c["profile"]["death"])]
    return {
        "games": games, "wipe_turn": WIPE_TURN,
        "baseline": run(None), "spot": run({"spot": SPOT_CHANCE}), "wipe": run({"wipe": WIPE_TURN}),
        "both": run({"wipe": WIPE_TURN, "spot": SPOT_CHANCE}), "commander": run({"cmd": 2}), "spot_chance": SPOT_CHANCE,
        "protection": sum(1 for c in deck if c.get("protect")),
        "recursion": sum(1 for c in deck if c.get("reanimate")),
        "draw": sum(1 for c in deck if c.get("draw")),
        "threats": len(threats),
        "combos": len(combos),
    }


def simulate_turn_clock(entries: list[CardEntry], games: int = GAMES_DEFAULT, combos_included: list[dict] | None = None,
                        scenario: str | dict | None = None) -> dict | None:
    """Runs the Turn Clock goldfish on a Commander deck; None when there's no library to shuffle.
    `combos_included`: the deck's assembled combos as the Analyze stats report them (uses/produces).
    `scenario`: what the opponents do, as for `_play` ({"spot": chance} removes your best creature, and so on)."""
    deck, commander, deck_colors, combos, estimated = _prepare(entries, combos_included)
    if len(deck) < 40:
        return None
    rng = random.Random(SEED)
    runs = [_play(deck, commander, deck_colors, combos, rng, scenario) for _ in range(games)]
    kills = sorted(r["kill_turn"] for r in runs if r["kill_turn"] is not None)
    table_kills = sorted(r["table_turn"] for r in runs if r["table_turn"] is not None)
    by_turn = {t: round(100.0 * sum(1 for k in kills if k <= t) / games, 1) for t in range(3, MAX_TURN + 1)}
    table_by_turn = {t: round(100.0 * sum(1 for k in table_kills if k <= t) / games, 1) for t in range(3, MAX_TURN + 1)}

    def percentile(p: float):
        index = int(games * p)
        return kills[index] if index < len(kills) else None

    return {
        "games": games,
        "kill_rate": round(100.0 * len(kills) / games, 1),
        "median_turn": percentile(0.5),
        "fast_turn": percentile(0.1),
        "slow_turn": percentile(0.9),
        "by_turn": by_turn,
        "table_by_turn": table_by_turn,
        "table_kill_rate": round(100.0 * len(table_kills) / games, 1),
        "table_median_turn": table_kills[games // 2] if games // 2 < len(table_kills) else None,
        "opponents": OPPONENTS,
        "estimated_power_cards": estimated,
        "commander_cast_rate": round(100.0 * sum(1 for r in runs if r["commander_turn"] is not None) / games, 1),
        "combos": len(combos),
        "combo_kill_rate": round(100.0 * sum(1 for r in runs if r["combo_kill"]) / games, 1),
        "combo_wins": [{"pieces": list(k[0]), "whole": k[1], "pct": round(100.0 * n / games, 1)}
                       for k, n in Counter((tuple(r["combo"]), r["combo_whole"]) for r in runs if r.get("combo")).most_common(3)],
        "how_won": {k: round(100.0 * sum(1 for r in runs if r.get("how") == k) / games, 1)
                    for k in ("combo", "combo_one", "combat", "drain", "commander", "poison")},
        "life": LIFE,
        "blocks": BLOCKS,
        "max_turn": MAX_TURN,
        "not_counted": commander["not_counted"] if commander else [],
    }
