"""Everything the bot says. Messages are plain text, so names need no escaping."""

from collections.abc import Sequence
from datetime import date

from aiogram import types
from aiogram.utils.formatting import Text, TextMention

from app.models import Complaint, GameResult, RoomStatus, User, UserStatistics
from app.services.activity import UZBEK_TIME, ActivityReport
from app.services.audience import AudienceGroup
from app.services.backup import Contents
from app.services.complaints import MAX_COMPLAINT_LENGTH
from app.services.errors import RoomErrorCode
from app.services.rooms import RoomInfo

COMMANDS = {
    "uno": "o'yin xonasini ochish",
    "profile": "mening natijalarim",
    "leaderboard": "eng yaxshi o'yinchilar",
    "rules": "o'yin qoidalari",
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
RULES_BUTTON = "Qoidalar"

# Keep in step with docs/game-rules.md and the Rules screen of the Mini App.
RULES = (
    "UNO qoidalari\n"
    "\n"
    "Maqsad: kartalaringizdan birinchi bo'lib qutulish. 2 tadan 10 tagacha o'yinchi "
    "qatnashadi, har biriga 7 ta karta beriladi.\n"
    "\n"
    "Yurish\n"
    "• Stoldagi karta bilan rangi yoki qiymati bir xil kartani tashlang. Rang tanlash "
    "kartalarini istalgan paytda tashlash mumkin.\n"
    "• Yoki bitta karta oling. U mos kelsa, darhol tashlashingiz yoki o'zingizda "
    "qoldirishingiz mumkin. Mos karta bo'lsa ham, olishingiz mumkin.\n"
    "\n"
    "Maxsus kartalar\n"
    "• O'tkazib yuborish: keyingi o'yinchi navbatini yo'qotadi.\n"
    "• Teskari yo'nalish: navbat aksincha yuradi. Ikki kishida o'tkazib yuborishdek ishlaydi.\n"
    "• +2: keyingi o'yinchi 2 ta karta oladi yoki ustiga +2 yoki +4 tashlaydi.\n"
    "• Rang tanlash: keyingi rangni siz tanlaysiz.\n"
    "• Rang tanlash +4: rangni siz tanlaysiz, keyingi o'yinchi 4 ta karta oladi yoki ustiga "
    "+4 tashlaydi.\n"
    "+2 va +4 lar qo'shilib boradi: javob bera olmagan o'yinchi hammasini oladi va navbatini "
    "yo'qotadi.\n"
    "\n"
    "UNO\n"
    'Oxiridan bitta oldingi kartangizni tashlayotganda "UNO!" tugmasini bosing. Unutsangiz '
    "va boshqalar sizni tutib olsa, 1 ta karta olasiz.\n"
    "\n"
    "Vaqt\n"
    "• Har bir yurishga 20 soniya beriladi. Ulgurmasangiz, bitta karta olasiz va navbat o'tadi.\n"
    "• Ketma-ket 3 marta yurmagan o'yinchi chiqariladi. Navbatini o'tkazib yuborgan "
    "o'yinchini boshqalar ovoz berib ham chiqarishi mumkin.\n"
    "• O'yindan chiqib ketish mag'lubiyat hisoblanadi.\n"
    "\n"
    "O'yin oxiri\n"
    "• Kartasi birinchi tugagan o'yinchi g'olib bo'ladi. Qolganlar bitta o'yinchi qolguncha "
    "keyingi o'rinlar uchun o'ynaydi.\n"
    "• G'olib boshqalar qo'lida qolgan kartalar ochkosini oladi: raqamli karta o'z raqamicha, "
    "maxsus kartalar 20, rang tanlash kartalari 50 ochko.\n"
    "• Ikkinchi bo'lib kartasi tugagan o'yinchi g'olib ochkosining yarmini, uchinchisi choragini "
    "oladi. Qolganlar va oxirgi o'yinchi ochko olmaydi."
)
CANCEL_BUTTON = "Bekor qilish"
WRITE_COMPLAINT = "Shikoyatingizni bitta xabarda yozing. U adminga yuboriladi."
COMPLAINT_NOT_TEXT = "Iltimos, shikoyatni matn ko'rinishida yozing."
COMPLAINT_TOO_LONG = f"Xabar juda uzun. {MAX_COMPLAINT_LENGTH} ta belgidan oshirmay yozing."
COMPLAINT_ACCEPTED = "Shikoyatingiz qabul qilindi. Rahmat!"
COMPLAINT_CANCELLED = "Bekor qilindi."
TOO_MANY_COMPLAINTS = "Siz ko'p shikoyat yubordingiz. Bir soatdan keyin qayta urinib ko'ring."
COMPLAIN_IN_PRIVATE = "Shikoyat yuborish uchun menga shaxsiy chatda yozing."
NO_COMPLAINTS = "Hali shikoyat yo'q."
# Only the admin sees these in the menu.
ADMIN_COMMANDS = {
    "stats": "kunlik statistika",
    "users": "kimlar Start bosgan, kimlar faqat Mini App'ga kirgan",
    "broadcast": "hammaga xabar yuborish",
    "complaints": "oxirgi shikoyatlar",
}
ADMIN_HELP = "\n\nSiz adminsiz:\n" + "\n".join(
    f"/{name} - {text}" for name, text in ADMIN_COMMANDS.items()
)

BACKUP_TOO_LARGE = (
    "Bazaning bugungi nusxasi juda katta, Telegram uni qabul qilmaydi. Nusxani boshqa joyda "
    "saqlash kerak."
)
STATS_BUTTON = "Statistikani ochish"
PEOPLE_BUTTON = "Ro'yxatni ochish"
SEND_BUTTON = "Yuborish"
WRITE_BROADCAST = (
    "Hammaga yuboriladigan xabarni yozing. Rasm, video yoki fayl ham bo'ladi. "
    "Yuborishdan oldin yana bir bor so'rayman."
)
NO_RECIPIENTS = "Xabar yuboradigan odam hali yo'q."
BROADCAST_STARTED = "Yuborilmoqda. Tugagach, natijasini yozaman."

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
    username = f"@{user.username}, " if user.username else ""
    time = complaint.created_at.astimezone(UZBEK_TIME)
    return (
        f"Shikoyat №{complaint.id}, {time:%d.%m.%Y %H:%M}\n"
        f"Kimdan: {user.full_name} ({username}ID {user.telegram_id})\n\n{complaint.text}"
    )


def game_finished(standings: Sequence[tuple[User, GameResult]], can_replay: bool) -> str:
    """`standings` has the winner first."""
    winner, result = standings[0]
    lines = [
        f"{r.placement}. {user.first_name}" + (f" (+{r.score} ochko)" if r.score else "")
        for user, r in standings
    ]
    return "\n".join(
        [
            f"O'yin tugadi! G'olib: {winner.first_name} (+{result.score} ochko)",
            "",
            *lines,
            *([] if can_replay else ["", NEW_GAME]),
        ]
    )


def audience(counts: dict[AudienceGroup, int]) -> str:
    return (
        f"Botda Start bosganlar: {counts[AudienceGroup.STARTED]}\n"
        f"Faqat Mini App'ga kirganlar: {counts[AudienceGroup.ONLY_APP]}\n"
        f"Boshqalar: {counts[AudienceGroup.OTHERS]}"
    )


def profile_link(user: User) -> Text:
    person = types.User(id=user.telegram_id, is_bot=False, first_name=user.first_name)
    return Text(
        TextMention(user.full_name, user=person),
        f"\nID {user.telegram_id}\n\n"
        "Profilini ochish uchun ismini bosing. Bosilmasa, bu odam profilini yopib qo'ygan.",
    )


def backup(day: date, contents: Contents) -> str:
    return (
        f"Bazaning nusxasi, {day:%d.%m.%Y}\n"
        f"Foydalanuvchilar: {contents.count('users')}, o'yinlar: {contents.count('games')}\n\n"
        "Fayl shifrlangan va faqat BACKUP_PASSWORD paroli bilan ochiladi."
    )


def confirm_broadcast(count: int) -> str:
    return (
        f'Shu xabar {count} kishiga yuboriladi. Yuborish uchun "{SEND_BUTTON}" tugmasini bosing. '
        "Boshqa xabar yozsangiz, o'shani yuboraman."
    )


def broadcast_done(sent: int, failed: int) -> str:
    text = f"Xabar {sent} kishiga yetib bordi."
    if failed:
        text += (
            f"\n{failed} kishiga yetmadi: ular botni bloklagan yoki botda Start bosmagan "
            "(faqat Mini App'ni ochgan)."
        )
    return text


def activity_report(report: ActivityReport, *, daily: bool = False, with_days: bool = True) -> str:
    """Today, or yesterday in the morning report.

    Then the days before it, unless a button to the Mini App shows them better.
    """
    if not with_days:
        last = report.days[0]
        return (
            f"{'Kunlik hisobot, kecha' if daily else 'Statistika, bugun'} ({last.day:%d.%m})\n\n"
            f"Faol odamlar: {last.active}\nYangi odamlar: {last.new}\nO'yinlar: {last.games}"
        )
    lines = []
    for n, counts in enumerate(report.days):
        day = (
            f"{'Kecha' if daily else 'Bugun'}, {counts.day:%d.%m}"
            if n == 0
            else f"{counts.day:%d.%m}"
        )
        lines.append(f"{day}: faol {counts.active}, yangi {counts.new}, o'yin {counts.games}")
    title = "Kunlik hisobot" if daily else "Statistika"
    return "\n".join(
        [
            f"{title}, O'zbekiston vaqti bilan",
            "",
            *lines,
            "",
            f"{len(report.days)} kunda faol bo'lganlar: {report.active}",
            f"Jami foydalanuvchilar: {report.users}",
            "",
            "Faol: botga yozgan yoki Mini App'ni ochgan. "
            "\nYangi: birinchi marta kelgan. "
            "\nO'yin: boshlangan o'yinlar.",
        ]
    )
