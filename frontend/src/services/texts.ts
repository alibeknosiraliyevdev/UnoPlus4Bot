import type { Card, Color } from "../types/api";
import { ApiError, ConnectionError } from "./api";

export const COLOR_NAMES: Record<Color, string> = {
  red: "Qizil",
  blue: "Ko'k",
  green: "Yashil",
  yellow: "Sariq",
};

const VALUE_NAMES: Record<string, string> = {
  skip: "o'tkazib yuborish",
  reverse: "teskari yo'nalish",
  draw_two: "+2",
  wild: "Rang tanlash",
  wild_draw_four: "Rang tanlash +4",
};

export function cardName(card: Card): string {
  const value = VALUE_NAMES[card.value] ?? card.value;
  return card.color ? `${COLOR_NAMES[card.color]} ${value}` : value;
}

const ERRORS: Record<string, string> = {
  room_not_found: "Xona topilmadi yoki siz endi bu xonada emassiz.",
  room_closed: "Bu xona yopilgan.",
  room_playing: "Bu xonada o'yin allaqachon boshlangan.",
  room_full: "Bu xonada bo'sh joy qolmagan.",
  not_group_member: "Bu xona faqat guruh a'zolari uchun. Avval guruhga qo'shiling.",
  membership_unknown:
    "Guruh a'zosi ekaningizni tekshirib bo'lmadi. Keyinroq urinib ko'ring yoki guruh egasi botni admin qilsin.",
  not_room_owner: "Buni faqat xona egasi qila oladi.",
  removed_from_room: "Xona egasi sizni bu xonadan chiqardi.",
  player_not_found: "Bu o'yinchi xonada yo'q.",
  not_enough_players: "Boshlash uchun kamida 2 o'yinchi kerak.",
  game_not_found:
    "Siz endi bu o'yinda emassiz. Uzoq yurmagan o'yinchi o'yindan chiqariladi: ketma-ket 3 marta yurmasa yoki boshqalar ovoz bersa.",
  player_still_playing: "Bu o'yinchi o'ynayapti, uni chiqarib bo'lmaydi.",
  game_finished: "O'yin tugagan.",
  game_aborted: "Hech kim yurmagani uchun o'yin to'xtatildi.",
  not_your_turn: "Navbat sizda emas.",
  wrong_phase: "Hozir bunday yurib bo'lmaydi.",
  card_not_playable: "Bu karta mos kelmaydi.",
  only_drawn_card: "Faqat hozir olgan kartangizni tashlay olasiz.",
  cannot_call_uno: "UNO deyish uchun qo'lingizda 2 ta karta qolishi kerak.",
  nobody_to_catch: "Kech qoldingiz, tutib bo'lmadi.",
  no_voice_chat: "Bu xonada ovozli chat yo'q.",
  too_many_complaints: "Siz ko'p shikoyat yubordingiz. Bir soatdan keyin urinib ko'ring.",
  too_many_messages: "Juda tez yozyapsiz. Bir necha soniyadan keyin urinib ko'ring.",
  forbidden: "Bu sahifa faqat admin uchun.",
  link_not_sent: "Bot sizga yoza olmadi. Botda Start bosganingizni tekshiring.",
  unauthorized: "Seans tugadi. Ilovani yopib, Telegram'dan qayta oching.",
};

const MICROPHONE_ERRORS: Record<string, string> = {
  NotAllowedError: "Mikrofonga ruxsat berilmadi. Telefon sozlamalarida Telegram uchun mikrofonni yoqing.",
  NotFoundError: "Mikrofon topilmadi.",
  NotReadableError: "Mikrofon band. Qo'ng'iroq yoki boshqa ilovani yoping.",
};

/** Without a microphone the player can still listen. */
export function microphoneErrorText(error: unknown): string {
  const known = MICROPHONE_ERRORS[(error as Error | undefined)?.name ?? ""];
  return `${known ?? "Mikrofonni yoqib bo'lmadi."} Hozircha faqat eshitasiz.`;
}

export function errorText(error: unknown): string {
  if (error instanceof ConnectionError) return "Serverga ulanib bo'lmadi. Internetni tekshiring.";
  const known = error instanceof ApiError ? ERRORS[error.code] : undefined;
  return known ?? "Kutilmagan xato. Birozdan keyin qayta urinib ko'ring.";
}
