# Helper functions for formatting set announcements

def get_slot_score(slot):
    if not slot:
        return None

    standing = slot.get("standing")

    if not standing:
        return None

    return (
        standing
        .get("stats", {})
        .get("score", {})
        .get("value")
    )


# Go through the slots to find different attributes of the set for easier readability
def parse_set(set_data, tracked_player_id):
    tracked_player_id = str(tracked_player_id)

    tracked_slot = None
    opponent_slot = None

    for slot in set_data["slots"]:
        entrant = slot.get("entrant")

        if entrant is None:
            continue

        participants = entrant.get("participants", [])

        contains_tracked_player = any(
            participant.get("player")
            and str(participant["player"]["id"]) == tracked_player_id
            for participant in participants
        )

        if contains_tracked_player:
            tracked_slot = slot
        else:
            opponent_slot = slot

    if tracked_slot is None:
        raise ValueError(
            f"Player {tracked_player_id} was not found in "
            f"set {set_data['id']}"
        )

    tracked_entrant = tracked_slot["entrant"]
    tracked_entrant_id = tracked_entrant["id"]

    opponent_name = "Unknown opponent"

    if opponent_slot and opponent_slot.get("entrant"):
        opponent_name = opponent_slot["entrant"]["name"]

    tracked_score = get_slot_score(tracked_slot)
    opponent_score = get_slot_score(opponent_slot)

    winner_id = set_data.get("winnerId")

    if winner_id is None:
        result = None
    elif winner_id == tracked_entrant_id:
        result = "won"
    else:
        result = "lost"

    return {
        "set_id": str(set_data["id"]),
        "state": set_data["state"],
        "player_name": tracked_entrant["name"],
        "opponent_name": opponent_name,
        "result": result,
        "player_score": tracked_score,
        "opponent_score": opponent_score,
        "round": set_data.get("fullRoundText"),
        "event": set_data["event"]["name"],
        "tournament": set_data["event"]["tournament"]["name"],
        "completed_at": set_data.get("completedAt"),
        "display_score": set_data.get("displayScore")
    }

def get_player_ids_from_slot(slot):
    if not slot:
        return []

    entrant = slot.get("entrant")

    if not entrant:
        return []

    participants = entrant.get("participants", [])

    player_ids = []

    for participant in participants:
        player = participant.get("player")

        if player and player.get("id") is not None:
            player_ids.append(
                str(player["id"])
            )

    return player_ids


def find_player_and_opponent_slots(
    set_data,
    tracked_player_id,
):
    tracked_player_id = str(tracked_player_id)

    tracked_slot = None
    opponent_slot = None

    for slot in set_data.get("slots", []):
        slot_player_ids = get_player_ids_from_slot(slot)

        if tracked_player_id in slot_player_ids:
            tracked_slot = slot
        else:
            opponent_slot = slot

    return tracked_slot, opponent_slot


def format_set_announcement(
    set_data,
    tracked_player,
):
    tracked_player_id = str(
        tracked_player["player_id"]
    )

    tracked_slot, opponent_slot = (
        find_player_and_opponent_slots(
            set_data,
            tracked_player_id,
        )
    )

    if tracked_slot is None:
        raise ValueError(
            f"Player {tracked_player_id} could not be "
            f"matched to set {set_data['id']}."
        )

    tracked_entrant = tracked_slot.get("entrant")

    if tracked_entrant is None:
        raise ValueError(
            f"Set {set_data['id']} has no entrant information "
            "for the tracked player."
        )

    opponent_entrant = (
        opponent_slot.get("entrant")
        if opponent_slot
        else None
    )

    player_name = (
        tracked_entrant.get("name")
        or tracked_player["gamer_tag"]
    )

    opponent_name = (
        opponent_entrant.get("name")
        if opponent_entrant
        else "Unknown opponent"
    )

    state = int(set_data["state"])
    round_name = (
        set_data.get("fullRoundText")
        or "Unknown round"
    )

    event = set_data.get("event") or {}
    tournament = event.get("tournament") or {}

    event_name = (
        event.get("name")
        or "Unknown event"
    )

    tournament_name = (
        tournament.get("name")
        or "Unknown tournament"
    )

    if state == 2:
        return (
            f"🔴 **{player_name} is now playing!**\n"
            f"**Tournament:** {tournament_name}\n"
            f"**Event:** {event_name}\n"
            f"**Round:** {round_name}\n"
            f"**Opponent:** {opponent_name}"
        )

    if state == 3:
        winner_id = set_data.get("winnerId")
        tracked_entrant_id = tracked_entrant.get("id")

        player_score = get_slot_score(tracked_slot)
        opponent_score = get_slot_score(opponent_slot)

        display_score = set_data.get("displayScore")

        is_dq = (
            display_score == "DQ"
            or player_score == -1
            or opponent_score == -1
        )

        won = (
            winner_id is not None
            and str(winner_id) == str(tracked_entrant_id)
        )

        if won:
            symbol = "😱"
            result_text = "defeated"
        else:
            symbol = "😭"
            result_text = "lost to"

        if is_dq:
            score_text = " by DQ"
        elif (
            player_score is not None
            and opponent_score is not None
        ):
            score_text = (
                f" {player_score}-{opponent_score}"
            )
        else:
            score_text = ""

        return (
            f"{symbol} **{player_name}** "
            f"{result_text} **{opponent_name}**"
            f"{score_text}\n"
            f"**Tournament:** {tournament_name}\n"
            f"**Event:** {event_name}\n"
            f"**Round:** {round_name}"
        )

    return (
        f"⏳ **{player_name} has an upcoming set**\n"
        f"**Tournament:** {tournament_name}\n"
        f"**Event:** {event_name}\n"
        f"**Round:** {round_name}\n"
        f"**Opponent:** {opponent_name}"
    )