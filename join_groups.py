"""
Telegram Group Joiner Script
Joins Telegram groups using chat IDs, @usernames, or invite links.

Supported TARGETS formats:
  - Chat ID:        -1001234567890
  - Username:       "@groupname" or "groupname"
  - Invite link:    "https://t.me/+AbCdEf..." or "t.me/joinchat/..."

Uses 5 fallback methods for chat IDs:
  1. Resolve entity from session cache + JoinChannelRequest
  2. Web lookup: fetch t.me page to find public username, then join
  3. JoinChannelRequest with access_hash=0
  4. client.join_chat() general fallback
  5. join_chat with InputPeerChannel

Setup:
1. Install:  python -m pip install telethon
2. Get API credentials from https://my.telegram.org
3. Fill in API_ID, API_HASH, PHONE below
4. Add targets to the TARGETS list
5. Run:  python join_groups.py
"""

import asyncio
import sys
import re
from urllib.request import urlopen, Request
from urllib.error import URLError, HTTPError
from telethon import TelegramClient
from telethon.tl.functions.channels import JoinChannelRequest
from telethon.tl.functions.messages import (
    ImportChatInviteRequest,
    CheckChatInviteRequest,
)
from telethon.tl.types import InputChannel, PeerChannel, InputPeerChannel
from telethon.errors import (
    FloodWaitError,
    InviteHashExpiredError,
    InviteHashInvalidError,
    UserAlreadyParticipantError,
    ChatAdminRequiredError,
    UserBannedInChannelError,
    PeerIdInvalidError,
    ChannelPrivateError,
    UsernameNotOccupiedError,
    UsernameInvalidError,
)

# ============================================================
# CONFIGURATION
# ============================================================

API_ID = 12345678              # Replace with your API ID (integer)
API_HASH = "your_api_hash"    # Replace with your API hash
PHONE = "+1234567890"         # Replace with your phone number

# ============================================================
# TARGETS — Add groups to join (IDs, usernames, or invite links)
# ============================================================
# Chat IDs:         -1001234567890
# Usernames:        "@groupname" or "groupname"
# Invite links:     "https://t.me/+AbCdEfGhIjKlMnOp"
#                   "https://t.me/joinchat/AbCdEfGhIjKlMnOp"
# ============================================================

TARGETS = [
    # --- Chat IDs ---
    -1001364757387,
    -1001332242751,

    # --- Public group usernames ---
    # "@group_username",

    # --- Invite links ---
    # "https://t.me/+AbCdEfGhIjKlMnOp",
    # "https://t.me/joinchat/AbCdEfGhIjKlMnOp",
]

# Delay between joins (seconds)
DELAY_BETWEEN_JOINS = 5

# ============================================================
# HELPERS
# ============================================================


def chat_id_to_channel_id(chat_id):
    """Convert -100XXXXXXXXXX to raw channel ID."""
    s = str(chat_id)
    if s.startswith("-100"):
        return int(s[4:])
    return abs(int(s))


def strip_invite_hash(url):
    """Extract the invite hash from a t.me invite link."""
    m = re.match(
        r"(?:https?://)?(?:www\.)?t\.me/(?:joinchat/|\+)?([A-Za-z0-9_\-]+)", str(url)
    )
    return m.group(1) if m else None


def classify_target(target):
    """Classify a target as 'invite_link', 'username', or 'chat_id'."""
    if isinstance(target, str):
        if "t.me/" in target or "telegram.me/" in target:
            return "invite_link"
        username = target.lstrip("@")
        if re.match(r"^[A-Za-z]\w{3,31}$", username):
            return "username"
    return "chat_id"


def web_lookup_username(channel_id):
    """
    Try to find a public group's username by fetching its t.me web page.
    Returns the username string or None.
    """
    urls_to_try = [
        f"https://t.me/s/{channel_id}",
        f"https://t.me/{channel_id}",
    ]
    skip = {"share", "setlanguage", "confirmphone", "socks", "proxy",
            "addstickers", "iv", "c", "s", "boost"}
    for url in urls_to_try:
        try:
            req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
            resp = urlopen(req, timeout=8)
            html = resp.read().decode("utf-8", errors="ignore")
            match = re.search(
                r'(?:t\.me|telegram\.me)/(?!s/|joinchat/|\+|\d)([A-Za-z]\w{3,31})',
                html,
            )
            if match and match.group(1).lower() not in skip:
                return match.group(1)
        except Exception:
            continue
    return None


# ============================================================
# JOIN: INVITE LINK
# ============================================================


async def join_by_invite_link(client, target):
    """Join a group using an invite link."""
    invite_hash = strip_invite_hash(target)
    if not invite_hash:
        print(f"  [FAIL] Could not parse invite link: {target}")
        return False
    try:
        result = await client(CheckChatInviteRequest(hash=invite_hash))
        title = getattr(result, "title", None) or "unknown"
        members = getattr(result, "participants_count", "?")
        print(f"         Invite: {title} ({members} members)")
        await client(ImportChatInviteRequest(hash=invite_hash))
        print(f"  [OK]   Joined via invite link: {title}")
        return True
    except UserAlreadyParticipantError:
        print(f"  [SKIP] Already in group (invite link)")
        return True
    except InviteHashExpiredError:
        print(f"  [FAIL] Invite link expired")
        return False
    except InviteHashInvalidError:
        print(f"  [FAIL] Invite link is invalid")
        return False
    except FloodWaitError as e:
        print(f"  [WAIT] Flood limit. Waiting {e.seconds}s...")
        await asyncio.sleep(e.seconds)
        return await join_by_invite_link(client, target)
    except Exception as e:
        print(f"  [FAIL] Invite error: {e}")
        return False


# ============================================================
# JOIN: USERNAME
# ============================================================


async def join_by_username(client, username):
    """Join a public group/channel by @username."""
    username = username.lstrip("@")
    try:
        entity = await client.get_entity(username)
        title = getattr(entity, "title", None) or username
        await client(JoinChannelRequest(channel=entity))
        print(f"  [OK]   Joined: {title} (@{username})")
        return True
    except UserAlreadyParticipantError:
        print(f"  [SKIP] Already in: @{username}")
        return True
    except UsernameNotOccupiedError:
        print(f"  [FAIL] Username @{username} does not exist")
        return False
    except UsernameInvalidError:
        print(f"  [FAIL] Invalid username: @{username}")
        return False
    except ChannelPrivateError:
        print(f"  [FAIL] @{username} is private")
        return False
    except FloodWaitError as e:
        print(f"  [WAIT] Flood limit. Waiting {e.seconds}s...")
        await asyncio.sleep(e.seconds)
        return await join_by_username(client, username)
    except Exception as e:
        print(f"  [FAIL] @{username} error: {e}")
        return False


# ============================================================
# JOIN: CHAT ID (5 fallback methods)
# ============================================================


async def method_resolve_and_join(client, channel_id, chat_id):
    """Method 1: Resolve entity from cache, then join with real access_hash."""
    try:
        entity = await client.get_entity(PeerChannel(channel_id))
        access_hash = entity.access_hash
        title = getattr(entity, "title", None) or str(chat_id)
        await client(JoinChannelRequest(
            channel=InputChannel(channel_id=channel_id, access_hash=access_hash)
        ))
        print(f"  [OK]   Joined: {title} ({chat_id}) [method: resolved]")
        return True
    except Exception:
        return None


async def method_web_lookup_and_join(client, channel_id, chat_id):
    """Method 2: Web lookup username from t.me, then join by username."""
    try:
        username = await asyncio.get_event_loop().run_in_executor(
            None, web_lookup_username, channel_id
        )
        if not username:
            return None
        print(f"         Found public username: @{username}")
        entity = await client.get_entity(username)
        title = getattr(entity, "title", None) or username
        await client(JoinChannelRequest(channel=entity))
        print(f"  [OK]   Joined: {title} ({chat_id}) [method: web lookup @{username}]")
        return True
    except UserAlreadyParticipantError:
        print(f"  [SKIP] Already in: @{username} ({chat_id})")
        return True
    except Exception:
        return None


async def method_join_with_access_hash_zero(client, channel_id, chat_id):
    """Method 3: JoinChannelRequest with access_hash=0."""
    try:
        await client(JoinChannelRequest(
            channel=InputChannel(channel_id=channel_id, access_hash=0)
        ))
        print(f"  [OK]   Joined: {chat_id} [method: hash=0]")
        return True
    except Exception:
        return None


async def method_join_chat(client, channel_id, chat_id):
    """Method 4: client.join_chat() with integer ID."""
    try:
        await client.join_chat(chat_id)
        print(f"  [OK]   Joined: {chat_id} [method: join_chat]")
        return True
    except Exception:
        return None


async def method_input_peer_channel(client, channel_id, chat_id):
    """Method 5: join_chat with InputPeerChannel (access_hash=0)."""
    try:
        peer = InputPeerChannel(channel_id=channel_id, access_hash=0)
        await client.join_chat(peer)
        print(f"  [OK]   Joined: {chat_id} [method: InputPeerChannel]")
        return True
    except Exception:
        return None


async def join_by_chat_id(client, chat_id):
    """Try all 5 methods to join a group by chat ID."""
    channel_id = chat_id_to_channel_id(chat_id)

    methods = [
        method_resolve_and_join,
        method_web_lookup_and_join,
        method_join_with_access_hash_zero,
        method_join_chat,
        method_input_peer_channel,
    ]

    for method in methods:
        try:
            result = await method(client, channel_id, chat_id)
            if result is True:
                return True
        except UserAlreadyParticipantError:
            print(f"  [SKIP] Already in: {chat_id}")
            return True
        except ChatAdminRequiredError:
            print(f"  [FAIL] Admin required (private group): {chat_id}")
            return False
        except ChannelPrivateError:
            print(f"  [FAIL] Private group — needs invite link: {chat_id}")
            return False
        except UserBannedInChannelError:
            print(f"  [FAIL] You are banned from: {chat_id}")
            return False
        except PeerIdInvalidError:
            continue
        except FloodWaitError as e:
            print(f"  [WAIT] Flood limit. Waiting {e.seconds}s...")
            await asyncio.sleep(e.seconds)
            return await join_by_chat_id(client, chat_id)
        except Exception:
            continue

    print(f"  [FAIL] All methods failed for {chat_id}")
    print(f"         This group is private or doesn't exist.")
    print(f"         Try adding its @username or invite link to TARGETS.")
    return False


# ============================================================
# ROUTER + MAIN
# ============================================================


async def join_target(client, target):
    """Route a target to the correct join method."""
    kind = classify_target(target)
    if kind == "invite_link":
        return await join_by_invite_link(client, target)
    elif kind == "username":
        return await join_by_username(client, target)
    else:
        return await join_by_chat_id(client, target)


async def main():
    if not TARGETS:
        print("No targets configured. Add chat IDs, usernames, or invite links to TARGETS.")
        sys.exit(1)

    client = TelegramClient("tg_session", API_ID, API_HASH)
    await client.start(phone=PHONE)

    me = await client.get_me()
    me_name = getattr(me, "first_name", "") or getattr(me, "username", "") or ""
    print(f"\nLogged in as: {me_name} (ID: {me.id})\n")
    print(f"Joining {len(TARGETS)} target(s)...\n")
    print("-" * 60)

    joined = 0
    failed = 0

    for i, target in enumerate(TARGETS, 1):
        kind = classify_target(target)
        print(f"[{i}/{len(TARGETS)}] ({kind}) {target}")
        success = await join_target(client, target)
        if success:
            joined += 1
        else:
            failed += 1

        if i < len(TARGETS):
            await asyncio.sleep(DELAY_BETWEEN_JOINS)

    print("-" * 60)
    print(f"\nDone! Joined: {joined} | Failed: {failed} | Total: {len(TARGETS)}")

    if failed > 0:
        print("\nTIP: For groups that failed, try adding their @username or")
        print("     invite link to the TARGETS list instead of just the chat ID.")

    await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
