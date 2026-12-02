import random
import json
import threading


hands_scores = {
    "High Card": [5, 1],
    "Pair": [10, 2],
    "Two Pair": [20, 2],
    "Three of a Kind": [30, 3],
    "Straight": [30, 4],
    "Flush": [35, 4],
    "Full House": [40, 4],
    "Four of a Kind": [60, 7],
    "Straight Flush": [100, 8],
    "Royal Flush": [100, 8]
}


class Scorer:
    def __init__(self):
        self.hands_scores = self.load_scores()

    def value_of_cards(self, rank):
        if rank <= 10:
            return rank
        elif rank == 14:
            return 11
        else:
            return 10

    def calculate_score(self, scoring_cards, hand_type):
        chips = self.hands_scores[hand_type][0]
        mult = self.hands_scores[hand_type][1]

        for card in scoring_cards:
            chips += self.value_of_cards(card.rank)

        return chips * mult

    def save_scores(self):
        with open("scoring_config.json", "w") as file:
            json.dump(self.hands_scores, file)

    def load_scores(self):
        try:
            with open("scoring_config.json", "r") as file:
                return json.load(file)

        except (FileNotFoundError, json.JSONDecodeError):
            return hands_scores.copy()


def value_of_cards(rank):
    if rank <= 10:
        return rank

    elif rank == 14:
        return 11

    else:
        return 10


def calculate_score(scoring_cards, hand_type):
    scorer = Scorer()
    return scorer.calculate_score(scoring_cards, hand_type)


LEADERBOARD_FILE = "leaderboard.json"


class Node:
    def __init__(self, score, hand_type):
        self.score = score
        self.hand_type = hand_type
        self.left = None
        self.right = None


class Leaderboard:
    def __init__(self):
        self.root = None
        self.load()

    def insert(self, score, hand_type):
        new_node = Node(score, hand_type)
        if self.root is None:
            self.root = new_node
        else:
            self.insert_below(self.root, new_node)

    def insert_below(self, current, new_node):
        if new_node.score < current.score:
            if current.left is None:
                current.left = new_node
            else:
                self.insert_below(current.left, new_node)
        else:
            if current.right is None:
                current.right = new_node
            else:
                self.insert_below(current.right, new_node)

    def to_list(self):
        result = []
        self.in_order(self.root, result)
        return result

    def in_order(self, node, result):
        if node is not None:
            self.in_order(node.left, result)
            result.append([node.score, node.hand_type])
            self.in_order(node.right, result)

    def top(self, count):
        scores = self.to_list()
        scores.reverse()
        return scores[:count]

    def load(self):
        try:
            with open(LEADERBOARD_FILE, "r") as file:
                saved = json.load(file)
        except (FileNotFoundError, json.JSONDecodeError):
            saved = []

        saved.sort()
        self.root = build_balanced(saved)

    def save_in_background(self):
        scores = self.to_list()
        thread = threading.Thread(target=write_file, args=(scores,))
        thread.start()


def build_balanced(sorted_list):
    if len(sorted_list) == 0:
        return None

    middle = len(sorted_list) // 2
    score, hand_type = sorted_list[middle]
    node = Node(score, hand_type)

    node.left = build_balanced(sorted_list[:middle])
    node.right = build_balanced(sorted_list[middle + 1:])
    return node


save_lock = threading.Lock()


def write_file(scores):
    with save_lock:
        with open(LEADERBOARD_FILE, "w") as file:
            json.dump(scores, file)


leaderboard = Leaderboard()


def record_hand(hand_type, score):
    leaderboard.insert(score, hand_type)
    leaderboard.save_in_background()


def top_hands(count=5):
    return leaderboard.top(count)


boss_blinds = {
    "Psychic": lambda played_cards: len(played_cards) == 5,
}


def choose_boss():
    return random.choice(tuple(boss_blinds))


def check_boss(played_cards, boss):
    return boss is None or boss_blinds[boss](played_cards)


if __name__ == "__main__":
    scorer = Scorer()
    scorer.save_scores()
    print("Scoring configuration saved!")

    print("\nTop hands:")
    for place, (score, hand_type) in enumerate(top_hands(10), start=1):
        print(f"{place}. {hand_type}: {score} points")
