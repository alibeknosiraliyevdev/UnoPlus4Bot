from uuid import UUID

from aiogram import Bot
from fastapi import APIRouter, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import AppSettings, CurrentUser, Db, TelegramBot
from app.api.v1.games import describe_game
from app.bot.services.links import invitation_link
from app.bot.services.membership import join_by_code
from app.bot.services.notifications import notify_player_joined
from app.models import GameRoom, User
from app.repositories import rooms as queries
from app.schemas.chat import MessageOut, NewMessage
from app.schemas.games import GameOut, seconds_until
from app.schemas.rooms import JoinRoom, RemovePlayer, Room, RoomPlayer, RoomPreview
from app.schemas.users import PublicUser
from app.schemas.voice import VoiceAccess
from app.services import rooms
from app.services.chat import get_room_messages, send_room_message
from app.services.errors import RoomError, RoomErrorCode
from app.services.games import start_game
from app.services.livekit import end_access
from app.services.voice import give_access

router = APIRouter(prefix="/rooms", tags=["rooms"])


async def describe_room(db: AsyncSession, bot: Bot, room: GameRoom) -> Room:
    code = await queries.get_code(db, room)
    game = await queries.find_active_game(db, room)
    return Room(
        id=room.id,
        mode=room.mode,
        status=room.status,
        owner_id=room.owner_id,
        max_players=room.max_players,
        code=code,
        invitation_link=await invitation_link(bot, code),
        players=[
            RoomPlayer(**PublicUser.of(user).model_dump(), seat=member.seat)
            for member, user in await queries.get_members(db, room)
        ],
        active_game_id=game.id if game else None,
        starts_in=seconds_until(room.starts_at),
        messages=[
            MessageOut(id=m.id, user_id=user.id, name=PublicUser.of(user).name, text=m.text)
            for m, user in await get_room_messages(db, room.id)
        ],
    )


@router.post("")
async def open_room(user: CurrentUser, db: Db, bot: TelegramBot) -> Room:
    """Create a private room, or return the one the user already has open.

    Group rooms are created with /uno in the group.
    """
    info = await rooms.open_private_room(db, user.id)
    return await describe_room(db, bot, info.room)


@router.post("/quick")
async def quick_play(user: CurrentUser, db: Db, bot: TelegramBot) -> Room:
    """Join other people who want to play now. The game starts 15 seconds after two have come.

    Stay connected to the room's WebSocket while waiting, or the seat is given up.
    """
    info = await rooms.quick_play(db, user.id)
    return await describe_room(db, bot, info.room)


@router.get("")
async def my_rooms(user: CurrentUser, db: Db, bot: TelegramBot) -> list[Room]:
    """Rooms the user is in, so that they can return to them."""
    return [
        await describe_room(db, bot, room) for room in await queries.get_user_rooms(db, user.id)
    ]


@router.get("/by-code/{code}")
async def preview_room(code: str, _: CurrentUser, db: Db) -> RoomPreview:
    """Find a room by its invitation code, to show it and learn its ID before joining."""
    room = await rooms.find_room(db, code)
    return RoomPreview(
        id=room.id,
        mode=room.mode,
        status=room.status,
        owner=PublicUser.of(await db.get_one(User, room.owner_id)),
        player_count=len(await queries.get_taken_seats(db, room)),
        max_players=room.max_players,
    )


@router.get("/{room_id}")
async def get_room(room_id: UUID, user: CurrentUser, db: Db, bot: TelegramBot) -> Room:
    return await describe_room(db, bot, await rooms.get_room(db, room_id, user.id))


@router.post("/{room_id}/join")
async def join_room(
    room_id: UUID,
    body: JoinRoom,
    user: CurrentUser,
    db: Db,
    bot: TelegramBot,
    background: BackgroundTasks,
) -> Room:
    """Take a seat. Rooms of a Telegram group are only for its members."""
    info = await join_by_code(db, bot, user, body.code)
    if info.room.id != room_id:
        raise RoomError(RoomErrorCode.NOT_FOUND)  # also undoes the join
    if info.is_new:
        owner = await db.get_one(User, info.room.owner_id)
        background.add_task(notify_player_joined, bot, info, user, owner)
    return await describe_room(db, bot, info.room)


@router.post("/{room_id}/leave", status_code=204)
async def leave_room(
    room_id: UUID,
    user: CurrentUser,
    db: Db,
    settings: AppSettings,
    background: BackgroundTasks,
) -> None:
    """Leave the room. During a game this also forfeits the game."""
    await rooms.leave_room(db, room_id, user.id)
    background.add_task(end_access, settings.voice_server, room_id, user.id)


@router.post("/{room_id}/remove", status_code=204)
async def remove_player(
    room_id: UUID,
    body: RemovePlayer,
    user: CurrentUser,
    db: Db,
    settings: AppSettings,
    background: BackgroundTasks,
) -> None:
    """Send a player away. Only the owner can, while no game is on, and not in quick rooms.

    The player cannot join this room again.
    """
    await rooms.remove_player(db, room_id, user.id, body.user_id)
    background.add_task(end_access, settings.voice_server, room_id, body.user_id)


@router.post("/{room_id}/voice")
async def join_voice_chat(
    room_id: UUID, user: CurrentUser, db: Db, settings: AppSettings
) -> VoiceAccess:
    """Get into the voice chat of a private or group room, before, during and after games."""
    server = settings.voice_server
    token = await give_access(db, server, room_id, user.id)
    assert server  # or there would be no access
    return VoiceAccess(url=server.url, token=token)


@router.post("/{room_id}/messages", status_code=204)
async def write_message(room_id: UUID, body: NewMessage, user: CurrentUser, db: Db) -> None:
    """Write to the others while waiting for the game. At most 5 messages in 10 seconds."""
    await send_room_message(db, room_id, user.id, body.text)


@router.post("/{room_id}/start")
async def start(room_id: UUID, user: CurrentUser, db: Db) -> GameOut:
    """Start a game with everyone in the room. In private rooms only the owner can do this."""
    return await describe_game(db, await start_game(db, room_id, user.id), user.id)
