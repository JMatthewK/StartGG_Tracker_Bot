# StartGG Tracker Bot

A Discord bot that automatically tracks tournament matches for players on [start.gg](https://www.start.gg/).

The bot discovers upcoming tournaments, monitors active brackets, and sends notifications to Discord when tracked players start or finish their sets.

## Features

- **Player Tracking:** Add and remove players using their start.gg profile URLs.
- **Automatic Tournament Discovery:** Find upcoming tournaments and events that tracked players are registered for.
- **Live Set Monitoring:** Detect when tracked players begin or complete tournament sets.
- **Discord Announcements:** Send matchups, results, and bracket links to a set channel.
- **Persistent Storage:** Preserve tracked players, server settings, and announcement history across restarts.

## Example Announcements

### Set Started

**Set started: Player A vs. Player B**

**Tournament:** Example Tournament  
**Event:** Melee Singles  
**Round:** Winners Round 2

[View Bracket](https://www.start.gg/)

### Set Completed

**Player A defeated Player B (3-1)**

**Tournament:** Example Tournament  
**Event:** Melee Singles  
**Round:** Winners Round 2

[View Bracket](https://www.start.gg/)

## How It Works

The bot uses event-based polling rather than querying each player's match history individually.

### 1. Tournament Discovery

The bot periodically queries the start.gg GraphQL API to find tournaments associated with tracked players.

It identifies upcoming tournaments and which events each player is registered for.

### 2. Registration Refresh

As tournaments approach, the bot refreshes registrations to detect players joining or withdrawing from events.

Adding or removing a tracked player also triggers an immediate discovery refresh.

### 3. Event-Based Set Polling

Once a tournament starts, the bot polls its discovered events for bracket sets.

Each set is checked against the permanent start.gg player IDs stored in SQLite.

When a tracked player's set changes state (e.g: ongoing to complete), the bot sends the appropriate Discord announcement.

### 4. Announcement Tracking

The bot records previously announced sets in SQLite to prevent duplicate messages.

Announcement history is tracked separately for each Discord server.

| Technology | Purpose |
|------------|---------|
| Python | Application logic |
| discord.py | Discord bot commands and events |
| start.gg GraphQL API | Tournament, event, and set data |
| SQLite | Player tracking and announcement history |
| asyncio | Asynchronous polling |
| Railway | Cloud hosting and deployment |
| GitHub | Version control and automatic deployments |

## Discord Commands

| Command | Description |
|---------|-------------|
| `!add` | Add a player using their start.gg profile |
| `!remove` | Remove a tracked player |
| `!list` | Display tracked players |
| `!setchannel` | Configure the announcement channel |
| `!setrole` | Configure a notification role |
| `!clearrole` | Remove the notification role |
| `!settings` | View server settings |
| `!notify` | Manage notifications |
| `!refreshevents` | Manually refresh tournament discovery |
| `!poll` | Manually trigger polling |
| `!help` | Display available commands |

## Installation

### Prerequisites

- Python 3.11 or newer
- A Discord bot token
- A start.gg API token

### 1. Clone the Repository

```bash
git clone https://github.com/JMatthewK/StartGG_Tracker_Bot.git
cd StartGG_Tracker_Bot
```

### 2. Create a Virtual Environment

```bash
python -m venv .venv
```

Activate it:

**Windows:**

```powershell
.venv\Scripts\activate
```

**Linux/macOS:**

```bash
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create a `.env` file in the project root:

```env
DISCORD_TOKEN=your_discord_bot_token
STARTGG_TOKEN=your_startgg_api_token
DATABASE_PATH=path_to_.db_file
```

Use the exact environment-variable names expected by your installation.

Optionally, specify a custom SQLite database location:

```env
DATABASE_PATH=database.db
```

Never commit your `.env` file or API tokens to GitHub.

### 5. Run the Bot

```bash
python bot.py
```

Once connected, configure your Discord server's announcement channel and add players to track.

## Polling Configuration

The bot uses three scheduled operations:

| Operation | Default Interval |
|-----------|------------------|
| Full tournament discovery | Every 10 minutes |
| Registration refresh | Every 5 minutes near tournaments |
| Active set polling | Every 15 seconds |

Registration refreshes begin within a configurable window before tournament start.

Set polling is restricted to active tournament windows to reduce unnecessary API requests.

These intervals can be adjusted in the event discovery and polling modules.

## Deployment

The bot supports deployment on [Railway](https://railway.com/).

For persistent SQLite storage, attach a Railway volume and configure:

```env
DATABASE_PATH=/app/data/database.db
```

Mount the volume at:

```text
/app/data
```

Set the Railway start command to:

```bash
python bot.py
```

Railway can automatically redeploy the bot when changes are pushed to the configured GitHub branch.

## Current Limitations

- Tournament discovery depends on registrations being accessible through the start.gg API.
- Set announcements depend on the availability and accuracy of start.gg bracket data.
- Registration and set polling intervals introduce a small delay between tournament activity and Discord notifications.
- Very large tournaments may require additional API request optimization.

## Future Improvements

- Direct links to individual tournament sets
- Additional tournament and player statistics
- Improved monitoring and error reporting
