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

# Function to retrieve a user given the slug which is their ID 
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

# Retrieve the 10 last sets from this user, seems like these are only the completed sets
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

def baseline_player_sets(guild_id, player_id):
    recent_sets = get_recent_sets(player_id)

    for set_data in recent_sets:
        baseline_set(
            guild_id=guild_id,
            set_id=set_data["id"],
            state=set_data["state"]
        )
        
    return len(recent_sets)
        
def get_event_sets(event_id, page=1, per_page=20):
    query = """
    query EventSets(
        $eventId: ID!,
        $page: Int!,
        $perPage: Int!
    ) {
        event(id: $eventId) {
            id
            name

            sets(
                page: $page
                perPage: $perPage
                sortType: STANDARD
            ) {
                pageInfo {
                    total
                    totalPages
                }

                nodes {
                    id
                    state
                    fullRoundText
                    displayScore
                    winnerId
                    completedAt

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
                    }
                }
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
                "eventId": event_id,
                "page": page,
                "perPage": per_page
            }
        },
        timeout=15
    )

    response.raise_for_status()

    result = response.json()

    if "errors" in result:
        raise RuntimeError(result["errors"])

    event = result.get("data", {}).get("event")

    if event is None:
        raise ValueError(
            f"No event found with ID {event_id}"
        )

    return event["sets"]

def get_player_ids_from_slot(slot):
    """
    Return permanent start.gg player IDs associated with a set slot.
    """

    entrant = slot.get("entrant") or {}

    participants = entrant.get("participants") or []

    player_ids = []

    for participant in participants:
        player = participant.get("player") or {}

        if player.get("id") is not None:
            player_ids.append(str(player["id"]))

    return player_ids

def set_contains_player(set_data, tracked_player_id):
    tracked_player_id = str(tracked_player_id)

    for slot in set_data.get("slots", []):
        player_ids = get_player_ids_from_slot(slot)

        if tracked_player_id in player_ids:
            return True

    return False

def get_user_events(slug, page=1, per_page=20):
    """
    Retrieve events associated with a start.gg profile.

    Args:
        slug (str):
            The user's profile slug.

        page (int):
            Page number.

        per_page (int):
            Number of events per page.

    Returns:
        dict:
            Paginated event data.
    """

    query = """
    query UserEvents(
        $slug: String!,
        $page: Int!,
        $perPage: Int!
    ) {
        user(slug: $slug) {
            id
            player {
                id
                gamerTag
            }
            events(query: {
                page: $page
                perPage: $perPage
                sortBy: "startAt desc"
            }) {
                pageInfo {
                    total
                    totalPages
                }
                nodes {
                    id
                    name
                    state
                    startAt
                    tournament {
                        id
                        name
                        startAt
                        endAt
                    }
                }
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
                "slug": slug,
                "page": page,
                "perPage": per_page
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
            f"No start.gg user found for slug '{slug}'"
        )

    return user["events"]

def get_user_tournaments(slug, page=1, per_page=20):
    """
    Retrieve tournaments associated with a start.gg user.

    Returns:
        dict:
            Paginated tournament data.
    """

    query = """
    query UserTournaments(
        $slug: String!,
        $page: Int!,
        $perPage: Int!
    ) {
        user(slug: $slug) {
            id
            tournaments(query: {
                page: $page
                perPage: $perPage
            }) {
                pageInfo {
                    total
                    totalPages
                }
                nodes {
                    id
                    name
                    startAt
                    endAt
                    events {
                        id
                        name
                        slug
                        state
                    }
                }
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
                "slug": slug,
                "page": page,
                "perPage": per_page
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
            f"No user found for slug '{slug}'"
        )

    return user["tournaments"]

def get_event_entrants(event_id, page=1, per_page=50):
    """
    Retrieve registered entrants for a tournament event.

    Args:
        event_id (str | int):
            The start.gg event ID.

        page (int):
            Page number.

        per_page (int):
            Entrants to retrieve per page.

    Returns:
        dict:
            Paginated entrant data.
    """

    query = """
    query EventEntrants(
        $eventId: ID!,
        $page: Int!,
        $perPage: Int!
    ) {
        event(id: $eventId) {
            id
            name

            entrants(query: {
                page: $page
                perPage: $perPage
            }) {
                pageInfo {
                    total
                    totalPages
                }

                nodes {
                    id
                    name

                    participants {
                        player {
                            id
                            gamerTag
                        }
                    }
                }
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
                "eventId": event_id,
                "page": page,
                "perPage": per_page
            }
        },
        timeout=15
    )

    response.raise_for_status()

    result = response.json()

    if "errors" in result:
        raise RuntimeError(result["errors"])

    event = result.get("data", {}).get("event")

    if event is None:
        raise ValueError(
            f"No event found with ID {event_id}"
        )

    return event["entrants"]