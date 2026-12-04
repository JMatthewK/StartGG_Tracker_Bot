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