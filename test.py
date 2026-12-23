"""
Test the Discord set announcement formatter.

Run:
    python test.py

Uses synthetic data.
Does not connect to Discord, start.gg, or SQLite.
"""

from copy import deepcopy

from services.set_formatter import (
    format_set_announcement,
    find_player_and_opponent_slots,
    get_slot_score,
)


# --------------------------------------------------
# TEST DATA
# --------------------------------------------------

TRACKED_PLAYER = {
    "player_id": "1890156",
    "gamer_tag": "Woozy",
    "profile_slug": "473b2fb8",
}

BASE_SET = {
    "id": "123456789",
    "state": 2,
    "fullRoundText": "Losers Round 6",
    "winnerId": None,
    "completedAt": None,
    "displayScore": None,

    "tournament_name": "Test Tournament #1",
    "event_name": "Melee Singles",

    "event_url": (
        "https://www.start.gg/tournament/"
        "test-tournament-1/event/melee-singles"
    ),

    "slots": [
        {
            "entrant": {
                "id": "1001",
                "name": "Woozy",
                "participants": [
                    {
                        "player": {
                            "id": "1890156",
                            "gamerTag": "Woozy",
                        }
                    }
                ],
            },
            "standing": {
                "stats": {
                    "score": {
                        "value": None
                    }
                }
            },
        },
        {
            "entrant": {
                "id": "1002",
                "name": "Opponent",
                "participants": [
                    {
                        "player": {
                            "id": "9999999",
                            "gamerTag": "Opponent",
                        }
                    }
                ],
            },
            "standing": {
                "stats": {
                    "score": {
                        "value": None
                    }
                }
            },
        },
    ],
}


# --------------------------------------------------
# TEST HELPERS
# --------------------------------------------------

def print_test(title, set_data):
    print("\n" + "=" * 60)
    print(title)
    print("=" * 60)

    message = format_set_announcement(
        set_data,
        TRACKED_PLAYER,
    )

    print(message)

    return message


def set_scores(set_data, player_score, opponent_score):
    set_data["slots"][0]["standing"]["stats"]["score"]["value"] = (
        player_score
    )

    set_data["slots"][1]["standing"]["stats"]["score"]["value"] = (
        opponent_score
    )


# --------------------------------------------------
# TESTS
# --------------------------------------------------

def test_in_progress():
    data = deepcopy(BASE_SET)
    data["state"] = 2

    message = print_test(
        "TEST 1: IN-PROGRESS SET",
        data,
    )

    assert "Woozy" in message
    assert "Opponent" in message
    assert "Test Tournament #1" in message
    assert "Melee Singles" in message
    assert "Losers Round 6" in message
    assert data["event_url"] in message


def test_completed_win():
    data = deepcopy(BASE_SET)

    data["state"] = 3
    data["winnerId"] = "1001"
    data["displayScore"] = "3-1"

    set_scores(data, 3, 1)

    message = print_test(
        "TEST 2: COMPLETED WIN",
        data,
    )

    assert "defeated" in message
    assert "3-1" in message
    assert data["event_url"] in message


def test_completed_loss():
    data = deepcopy(BASE_SET)

    data["state"] = 3
    data["winnerId"] = "1002"
    data["displayScore"] = "1-3"

    set_scores(data, 1, 3)

    message = print_test(
        "TEST 3: COMPLETED LOSS",
        data,
    )

    assert "lost to" in message
    assert "1-3" in message


def test_missing_winner():
    data = deepcopy(BASE_SET)

    data["state"] = 3
    data["winnerId"] = None

    message = print_test(
        "TEST 4: COMPLETED SET WITHOUT WINNER",
        data,
    )

    assert "Set completed" in message
    assert "lost to" not in message
    assert "defeated" not in message


def test_player_matching():
    data = deepcopy(BASE_SET)

    tracked_slot, opponent_slot = (
        find_player_and_opponent_slots(
            data,
            TRACKED_PLAYER["player_id"],
        )
    )

    assert tracked_slot is not None
    assert opponent_slot is not None

    assert tracked_slot["entrant"]["name"] == "Woozy"
    assert opponent_slot["entrant"]["name"] == "Opponent"

    print("\nTEST 5: PLAYER MATCHING PASSED")


def test_missing_player():
    data = deepcopy(BASE_SET)

    unknown_player = {
        "player_id": "000000",
        "gamer_tag": "Unknown",
    }

    try:
        format_set_announcement(
            data,
            unknown_player,
        )

    except ValueError:
        print("\nTEST 6: MISSING PLAYER HANDLED CORRECTLY")
        return

    raise AssertionError(
        "Expected ValueError for a player not in the set."
    )


def test_score_extraction():
    data = deepcopy(BASE_SET)

    set_scores(data, 3, 2)

    player_score = get_slot_score(data["slots"][0])
    opponent_score = get_slot_score(data["slots"][1])

    assert player_score == 3
    assert opponent_score == 2

    print("\nTEST 7: SCORE EXTRACTION PASSED")


# --------------------------------------------------
# RUN TESTS
# --------------------------------------------------

def main():
    tests = [
        test_in_progress,
        test_completed_win,
        test_completed_loss,
        test_missing_winner,
        test_player_matching,
        test_missing_player,
        test_score_extraction,
    ]

    passed = 0
    failed = 0

    for test in tests:
        try:
            test()
            passed += 1

        except Exception as error:
            failed += 1

            print(
                f"\nFAILED: {test.__name__}"
            )

            print(
                f"{type(error).__name__}: {error}"
            )

    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)

    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    print(f"Total: {len(tests)}")

    if failed:
        raise SystemExit(1)

    print("\nAll formatter tests passed!")


if __name__ == "__main__":
    main()