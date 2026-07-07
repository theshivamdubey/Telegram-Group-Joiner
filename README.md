# Telegram Group Joiner

A Python script that automatically joins Telegram groups using **chat IDs**, **@usernames**, or **invite links** via the [Telethon](https://github.com/LonamiWebs/Telethon) library.

## Features

- **3 target types**: Chat IDs, @usernames, and invite links
- **5 fallback methods** for chat ID joining (maximizes success rate)
- **Auto-retry** on flood wait (rate limits)
- **Web lookup**: Automatically finds public usernames from `t.me` pages
- **Clear status output**: OK / SKIP / FAIL for each target
- **Configurable delay** between joins to avoid spam detection

## Requirements

- Python 3.10+
- Telethon (`pip install telethon`)
- Telegram API credentials from [my.telegram.org](https://my.telegram.org)

## Setup

### 1. Get API Credentials

1. Go to [https://my.telegram.org](https://my.telegram.org)
2. Log in with your phone number
3. Click **API development tools**
4. Create a new application
5. Copy your **API ID** (integer) and **API Hash** (string)

### 2. Install Dependencies

```bash
python -m pip install telethon
```

### 3. Configure the Script

Edit `join_groups.py` and fill in your credentials:

```python
API_ID = 12345678              # Your API ID (integer, not string)
API_HASH = "your_api_hash"    # Your API hash
PHONE = "+1234567890"         # Your Telegram phone number
```

### 4. Add Targets

Add groups to the `TARGETS` list using any supported format:

```python
TARGETS = [
    # Chat IDs (supergroups/channels)
    -1001364757387,
    -1001332242751,

    # Public group usernames
    "@group_username",
    "groupname",

    # Invite links
    "https://t.me/+AbCdEfGhIjKlMnOp",
    "https://t.me/joinchat/AbCdEfGhIjKlMnOp",
]
```

### 5. Run

```bash
python join_groups.py
```

On first run, Telegram will send a verification code — enter it when prompted.

## Target Types Explained

| Type | Format | Example | Works For |
|------|--------|---------|-----------|
| **Chat ID** | Integer | `-1001234567890` | Public supergroups/channels. Private groups may fail. |
| **Username** | String | `"@groupname"` | Public groups/channels only. Most reliable for public groups. |
| **Invite Link** | URL | `"https://t.me/+abc123"` | Any group (public or private). Most reliable method overall. |

### How to Find Chat IDs

- Forward a message from the group to **@RawDataBot** or **@userinfobot**
- Use the Telegram Bot API: `getChat` method returns the chat ID
- Supergroup/channel IDs always start with `-100`

### How to Find Usernames

- Look for `@username` in the group info on Telegram
- Check the group's public `t.me/username` link

### How to Get Invite Links

- Ask a group admin for an invite link
- Group info → "Invite via link" (if you're a member)

## Chat ID Join — 5 Fallback Methods

When joining by chat ID, the script tries these methods in order:

1. **Resolve from cache** — Uses `get_entity()` to find the `access_hash`, then `JoinChannelRequest`
2. **Web lookup** — Fetches the group's `t.me` page to find a public `@username`, then joins by username
3. **Hash=0 join** — `JoinChannelRequest` with `access_hash=0` (works for some public groups)
4. **join_chat()** — Telethon's built-in `client.join_chat()` method
5. **InputPeerChannel** — Low-level `join_chat` with `InputPeerChannel(channel_id, access_hash=0)`

## Output Example

```
Logged in as: John (ID: 123456789)

Joining 4 target(s)...

------------------------------------------------------------
[1/4] (chat_id) -1001364757387
         Found public username: @examplegroup
  [OK]   Joined: Example Group (-1001364757387) [method: web lookup @examplegroup]
[2/4] (username) @telegramgroup
  [OK]   Joined: Telegram Group (@telegramgroup)
[3/4] (invite_link) https://t.me/+AbCdEfGhIjKl
         Invite: Private Group (1234 members)
  [OK]   Joined via invite link: Private Group
[4/4] (chat_id) -1009999999999
  [FAIL] All methods failed for -1009999999999
         This group is private or doesn't exist.
------------------------------------------------------------

Done! Joined: 3 | Failed: 1 | Total: 4

TIP: For groups that failed, try adding their @username or
     invite link to the TARGETS list instead of just the chat ID.
```

## Troubleshooting

| Error | Cause | Fix |
|-------|-------|-----|
| `Could not find the input entity` | Group not in session cache | Use @username or invite link instead |
| `Invalid channel object` | `access_hash=0` rejected by server | Group is private — use invite link |
| `FloodWait` | Too many requests | Script auto-waits; increase `DELAY_BETWEEN_JOINS` |
| `ChannelPrivateError` | Private group | Use an invite link |
| `UserBannedInChannelError` | Banned from group | No fix — you cannot join |
| `API ID or Hash cannot be empty` | `API_ID` is a string | Make `API_ID` an integer (no quotes) |

## Project Structure

```
TG GROUP JION/
├── join_groups.py       # Main script
├── tg_session.session   # Auto-created Telegram session (do not share!)
└── README.md            # This file
```

## Important Notes

- **Never share** your `tg_session.session` file or API credentials
- **Rate limits**: Telegram limits how many groups you can join per day (~50). The script handles `FloodWait` errors automatically.
- **Private groups**: Can only be joined via invite link — no workaround exists
- **Account safety**: Use reasonable `DELAY_BETWEEN_JOINS` values (default 5s) to avoid temporary bans
- **Session persistence**: After first login, the session is saved. Delete `tg_session.session` to re-authenticate.

## License

This script is provided as-is for personal use.
