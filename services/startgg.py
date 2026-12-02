import os
import requests
from dotenv import load_dotenv

load_dotenv()
STARTGG_TOKEN = os.getenv("STARTGG_TOKEN")

url = "https://api.start.gg/gql/alpha"

headers = {
    "Authorization": f"Bearer {STARTGG_TOKEN}"
}

print(STARTGG_TOKEN)

def get_user(slug):
    query = """
    query UserBySlug($slug: String!) {
        user(slug: $slug) {
            id
            player {
                id
                gamerTag
            }
        }
    }"""
    
    variables = {
        "slug": slug   
    }
    
    response = requests.post(
        url,
        headers=headers,
        json={"query": query, "variables": variables}
    )
    
    return response.json()
def get_recent_sets(player_id, per_page=10):
    query = """
    query RecentSets($playerId: ID!, $perPage: Int!) {
      player(id: $playerId) {
        id
        gamerTag
        sets(page: 1, perPage: $perPage) {
          nodes {
            id
            state
            fullRoundText
            displayScore
            winnerId
            completedAt
            event {
              id
              name
              tournament {
                id
                name
              }
            }
            slots {
                entrant {
                    id
                    name
                    participants {
                    player {
                        id
                        gamerTag
                        }
                    }
                }
                standing {
                    stats {
                        score {
                            value
                        }
                    }
                }
            }
          }
        }
      }
    }
    """

    variables = {
        "playerId": player_id,
        "perPage": per_page
    }

    response = requests.post(
        url,
        headers=headers,
        json={
            "query": query,
            "variables": variables
        },
        timeout=15
    )

    response.raise_for_status()
    result = response.json()

    # GraphQL can return HTTP 200 while still containing errors.
    if "errors" in result:
        raise RuntimeError(result["errors"])

    player = result.get("data", {}).get("player")

    if player is None:
        raise ValueError(f"No player found with ID {player_id}")

    return player["sets"]["nodes"]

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

# Get the score from a slot, if it exists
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

# Create an announcement message based on the parsed set data
def format_completed_announcement(parsed_set):
    if parsed_set["result"] == "won":
        result_text = "defeated"
    elif parsed_set["result"] == "lost":
        result_text = "lost to"
    else:
        result_text = "finished a set against"

    is_dq = (
        parsed_set["display_score"] == "DQ"
        or parsed_set["player_score"] == -1
        or parsed_set["opponent_score"] == -1
    )

    if is_dq:
        score = " by DQ"
    elif (
        parsed_set["player_score"] is not None
        and parsed_set["opponent_score"] is not None
    ):
        score = (
            f" {parsed_set['player_score']}-"
            f"{parsed_set['opponent_score']}"
        )
    else:
        score = ""

    if (
        parsed_set["player_score"] is not None
        and parsed_set["opponent_score"] is not None
    ):
        score = (
            f" {parsed_set['player_score']}-"
            f"{parsed_set['opponent_score']}"
        )

    return (
        f"*== NEW SET RESULT ==*\n"
        f"**{parsed_set['player_name']}** "
        f"{result_text} **{parsed_set['opponent_name']}**"
        f"{score}\n"
        f"**Tournament:** {parsed_set['tournament']}\n"
        f"**Event:** {parsed_set['event']}\n"
        f"**Round:** {parsed_set['round']}"
    )