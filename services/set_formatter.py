"""
    Helper functions for formatting set announcements
    
    This module contains functions to help format sets to be announced through the 
    discord bot.
"""

def get_slot_score(slot):
    """Helper function to get the score of a slot in a set.

    Args:
        slot (_type_): The slot that represents a player in a set. Slots contain information about the player, their score, and their standing in the set. 

    Returns:
        _type_: The score of the player in the slot.
    """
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


def parse_set(set_data, tracked_player_id):
    """Go through the set data and slot dictionaries to find the attributes of the set and present them with easy readability.

    Args:
        set_data (_type_): The data of a given set.
        tracked_player_id (_type_): The id of a startgg player.

    Raises:
        ValueError: Raises a value error if the player_id is not found in this set.

    Returns:
        _type_: A collection of values about the set.
    """
    tracked_player_id = str(tracked_player_id)

    tracked_slot = None
    opponent_slot = None

    for slot in set_data["slots"]:
        entrant = slot.get("entrant")

        if entrant is None:
            continue

        participants = entrant.get("participants", [])

        # Check that one of the players in this set is a player that is provided with the tracked_player_id
        contains_tracked_player = any(
            participant.get("player")
            and str(participant["player"]["id"]) == tracked_player_id
            for participant in participants
        )

        # Using the id define which slot belongs to the tracked player and which is the opponent
        if contains_tracked_player:
            tracked_slot = slot
        else:
            opponent_slot = slot

    # Raise an error if the tracked player does not exist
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

    # Get the score of the tracked player and opponent
    tracked_score = get_slot_score(tracked_slot)
    opponent_score = get_slot_score(opponent_slot)

    # Define the winner of this set
    winner_id = set_data.get("winnerId")

    if winner_id is None:
        result = None
    elif winner_id == tracked_entrant_id:
        result = "won"
    else:
        result = "lost"

    # Return values that were determined in the function and values gathered from the set_data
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
    """Get the ids of a player(s) from a given slot

    Args:
        slot (dict): The slot provided to extract the player id

    Returns:
        _type_: The player id(s) in this slot, can be more than one player if this is doubles or crews.
    """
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
    """
    Find the slot containing the tracked player and the opponent's slot.

    Args:
        set_data (dict):
            Raw set data returned by the start.gg API.

        tracked_player_id (str | int):
            The permanent start.gg player ID of the tracked player.

    Returns:
        tuple[dict | None, dict | None]:
            A tuple containing:

            - tracked_slot: The slot dictionary containing the
              tracked player's entrant and score information.

            - opponent_slot: The other slot dictionary containing
              the opponent's entrant and score information.

            Either value may be None if the expected slot could
            not be found.
    """
    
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
    """Uses the data provided and the tracked player object to format an announcement for 
    a given set.

    Args:
        set_data (dict): Details about a set
        tracked_player (dict): Details about the player we want to track

    Returns:
        str: Formatted message to be sent in Discord
    """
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