"""Everything the bot says. Messages are plain text, so names need no escaping."""

from collections.abc import Sequence
from datetime import timedelta, timezone

from app.models import Complaint, GameResult, RoomStatus, User, UserStatistics
from app.services.complaints import MAX_COMPLAINT_LENGTH
from app.services.errors import RoomErrorCode
from app.services.rooms import RoomInfo

_UZBEK_TIME = timezone(timedelta(hours=5))

COMMANDS = {
    "uno": "o'yin xonasini ochish",
    "profile": "mening natijalarim",
    "leaderboard": "eng yaxshi o'yinchilar",
    "complaint": "adminga shikoyat yuborish",
    "help": "yordam",
}
_COMMAND_LIST = "\n".join(f"/{name} - {text}" for name, text in COMMANDS.items())

START = (
    "Salom! Men UNO botiman. Do'stlaringiz bilan o'ynash uchun /uno buyrug'ini yuboring.\n\n"
    + _COMMAND_LIST
)
HELP = (
    _COMMAND_LIST
    + "\n\nShaxsiy o'yin: shu yerda /uno yuboring va havolani do'stlaringizga ulashing."
    + "\nGuruhda o'yin: meni guruhga qo'shing va o'sha yerda /uno yuboring."
    + "\n\nO'yinda 2 tadan 10 tagacha o'yinchi qatnashadi."
)
ANONYMOUS = "Anonim admin o'ynay olmaydi. Iltimos, o'z nomingizdan yozing."
ERROR = "Xatolik yuz berdi. Birozdan keyin qayta urinib ko'ring."
NO_LEADERS = "Hali hech kim o'yinni tugatmagan. Birinchi bo'ling!"
NEW_GAME = "Yangi o'yin uchun /uno yuboring."
GAME_ABORTED = f"O'yin to'xtatildi, chunki hech kim yurmadi.\n\n{NEW_GAME}"
INVITATION = "Men bilan UNO o'ynang!"
SHARE_BUTTON = "Do'stlarni taklif qilish"
JOIN_BUTTON = "O'yinga qo'shilish"
PLAY_BUTTON = "O'yinni ochish"
PLAY_AGAIN_BUTTON = "Qayta o'ynash"
MENU_BUTTON = "O'ynash"

COMPLAINT_BUTTON = "Shikoyatlar"
CANCEL_BUTTON = "Bekor qilish"
WRITE_COMPLAINT = "Shikoyatingizni bitta xabarda yozing. U adminga yuboriladi."
COMPLAINT_NOT_TEXT = "Iltimos, shikoyatni matn ko'rinishida yozing."
COMPLAINT_TOO_LONG = f"Xabar juda uzun. {MAX_COMPLAINT_LENGTH} ta belgidan oshirmay yozing."
COMPLAINT_ACCEPTED = "Shikoyatingiz qabul qilindi. Rahmat!"
COMPLAINT_CANCELLED = "Bekor qilindi."
TOO_MANY_COMPLAINTS = "Siz ko'p shikoyat yubordingiz. Bir soatdan keyin qayta urinib ko'ring."
COMPLAIN_IN_PRIVATE = "Shikoyat yuborish uchun menga shaxsiy chatda yozing."
NO_COMPLAINTS = "Hali shikoyat yo'q."
ADMIN_HELP = "\n\nSiz adminsiz:\n/complaints - oxirgi shikoyatlar"

JOIN_ERRORS = {
    RoomErrorCode.NOT_FOUND: "Bunday xona topilmadi. Havola eskirgan bo'lishi mumkin.",
    RoomErrorCode.CLOSED: "Bu xona yopilgan.",
    RoomErrorCode.PLAYING: "Bu xonada o'yin allaqachon boshlangan.",
    RoomErrorCode.FULL: "Bu xonada bo'sh joy qolmagan.",
    RoomErrorCode.REMOVED: "Xona egasi sizni bu xonadan chiqargan.",
    RoomErrorCode.NOT_GROUP_MEMBER: (
        "Bu xona faqat guruh a'zolari uchun. Avval guruhga qo'shiling."
    ),
    RoomErrorCode.MEMBERSHIP_UNKNOWN: (
        "Guruh a'zosi ekaningizni tekshirib bo'lmadi. Birozdan keyin qayta urinib ko'ring. "
        "Yordam bermasa, guruh egasi botni admin qilsin."
    ),
}


def _players(info: RoomInfo) -> str:
    return f"O'yinchilar: {info.player_count}/{info.room.max_players}"


def private_room(info: RoomInfo, link: str) -> str:
    return (
        f"Xonangiz tayyor. Kodi: {info.code}\n{_players(info)}\n\n"
        f"Do'stlaringizga shu havolani yuboring:\n{link}"
    )


def group_room(info: RoomInfo) -> str:
    if info.room.status is RoomStatus.PLAYING:
        return f"Hozir o'yin ketmoqda. {_players(info)}"
    return f"UNO xonasi ochiq. Kodi: {info.code}\n{_players(info)}"


def game_started(players: Sequence[User]) -> str:
    return f"O'yin boshlandi! Omad!\nO'ynayotganlar: {', '.join(p.first_name for p in players)}"


def joined(info: RoomInfo, is_new: bool) -> str:
    first = "Siz xonaga qo'shildingiz." if is_new else "Siz allaqachon shu xonadasiz."
    return f"{first} Kodi: {info.code}\n{_players(info)}"


def player_joined(user: User, info: RoomInfo) -> str:
    return f"{user.first_name} xonaga qo'shildi. {_players(info)}"


def profile(user: User, stats: UserStatistics) -> str:
    rate = round(100 * stats.wins / stats.games_played) if stats.games_played else 0
    return (
        f"{user.first_name}\n\n"
        f"O'yinlar: {stats.games_played}\n"
        f"G'alabalar: {stats.wins} ({rate}%)\n"
        f"Mag'lubiyatlar: {stats.games_played - stats.wins}\n"
        f"Ochko: {stats.total_score}"
    )


def leaderboard(rows: Sequence[tuple[User, UserStatistics]]) -> str:
    lines = [
        f"{place}. {user.first_name}: {stats.wins} g'alaba, {stats.total_score} ochko"
        for place, (user, stats) in enumerate(rows, start=1)
    ]
    return "\n".join(["Eng yaxshi o'yinchilar", "", *lines])


def complaint(complaint: Complaint, user: User) -> str:
    """What the admin sees."""
    name = " ".join(filter(None, [user.first_name, user.last_name]))
    username = f"@{user.username}, " if user.username else ""
    time = complaint.created_at.astimezone(_UZBEK_TIME)
    return (
        f"Shikoyat №{complaint.id}, {time:%d.%m.%Y %H:%M}\n"
        f"Kimdan: {name} ({username}ID {user.telegram_id})\n\n{complaint.text}"
    )


def game_finished(standings: Sequence[tuple[User, GameResult]], can_replay: bool) -> str:
    """`standings` has the winner first."""
    winner, result = standings[0]
    lines = [f"{r.placement}. {user.first_name}" for user, r in standings]
    return "\n".join(
        [
            f"O'yin tugadi! G'olib: {winner.first_name} (+{result.score} ochko)",
            "",
            *lines,
            *([] if can_replay else ["", NEW_GAME]),
        ]
    )
