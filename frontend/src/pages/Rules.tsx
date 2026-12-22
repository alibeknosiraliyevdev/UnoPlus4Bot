import type { ReactNode } from "react";

import { Card } from "../components/Card";
import { Page } from "../components/Page";
import { useApp } from "../store/app";
import type { Card as CardData } from "../types/api";

// Keep in step with docs/game-rules.md and the RULES text of the bot.

const SPECIAL: [CardData, string][] = [
  [{ id: 1, value: "skip", color: "red" }, "Keyingi o'yinchi navbatini yo'qotadi."],
  [
    { id: 2, value: "reverse", color: "blue" },
    "Navbat aksincha yuradi. Ikki kishida o'tkazib yuborishdek ishlaydi.",
  ],
  [
    { id: 3, value: "draw_two", color: "green" },
    "Keyingi o'yinchi 2 ta karta oladi yoki ustiga +2 yoki +4 tashlaydi.",
  ],
  [{ id: 4, value: "wild", color: null }, "Keyingi rangni siz tanlaysiz."],
  [
    { id: 5, value: "wild_draw_four", color: null },
    "Rangni siz tanlaysiz, keyingi o'yinchi 4 ta karta oladi yoki ustiga +4 tashlaydi.",
  ],
];

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-2">
      <h2 className="font-display text-lg">{title}</h2>
      {children}
    </section>
  );
}

function Points({ items }: { items: string[] }) {
  return (
    <ul className="flex list-disc flex-col gap-1.5 pl-5 marker:text-muted">
      {items.map((item) => (
        <li key={item}>{item}</li>
      ))}
    </ul>
  );
}

export function Rules() {
  const go = useApp((state) => state.go);
  return (
    <Page title="Qoidalar" onBack={() => go({ name: "home" })}>
      <p>
        Kartalaringizdan birinchi bo'lib qutuling. 2 tadan 10 tagacha o'yinchi qatnashadi, har
        biriga 7 ta karta beriladi.
      </p>
      <Section title="Yurish">
        <Points
          items={[
            "Stoldagi karta bilan rangi yoki qiymati bir xil kartani tashlang. Rang tanlash kartalarini istalgan paytda tashlash mumkin.",
            "Yoki bitta karta oling. U mos kelsa, darhol tashlashingiz yoki o'zingizda qoldirishingiz mumkin. Mos karta bo'lsa ham, olishingiz mumkin.",
          ]}
        />
      </Section>
      <Section title="Maxsus kartalar">
        <ul className="flex flex-col gap-3 [--card-width:2.75rem]">
          {SPECIAL.map(([card, text]) => (
            <li key={card.id} className="flex items-center gap-3">
              <Card card={card} />
              <p>{text}</p>
            </li>
          ))}
        </ul>
        <p className="text-muted">
          +2 va +4 lar qo'shilib boradi: javob bera olmagan o'yinchi hammasini oladi va navbatini
          yo'qotadi.
        </p>
      </Section>
      <Section title="UNO">
        <p>
          Oxiridan bitta oldingi kartangizni tashlayotganda "UNO!" tugmasini bosing. Unutsangiz va
          boshqalar sizni tutib olsa, 1 ta karta olasiz.
        </p>
      </Section>
      <Section title="Vaqt">
        <Points
          items={[
            "Har bir yurishga 30 soniya beriladi. Ulgurmasangiz, bitta karta olasiz va navbat o'tadi.",
            "Ketma-ket 3 marta yurmagan o'yinchi chiqariladi. Navbatini o'tkazib yuborgan o'yinchini boshqalar ovoz berib ham chiqarishi mumkin.",
            "O'yindan chiqib ketish mag'lubiyat hisoblanadi.",
          ]}
        />
      </Section>
      <Section title="O'yin oxiri">
        <Points
          items={[
            "Kartasi birinchi tugagan o'yinchi g'olib bo'ladi. Qolganlar bitta o'yinchi qolguncha keyingi o'rinlar uchun o'ynaydi.",
            "G'olib boshqalar qo'lida qolgan kartalar ochkosini oladi: raqamli karta o'z raqamicha, maxsus kartalar 20, rang tanlash kartalari 50 ochko.",
            "Ikkinchi bo'lib kartasi tugagan o'yinchi g'olib ochkosining yarmini, uchinchisi choragini oladi. Qolganlar va oxirgi o'yinchi ochko olmaydi.",
          ]}
        />
      </Section>
    </Page>
  );
}
