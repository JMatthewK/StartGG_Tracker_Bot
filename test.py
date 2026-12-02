from services.startgg import get_user, get_recent_sets, parse_set, format_completed_announcement

player_id = get_user("473b2fb8")

print(player_id)

user_data = get_user("473b2fb8")
player_id = user_data["data"]["user"]["player"]["id"]

sets = get_recent_sets(player_id)

for set_data in sets:
    parsed_set = parse_set(set_data, player_id)
    print(format_completed_announcement(parsed_set))