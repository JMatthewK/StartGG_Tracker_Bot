from services.startgg import extract_user_slug, get_user, get_recent_sets, parse_set, format_completed_announcement

player_id = extract_user_slug("https://www.start.gg/user/473b2fb8")
user_data = get_user(player_id)
print(user_data)

user_id = user_data["user_id"]
player_id = user_data["player_id"]
game_id = user_data["gamer_tag"]
user_slug = user_data["slug"]

sets = get_recent_sets(player_id)

for set_data in sets:
    parsed_set = parse_set(set_data, player_id)
    print(format_completed_announcement(parsed_set))
