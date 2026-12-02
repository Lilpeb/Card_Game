
import random
import threading
import queue
import json

class Card:
    def __init__(self, rank, suit):
        self.rank = rank
        self.suit = suit

    def __str__(self):
        return f"{self.rank}{self.suit}"

class Deck:
    def __init__(self):
        self.cards = []

        suits = ["♠", "♥", "♦", "♣"]
        ranks = [
            "2", "3", "4", "5", "6", "7", "8", "9",
            "10", "J", "Q", "K", "A"
        ]

        # Create the 52 cards
        for suit in suits:
            for rank in ranks:
                self.cards.append(Card(rank, suit))

    def shuffle(self):
        random.shuffle(self.cards)

    def draw(self, amount=1):
        drawn_cards = []

        for _ in range(amount):
            if len(self.cards) > 0:
                drawn_cards.append(self.cards.pop())

        return drawn_cards

    def cards_left(self):
        return len(self.cards)

# ==========================================
# GADDIEL - DATA STRUCTURE: ACTION HISTORY STACK
# ==========================================

class ActionHistoryStack:
    def __init__(self):
        self.history = []

    # Add an action to the top of the stack.
    def push(self, action):
        self.history.append(action)

    # Remove and return the most recent action.
    def pop(self):
        if self.is_empty():
            return None

        return self.history.pop()

    # View the most recent action.
    def peek(self):
        if self.is_empty():
            return None

        return self.history[-1]

    # Check whether the stack is empty.
    def is_empty(self):
        return len(self.history) == 0

    # Return the number of recorded actions.
    def size(self):
        return len(self.history)

    # Display the action history.
    def display(self):
        if self.is_empty():
            print("No actions recorded.")
            return

        print("\n=== PLAYER ACTION HISTORY ===")

        for action in reversed(self.history):
            print(action)

# ==========================================
# GADDIEL - ALGORITHM: GREEDY DISCARD STRATEGY
# ==========================================

def greedy_discard(cards, max_discards=5):

    if not cards or max_discards <= 0:
        return []

    max_discards = min(max_discards, len(cards))

    rank_counts = {}
    suit_counts = {}

    rank_values = {
        "2": 2, "3": 3, "4": 4, "5": 5,
        "6": 6, "7": 7, "8": 8, "9": 9,
        "10": 10, "J": 11, "Q": 12,
        "K": 13, "A": 14
    }

    # Count matching ranks and suits.
    for card in cards:
        rank_counts[card.rank] = rank_counts.get(card.rank, 0) + 1
        suit_counts[card.suit] = suit_counts.get(card.suit, 0) + 1

    card_scores = []

    # Calculate how valuable each card is to keep.
    for index, card in enumerate(cards):

        score = rank_values[card.rank]

        # Give matching ranks additional value.
        score += (rank_counts[card.rank] - 1) * 10

        # Give matching suits additional value.
        score += (suit_counts[card.suit] - 1) * 2

        card_scores.append((score, index))

    # Sort cards from least valuable to most valuable.
    card_scores.sort()

    # Select the weakest cards for discarding.
    discard_positions = [
        index + 1
        for score, index in card_scores[:max_discards]
    ]

    return sorted(discard_positions)

# ==========================================
# GADDIEL - CONCURRENCY: BACKGROUND SAVE WORKER
# ==========================================

class ConcurrentSaveWorker:

    def __init__(self):

        # Queue stores save requests for the background thread.
        self.save_queue = queue.Queue()

        # Create and start a separate saving thread.
        self.worker = threading.Thread(
            target=self._save_worker,
            daemon=True
        )

        self.worker.start()

    # Send a save request to the background thread.
    def request_save(self, filename, game_data):

        # Make a separate snapshot so later changes don't affect the request.
        snapshot = json.loads(json.dumps(game_data))

        self.save_queue.put((filename, snapshot))

    # Background thread processes save requests.
    def _save_worker(self):

        while True:

            task = self.save_queue.get()

            try:

                if task is None:
                    return

                filename, game_data = task

                with open(filename, "w", encoding="utf-8") as file:
                    json.dump(game_data, file, indent=4)

                print(f"Background save completed: {filename}")

            except (OSError, TypeError, ValueError) as error:

                print("Background save failed:", error)

            finally:
                self.save_queue.task_done()

    # Wait until all save requests have finished.
    def wait_until_saved(self):
        self.save_queue.join()

    # Stop the background worker safely.
    def shutdown(self):

        self.save_queue.put(None)

        self.save_queue.join()

        self.worker.join()

# ==========================================
# PLAYER HAND
# ==========================================

class PlayerHand:

    def __init__(self):
        self.cards = []

        # Gaddiel: Each player has their own action-history stack.
        self.action_history = ActionHistoryStack()

    def add_cards(self, cards):

        self.cards.extend(cards)

        # Record cards added to the player's hand.
        if cards:
            self.action_history.push(
                f"Drew {len(cards)} card(s): "
                + ", ".join(str(card) for card in cards)
            )

    def remove_cards(self, cards):

        removed_cards = []

        for card in cards:

            if card in self.cards:
                self.cards.remove(card)
                removed_cards.append(card)

        # Record cards removed from the player's hand.
        if removed_cards:
            self.action_history.push(
                f"Removed {len(removed_cards)} card(s): "
                + ", ".join(str(card) for card in removed_cards)
            )

    def show(self):

        print("\nYour Hand:")

        for number, card in enumerate(self.cards, start=1):
            print(f"{number}. {card}")

    # Display the player's recorded actions.
    def show_history(self):
        self.action_history.display()

# ==========================================
# START THE GAME
# ==========================================

if __name__ == "__main__":

    deck = Deck()

    # Shuffle the deck.
    deck.shuffle()

    print("=== BALATRO STYLE CARD DECK ===")
    print(f"Cards in deck: {deck.cards_left()}")

    # Create player's hand.
    player = PlayerHand()

    # Draw 8 cards.
    player.add_cards(deck.draw(8))

    player.show()

    print(f"\nCards remaining in deck: {deck.cards_left()}")

    # Draw 2 more cards.
    print("\nDrawing 2 more cards...")

    player.add_cards(deck.draw(2))

    player.show()

    print(f"\nCards remaining in deck: {deck.cards_left()}")

    # ======================================
    # GREEDY ALGORITHM DEMONSTRATION
    # ======================================

    print("\n=== GREEDY DISCARD RECOMMENDATION ===")

    recommendations = greedy_discard(player.cards, 3)

    print("Recommended positions to discard:", recommendations)

    # ======================================
    # DISCARD A CARD
    # ======================================

    if player.cards:

        discarded = player.cards[0]

        player.remove_cards([discarded])

        print(f"\nDiscarded: {discarded}")

    player.show()

    print(f"\nCards remaining in deck: {deck.cards_left()}")

    # ======================================
    # ACTION HISTORY DEMONSTRATION
    # ======================================

    player.show_history()

    print("\nMost recent action:")

    print(player.action_history.peek())

    # ======================================
    # BACKGROUND SAVE DEMONSTRATION
    # ======================================

    print("\n=== BACKGROUND SAVE TEST ===")

    save_worker = ConcurrentSaveWorker()

    game_data = {
        "deck": [
            {"rank": card.rank, "suit": card.suit}
            for card in deck.cards
        ],
        "player_hand": [
            {"rank": card.rank, "suit": card.suit}
            for card in player.cards
        ]
    }

    save_worker.request_save(
        "balatro_background_save.json",
        game_data
    )

    save_worker.wait_until_saved()

    save_worker.shutdown()

    print("\nGame demonstration completed!")mber}. {card}")
