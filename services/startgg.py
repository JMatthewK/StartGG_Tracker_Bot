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
