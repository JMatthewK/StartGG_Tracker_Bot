1. EVENT BASED POLLING CHANGES

EVERY 5 MINUTES
    |
    v
Discover upcoming tournaments
    |
    v
Identify registered tracked players
    |
    v
Cache event-to-player mapping
    |
    v
EVERY 20 SECONDS
    |
    v
Fetch sets for each monitored event
    |
    v
Identify sets containing tracked players
    |
    +-- Set state 2 (In Progress)
    |       |
    |       v
    |   Announce set started
    |
    +-- Set state 3 (Completed)
            |
            v
        Announce result

1. services/polling.py

Add poll_active_events(bot, monitored_events).
Retrieve sets using your existing get_event_sets().
Match permanent player IDs against the discovery mapping.
Pass matching sets into your existing process_set() function.

2. cogs/polling.py

Run discovery every 5 minutes.
Poll discovered events every 20 seconds.
Preserve your manual !poll command for testing.
Prevent overlapping polling cycles.


2. Make commands work with "/"
3. Refine command list
4. Deploy on some kind of server, maybe revamp the dell laptop to host minecraft server and other stuff.

Edge cases: 
DQs 
Can't find a player

Enhancements
- Read through and add docstrings if missing any