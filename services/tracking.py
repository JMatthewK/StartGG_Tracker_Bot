from database.db import baseline_set
from services.startgg import get_recent_sets


def baseline_player_sets(player_id):
    """Prevents any old sets from being announced. Don't want to assume old sets are happening right when they're added

    Args:
        player_id (_type_): A playerid from start.gg

    Returns:
        _type_: The number of recent sets that were baselined.
    """
    recent_sets = get_recent_sets(player_id)

    for set_data in recent_sets:
        baseline_set(
            set_id=set_data["id"],
            state=set_data["state"]
        )

    return len(recent_sets)