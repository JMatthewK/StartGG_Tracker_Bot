import os
import requests
from database.db import baseline_set
from dotenv import load_dotenv
from urllib.parse import urlparse


load_dotenv()
STARTGG_TOKEN = os.getenv("STARTGG_TOKEN")

url = "https://api.start.gg/gql/alpha"

headers = {
    "Authorization": f"Bearer {STARTGG_TOKEN}"
}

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
    }
    """

    response = requests.post(
        url,
        headers=headers,
        json={
            "query": query,
            "variables": {
                "slug": slug
            }
        },
        timeout=15
    )

    response.raise_for_status()
    result = response.json()

    if "errors" in result:
        raise RuntimeError(result["errors"])

    user = result.get("data", {}).get("user")

    if user is None:
        raise ValueError(
            f"No start.gg user was found for '{slug}'."
        )

    player = user.get("player")

    if player is None:
        raise ValueError(
            "This start.gg account does not have a player profile."
        )

    return {
        "user_id": str(user["id"]),
        "player_id": str(player["id"]),
        "gamer_tag": player["gamerTag"],
        "slug": slug
    }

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

    return (
        f"*== NEW SET RESULT ==*\n"
        f"**{parsed_set['player_name']}** "
        f"{result_text} **{parsed_set['opponent_name']}**"
        f"{score}\n"
        f"**Tournament:** {parsed_set['tournament']}\n"
        f"**Event:** {parsed_set['event']}\n"
        f"**Round:** {parsed_set['round']}"
    )

def extract_user_slug(value):
    """ Function to extract the user slug from a start.gg profile URL or return the slug if it's already provided.

    Args:
        value (_type_): Either the full start.gg profile URL or just the slug.

    Returns:
        _type_: a string representing the user slug.
    """
    value = value.strip()

    if not value:
        raise ValueError("A start.gg profile URL or slug is required.")

    if value.startswith(("https://", "http://")):
        parsed_url = urlparse(value)

        if parsed_url.netloc not in {"start.gg", "www.start.gg"}:
            raise ValueError("The URL must be a start.gg profile URL.")

        path_parts = [
            part
            for part in parsed_url.path.split("/")
            if part
        ]

        if len(path_parts) != 2 or path_parts[0].lower() != "user":
            raise ValueError(
                "Expected a URL like "
                "https://www.start.gg/user/473b2fb8"
            )

        return path_parts[1]

    # Treat non-URL input as the slug itself.
    return value

def baseline_player_sets(player_id):
    recent_sets = get_recent_sets(player_id)

    for set_data in recent_sets:
        baseline_set(
            set_id=set_data["id"],
            state=set_data["state"]
        )