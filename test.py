from services.startgg import get_event_sets

event_id = 1775970

first_page = get_event_sets(
    event_id,
    page=1,
    per_page=20
)

total_pages = first_page["pageInfo"]["totalPages"]

for page in range(1, total_pages + 1):
    result = (
        first_page
        if page == 1
        else get_event_sets(
            event_id,
            page=page,
            per_page=20
        )
    )

    for set_data in result["nodes"]:
        print(
            f"\nSet: {set_data['id']} "
            f"| State: {set_data['state']} "
            f"| Round: {set_data['fullRoundText']}"
        )

        for slot in set_data.get("slots", []):
            entrant = slot.get("entrant")

            if entrant is None:
                continue

            print(f"  Entrant: {entrant['name']}")

            for participant in entrant.get("participants") or []:
                player = participant.get("player")

                if player is None:
                    continue

                print(
                    f"    Player ID: {player['id']} "
                    f"| GamerTag: {player['gamerTag']}"
                )