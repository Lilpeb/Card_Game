import unittest
from concurrent.futures import ThreadPoolExecutor

# Copilot: Verify multiplayer validation, scoring, hints, and match completion.

from hints import best_play_hint, cards_for_evaluation
from hands import Hand
from multiplayer import CompetitiveMatch
from Score_Psy import calculate_score


class CompetitiveMatchTests(unittest.TestCase):
    def setUp(self):
        self.match = CompetitiveMatch(["Ada", "Grace"], seed=17, blind_count=1)

    def test_play_scores_and_refills_using_server_state(self):
        player = self.match.players["1"]
        selected = player.hand.cards[:3]
        evaluated = cards_for_evaluation(selected)
        expected_hand = Hand(evaluated).evaluate()
        expected_score = calculate_score(evaluated, expected_hand)

        response = self.match.handle_action(
            "1", {"action": "play", "positions": [1, 2, 3]}
        )

        self.assertTrue(response["ok"])
        self.assertEqual(response["result"]["hand_type"], expected_hand)
        self.assertEqual(response["result"]["score"], expected_score)
        self.assertEqual(response["state"]["you"]["score"], expected_score)
        self.assertEqual(response["state"]["you"]["plays_remaining"], 3)
        self.assertEqual(len(response["state"]["you"]["hand"]), 8)

    def test_invalid_positions_do_not_change_state(self):
        before = self.match.status("1")["state"]["you"]

        response = self.match.handle_action(
            "1", {"action": "play", "positions": [1, 1]}
        )

        self.assertFalse(response["ok"])
        self.assertEqual(response["state"]["you"]["score"], before["score"])
        self.assertEqual(
            response["state"]["you"]["plays_remaining"],
            before["plays_remaining"],
        )

    def test_boss_condition_is_validated_by_server(self):
        self.match._boss = "Psychic"
        response = self.match.handle_action(
            "1", {"action": "play", "positions": [1, 2, 3, 4]}
        )

        self.assertFalse(response["ok"])
        self.assertIn("five", response["error"])
        self.assertEqual(response["state"]["you"]["plays_remaining"], 4)

    def test_hint_respects_boss_condition(self):
        self.match._boss = "Psychic"

        response = self.match.handle_action("1", {"action": "hint"})

        self.assertTrue(response["ok"])
        self.assertEqual(len(response["hint"]["positions"]), 5)
        self.assertEqual(
            best_play_hint(self.match.players["1"].hand.cards, "Psychic"),
            (
                tuple(response["hint"]["positions"]),
                response["hint"]["hand_type"],
                response["hint"]["score"],
            ),
        )

    def test_match_finishes_when_all_players_finish_the_last_blind(self):
        for player in self.match.players.values():
            player.plays_remaining = 1

        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(
                pool.map(
                    lambda player_id: self.match.handle_action(
                        player_id,
                        {"action": "play", "positions": [1, 2, 3, 4, 5]},
                    ),
                    ("1", "2"),
                )
            )

        self.assertTrue(self.match.game_over)
        self.assertTrue(any(response["state"]["game_over"] for response in responses))
        self.assertEqual(set(self.match.champions), {"Ada", "Grace"})

    def test_blind_advances_after_both_players_finish(self):
        match = CompetitiveMatch(["Ada", "Grace"], seed=17, blind_count=2)
        for player in match.players.values():
            player.plays_remaining = 1

        match.handle_action("1", {"action": "play", "positions": [1, 2, 3, 4, 5]})
        response = match.handle_action(
            "2", {"action": "play", "positions": [1, 2, 3, 4, 5]}
        )

        self.assertEqual(response["state"]["blind"], 2)
        self.assertEqual(response["state"]["you"]["score"], 0)
        self.assertEqual(response["state"]["you"]["plays_remaining"], 4)
        self.assertFalse(response["state"]["game_over"])


if __name__ == "__main__":
    unittest.main()
