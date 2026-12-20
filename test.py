from services.startgg import get_user_events


slug = "473b2fb8"

events = get_user_events(
    slug,
    per_page=20
)

print("Total events:", events["pageInfo"]["total"])

for event in events["nodes"]:
    print(
        event["id"],
        event["name"],
        event["state"],
        event["tournament"]["name"]
    )