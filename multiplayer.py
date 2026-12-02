"""TCP multiplayer mode for the terminal poker game."""

# Copilot: Adds the server-authoritative competitive match and TCP client/server.

import json
import random
import socket
import threading
import time
from dataclasses import dataclass

from balatro_stackCards import Card, Deck, PlayerHand
from hints import best_play_hint, cards_for_evaluation
from hands import Hand
from Score_Psy import calculate_score, check_boss, choose_boss

HAND_SIZE = 8
MAX_CARDS_PER_ACTION = 5
BLIND_TARGET = 300
PLAYS_PER_BLIND = 4
DISCARDS_PER_BLIND = 3
DEFAULT_PORT = 5000
MATCH_BLINDS = 3
MAX_MESSAGE_BYTES = 16_384


# Copilot: Keep each competitor's independently validated blind state together.
@dataclass
class PlayerState:
    player_id: str
    name: str
    deck: Deck
    hand: PlayerHand
    score: int = 0
    plays_remaining: int = PLAYS_PER_BLIND
    discards_remaining: int = DISCARDS_PER_BLIND
    finished: bool = False
    disconnected: bool = False
    completion_order: int = 0
    blind_wins: int = 0
    cumulative_score: int = 0


# Copilot: Own match rules and synchronize all concurrent client actions here.
class CompetitiveMatch:
    def __init__(self, names, seed=None, blind_count=MATCH_BLINDS):
        if not 2 <= len(names) <= 4:
            raise ValueError("A match requires between 2 and 4 players.")
        if len({name.casefold() for name in names}) != len(names):
            raise ValueError("Player names must be unique.")
        if not 1 <= blind_count <= 10:
            raise ValueError("A match must contain between 1 and 10 blinds.")

        self.lock = threading.RLock()
        self.blind_count = blind_count
        self.blind_number = 1
        self.game_over = False
        self.champions = []
        self._random = random.Random(seed)
        self._completion_counter = 0
        self._boss = None
        self.players = {}
        for index, name in enumerate(names, start=1):
            player_id = str(index)
            self.players[player_id] = PlayerState(
                player_id=player_id,
                name=name,
                deck=Deck(),
                hand=PlayerHand(),
            )
        self._start_blind()

    def _start_blind(self):
        """Deal equivalent shuffled decks and reset the per-blind limits."""
        blind_seed = self._random.randrange(0, 2**63)
        source_deck = Deck()
        random.Random(blind_seed).shuffle(source_deck.cards)
        self._boss = choose_boss() if self.blind_number % 3 == 0 else None

        for player in self.players.values():
            player.deck = Deck()
            player.deck.cards = [
                Card(card.rank, card.suit) for card in source_deck.cards
            ]
            player.hand = PlayerHand()
            player.hand.add_cards(player.deck.draw(HAND_SIZE))
            player.score = 0
            player.plays_remaining = PLAYS_PER_BLIND
            player.discards_remaining = DISCARDS_PER_BLIND
            player.finished = player.disconnected
            player.completion_order = 0

    def _target(self):
        return BLIND_TARGET * self.blind_number

    def _mark_finished(self, player):
        if not player.finished:
            player.finished = True
            self._completion_counter += 1
            player.completion_order = self._completion_counter

    def _advance_if_ready(self):
        if self.game_over or not all(
            player.finished or player.disconnected
            for player in self.players.values()
        ):
            return

        active_players = [
            player for player in self.players.values() if not player.disconnected
        ]
        if not active_players:
            self.game_over = True
            self.champions = []
            return

        successful = [
            player for player in active_players if player.score >= self._target()
        ]
        if successful:
            round_winner = min(
                successful,
                key=lambda player: (player.completion_order, -player.score),
            )
            round_winner.blind_wins += 1
        else:
            highest_score = max(player.score for player in active_players)
            round_winners = [
                player for player in active_players if player.score == highest_score
            ]
            if len(round_winners) == 1:
                round_winners[0].blind_wins += 1

        for player in active_players:
            player.cumulative_score += player.score

        if self.blind_number < self.blind_count:
            self.blind_number += 1
            self._start_blind()
            return

        self.game_over = True
        best_result = max(
            (player.blind_wins, player.cumulative_score)
            for player in active_players
        )
        self.champions = [
            player.name
            for player in active_players
            if (player.blind_wins, player.cumulative_score) == best_result
        ]

    def _snapshot(self, player_id):
        player = self.players[player_id]
        standings = [
            {
                "name": item.name,
                "score": item.score,
                "finished": item.finished,
                "disconnected": item.disconnected,
                "blind_wins": item.blind_wins,
                "cumulative_score": item.cumulative_score,
            }
            for item in self.players.values()
        ]
        return {
            "blind": self.blind_number,
            "blind_count": self.blind_count,
            "target": self._target(),
            "boss": self._boss,
            "game_over": self.game_over,
            "champions": list(self.champions),
            "standings": standings,
            "you": {
                "name": player.name,
                "hand": [
                    {"rank": card.rank, "suit": card.suit}
                    for card in player.hand.cards
                ],
                "score": player.score,
                "plays_remaining": player.plays_remaining,
                "discards_remaining": player.discards_remaining,
                "finished": player.finished,
                "blind_wins": player.blind_wins,
            },
        }

    def status(self, player_id):
        with self.lock:
            return {"ok": True, "state": self._snapshot(player_id)}

    def disconnect(self, player_id):
        with self.lock:
            player = self.players.get(player_id)
            if player is None or player.disconnected:
                return
            player.disconnected = True
            self._mark_finished(player)
            self._advance_if_ready()

    def handle_action(self, player_id, request):
        """Validate and apply one client action, returning its authoritative state."""
        with self.lock:
            if player_id not in self.players:
                return {"ok": False, "error": "Unknown player."}
            if not isinstance(request, dict):
                return self._error(player_id, "Message must be a JSON object.")

            action = request.get("action")
            player = self.players[player_id]
            if action == "status":
                return {"ok": True, "state": self._snapshot(player_id)}
            if action == "quit":
                player.disconnected = True
                self._mark_finished(player)
                self._advance_if_ready()
                return {"ok": True, "state": self._snapshot(player_id)}
            if action == "hint":
                if player.finished or self.game_over:
                    return self._error(player_id, "You are not active in this blind.")
                hint = best_play_hint(player.hand.cards, self._boss)
                hint_data = None
                if hint is not None:
                    positions, hand_type, score = hint
                    hint_data = {
                        "positions": list(positions),
                        "hand_type": hand_type,
                        "score": score,
                    }
                return {
                    "ok": True,
                    "hint": hint_data,
                    "state": self._snapshot(player_id),
                }
            if action not in ("play", "discard"):
                return self._error(player_id, "Action must be play, discard, hint, status, or quit.")
            if self.game_over or player.finished:
                return self._error(player_id, "You are not active in this blind.")

            positions = request.get("positions")
            if (
                not isinstance(positions, list)
                or not positions
                or len(positions) > MAX_CARDS_PER_ACTION
                or any(type(position) is not int for position in positions)
                or len(set(positions)) != len(positions)
                or any(position < 1 or position > len(player.hand.cards) for position in positions)
            ):
                return self._error(
                    player_id,
                    "Choose 1 to 5 unique valid hand positions.",
                )

            if action == "discard" and player.discards_remaining == 0:
                return self._error(player_id, "No discards remain.")

            selected_cards = [
                player.hand.cards[position - 1] for position in positions
            ]
            if action == "play":
                if player.plays_remaining == 0:
                    return self._error(player_id, "No plays remain.")
                if not check_boss(selected_cards, self._boss):
                    return self._error(
                        player_id,
                        f"{self._boss} boss blind requires five selected cards.",
                    )

                evaluated_cards = cards_for_evaluation(selected_cards)
                hand_type = Hand(evaluated_cards).evaluate()
                score = calculate_score(evaluated_cards, hand_type)
                player.score += score
                player.plays_remaining -= 1
                if player.score >= self._target() or player.plays_remaining == 0:
                    self._mark_finished(player)
            else:
                player.discards_remaining -= 1

            player.hand.remove_cards(selected_cards)
            player.hand.add_cards(player.deck.draw(HAND_SIZE - len(player.hand.cards)))
            self._advance_if_ready()
            response = {"ok": True, "state": self._snapshot(player_id)}
            if action == "play":
                response["result"] = {
                    "hand_type": hand_type,
                    "score": score,
                }
            return response

    def _error(self, player_id, message):
        return {
            "ok": False,
            "error": message,
            "state": self._snapshot(player_id),
        }


# Copilot: Bound line-oriented JSON messages and reject oversized network input.
def _read_message(reader):
    line = reader.readline(MAX_MESSAGE_BYTES + 1)
    if not line:
        return None
    if len(line.encode("utf-8")) > MAX_MESSAGE_BYTES:
        raise ValueError("Network message is too large.")
    return json.loads(line)


def _send_message(writer, payload):
    writer.write(json.dumps(payload, separators=(",", ":")) + "\n")
    writer.flush()


def run_server(bind_host="127.0.0.1", port=DEFAULT_PORT, player_count=2):
    """Host a match and handle each connected player on its own thread."""
    if not 2 <= player_count <= 4:
        raise ValueError("Player count must be between 2 and 4.")

    connections = []
    names = []
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind((bind_host, port))
        server.listen(player_count)
        print(f"Waiting for {player_count} players on {bind_host}:{port}...")

        while len(connections) < player_count:
            connection, address = server.accept()
            reader = connection.makefile("r", encoding="utf-8")
            writer = connection.makefile("w", encoding="utf-8")
            try:
                connection.settimeout(30)
                join_message = _read_message(reader)
                name = (
                    join_message.get("name")
                    if isinstance(join_message, dict)
                    and join_message.get("action") == "join"
                    else None
                )
                if (
                    not isinstance(name, str)
                    or not name.strip()
                    or len(name.strip()) > 24
                    or name.strip().casefold() in {item.casefold() for item in names}
                ):
                    _send_message(
                        writer,
                        {
                            "ok": False,
                            "error": "Join needs a unique name of 1 to 24 characters.",
                        },
                    )
                    reader.close()
                    writer.close()
                    connection.close()
                    continue
                name = name.strip()
                connection.settimeout(None)
                names.append(name)
                connections.append((connection, reader, writer, address))
                _send_message(
                    writer,
                    {"ok": True, "waiting": len(connections), "required": player_count},
                )
                print(f"{name} joined from {address[0]}.")
            except (OSError, UnicodeError, ValueError, json.JSONDecodeError) as error:
                print(f"Rejected a connection: {error}")
                reader.close()
                writer.close()
                connection.close()

    match = CompetitiveMatch(names)
    workers = []
    for index, (connection, reader, writer, _address) in enumerate(connections, start=1):
        player_id = str(index)
        _send_message(
            writer,
            {
                "ok": True,
                "type": "start",
                "player_id": player_id,
                "state": match.status(player_id)["state"],
            },
        )
        worker = threading.Thread(
            target=_serve_client,
            args=(connection, reader, writer, match, player_id),
            daemon=True,
        )
        worker.start()
        workers.append(worker)

    print("Match started.")
    for worker in workers:
        worker.join()
    print("Match server stopped.")


def _serve_client(connection, reader, writer, match, player_id):
    try:
        while True:
            try:
                request = _read_message(reader)
                if request is None:
                    break
                response = match.handle_action(player_id, request)
                _send_message(writer, response)
                if response.get("state", {}).get("game_over"):
                    break
            except (json.JSONDecodeError, ValueError) as error:
                _send_message(writer, {"ok": False, "error": str(error)})
            except (OSError, UnicodeError):
                break
    finally:
        match.disconnect(player_id)
        reader.close()
        writer.close()
        connection.close()


def run_client(host, port=DEFAULT_PORT):
    """Join a match and provide the existing terminal play/discard interaction."""
    name = input("Player name: ").strip()
    if not name:
        name = "Player"

    with socket.create_connection((host, port), timeout=10) as connection:
        connection.settimeout(None)
        reader = connection.makefile("r", encoding="utf-8")
        writer = connection.makefile("w", encoding="utf-8")
        try:
            _send_message(writer, {"action": "join", "name": name})
            waiting = _read_message(reader)
            if not isinstance(waiting, dict) or not waiting.get("ok"):
                raise ConnectionError(
                    waiting.get("error", "The host rejected the connection.")
                    if isinstance(waiting, dict)
                    else "The host returned an invalid response."
                )
            print(
                f"Joined lobby ({waiting['waiting']}/{waiting['required']}); "
                "waiting for players..."
            )
            started = _read_message(reader)
            if (
                not isinstance(started, dict)
                or not started.get("ok")
                or started.get("type") != "start"
            ):
                raise ConnectionError("The host did not start a valid match.")
            print(f"Connected as {name}.")
            state = started["state"]
            last_blind = None

            while True:
                if state["game_over"]:
                    champions = state["champions"]
                    if champions:
                        print(f"\nMatch complete! Winner(s): {', '.join(champions)}")
                    else:
                        print("\nMatch complete; no connected players remained.")
                    return

                if state["blind"] != last_blind:
                    _display_state(state)
                    last_blind = state["blind"]

                if state["you"]["finished"]:
                    print("Your blind is complete. Waiting for the other players...")
                    time.sleep(1)
                    response = _request(writer, reader, {"action": "status"})
                    state = _display_response(response, display=False)
                    continue

                _display_hand(state)
                action = input(
                    "Choose [p]lay, [d]iscard, [h]int, or [q]uit: "
                ).strip().lower()
                if action == "q":
                    _request(writer, reader, {"action": "quit"})
                    print("You left the match.")
                    return
                elif action == "h":
                    response = _request(writer, reader, {"action": "hint"})
                    hint = response.get("hint")
                    if hint is None:
                        print("No legal hand is available for this boss blind.")
                    else:
                        print(
                            f"Hint: play positions {', '.join(map(str, hint['positions']))} "
                            f"({hint['hand_type']}, {hint['score']} points)."
                        )
                elif action in ("p", "d"):
                    positions_text = input(
                        "Enter hand positions separated by commas: "
                    ).strip()
                    try:
                        positions = [
                            int(position.strip())
                            for position in positions_text.split(",")
                        ]
                    except ValueError:
                        print("Enter hand positions as numbers separated by commas.")
                        continue
                    response = _request(
                        writer,
                        reader,
                        {
                            "action": "play" if action == "p" else "discard",
                            "positions": positions,
                        },
                    )
                else:
                    print("Choose p to play, d to discard, h for a hint, or q to quit.")
                    continue

                if response.get("ok") and response.get("result"):
                    result = response["result"]
                    print(f"{result['hand_type']}: {result['score']} points")
                state = _display_response(response)
        finally:
            reader.close()
            writer.close()


def _request(writer, reader, message):
    _send_message(writer, message)
    response = _read_message(reader)
    if not isinstance(response, dict):
        raise ConnectionError("The server closed the connection.")
    return response


def _display_response(response, display=True):
    if not response.get("ok") and display:
        print(f"Action rejected: {response.get('error', 'Unknown server error.')}")
    state = response.get("state")
    if state is None:
        raise ConnectionError(response.get("error", "The server returned no game state."))
    if display:
        _display_state(state)
    return state


def _display_state(state):
    print(
        f"\n=== Blind {state['blind']}/{state['blind_count']} "
        f"| Target: {state['target']} "
        f"| {'Boss: ' + state['boss'] if state['boss'] else 'Regular Blind'} ==="
    )
    print("Standings:")
    for player in state["standings"]:
        suffix = " (finished)" if player["finished"] else ""
        if player["disconnected"]:
            suffix = " (disconnected)"
        print(
            f"  {player['name']}: {player['score']} points, "
            f"{player['blind_wins']} blind win(s){suffix}"
        )


def _display_hand(state):
    player = state["you"]
    print(
        f"\nYour score: {player['score']} | Plays: {player['plays_remaining']} | "
        f"Discards: {player['discards_remaining']}"
    )
    print("Your Hand:")
    for index, card in enumerate(player["hand"], start=1):
        print(f"{index}. {card['rank']}{card['suit']}")
