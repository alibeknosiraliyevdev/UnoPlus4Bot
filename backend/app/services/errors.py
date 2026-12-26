"""Reasons why a service refuses a request."""

from enum import StrEnum


class RoomErrorCode(StrEnum):
    NOT_FOUND = "room_not_found"
    GAME_NOT_FOUND = "game_not_found"
    GAME_ABORTED = "game_aborted"
    CLOSED = "room_closed"
    PLAYING = "room_playing"
    FULL = "room_full"
    NOT_OWNER = "not_room_owner"
    # The owner removed this user from the room.
    REMOVED = "removed_from_room"
    PLAYER_NOT_FOUND = "player_not_found"
    # Only the current player, after missing a turn, can be voted out.
    PLAYER_STILL_PLAYING = "player_still_playing"
    NOT_ENOUGH_PLAYERS = "not_enough_players"
    NOT_GROUP_MEMBER = "not_group_member"
    MEMBERSHIP_UNKNOWN = "membership_unknown"
    # Not set up on this server, or a quick room.
    NO_VOICE_CHAT = "no_voice_chat"


class RoomError(Exception):
    def __init__(self, code: RoomErrorCode) -> None:
        super().__init__(code.value)
        self.code = code
