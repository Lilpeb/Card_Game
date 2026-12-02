# Card Game

A small command-line poker hand game. Each blind, you draw eight cards from a shuffled standard deck and play selected hands to reach a score target. Every third blind adds a boss condition.

## Requirements

- Python 3.7 or newer

No external packages are required.

## Run the game

```bash
python Main.py
```

To load a saved game directly without the startup prompt:

```bash
python Main.py --load
```

## Multiplayer

The host starts a competitive match and waits for the configured number of
players. The host process is the server; it does not occupy a player slot.

```bash
python Main.py --host --players 2 --port 5000
```

Each player connects from a separate process:

```bash
python Main.py --join 127.0.0.1 --port 5000
```

The host listens on this computer only by default. To allow other computers on
your local network to connect, start the host with `--bind 0.0.0.0`; joining
players should use the host computer's reachable local-network address instead
of `127.0.0.1`. The host must allow incoming TCP connections on the selected
port. This simple game protocol is unencrypted, so use it only on a trusted
network.

Matches support 2–4 players and run for three blinds. Every player starts each
blind with an equivalent shuffled deck, their own hand, four plays, and three
discards. Blind targets increase as in solo mode, and the third blind uses the
existing Psychic boss condition. Players compete to clear each blind; if
nobody clears it, the highest score wins that blind. The overall winner is
the player with the most blind wins, with cumulative score as the tiebreaker.
The server validates actions and calculates all scores. Multiplayer matches
are not saved; solo save/load behavior is unchanged.

## How to play

- At startup, enter **y** to resume a saved game, or press **Enter** to start a new one.
- Choose **p** to play up to five selected cards, **d** to discard them and draw replacements, or **h** to get a hint for the highest-scoring legal play.
- Enter hand positions separated by commas when prompted.
- Choose **s** to save and quit, or **q** to quit without saving.
- Hints do not use a play or discard. Boss conditions are applied when finding a hint.
- Each blind allows four plays and three discards. Reach its target score to advance.

## Scoring

A hand's score is calculated as:

**(hand's base chips + card rank values) × hand multiplier**

| Hand | Base chips | Multiplier |
|---|---:|---:|
| High Card | 5 | 1× |
| Pair | 10 | 2× |
| Two Pair | 20 | 2× |
| Three of a Kind | 30 | 3× |
| Straight | 30 | 4× |
| Flush | 35 | 4× |
| Full House | 40 | 4× |
| Four of a Kind | 60 | 7× |
| Straight Flush | 100 | 8× |
| Royal Flush | 100 | 8× |

Card values added to the base chips are their rank for 2–10, 10 for Jack, Queen, and King, and 11 for Ace.

## Ai Usage By Andrew Mastin

All Code With the comment of **Copilot:** was programed by Ai with this prompt:

"Add a competitive multiplayer mode to this Python terminal poker roguelike. Preserve the existing solo mode and its behavior.

Before editing, inspect the current game flow in Main.py, card/deck code in balatro_stackCards.py, hand evaluation in hands.py, scoring and boss rules in Score_Psy.py, hints in hints.py, and save/load behavior in savefile.py.

Implement a TCP host/join mode for 2–4 players. The server must be authoritative: it validates player actions, applies the existing hand and boss rules, calculates scores, and updates match state. Each player has their own deck, hand, score, plays, and discards; all players share each blind’s target and boss condition. The first player to reach the target wins that blind; if nobody reaches it, the highest score wins.

Use explicit, typed game-state structures where appropriate, a player-ID mapping for match state, newline-delimited JSON messages, and concurrent client handling with synchronization around shared state. Handle invalid messages and disconnects explicitly. Don’t expose arbitrary client-provided scores or trust client-side validation.

Reuse and, if needed, refactor the existing exhaustive best-play search into a testable strategy function. Preserve hint behavior, including boss restrictions. Don’t add unrelated gameplay systems or external dependencies.

Add focused tests for strategy selection, server-side action validation, scoring/state updates, and message handling. Update the README with run instructions for solo, host, and join modes.

Mark every new or materially changed code section with a concise comment beginning # Copilot: (or the equivalent comment syntax for that file) explaining what changed. Do not add a comment to every line. Keep changes focused and run the relevant tests.

I haven’t changed any code. When you tell me to proceed, I’ll use this scope and mark the changed code with Copilot: comments."

776 lines were added 
23  lines were removed
