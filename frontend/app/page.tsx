import Link from "next/link";

const PERSONAS = [
  { href: "/customer", title: "ЛПР (Заказчик)", desc: "Диагностики, подборки, песочница, эскроу" },
  { href: "/performer", title: "Исполнитель / Наставник + Стажёр", desc: "Лиды, отклики, портфолио" },
  { href: "/operator", title: "Оператор", desc: "Воронка, события, споры" },
];

export default function Home() {
  return (
    <main>
      <h1>Каталог ИИ-решений → управляемая воронка</h1>
      <p className="muted">Выберите роль, чтобы войти в кабинет.</p>
      <div className="grid" style={{ marginTop: 24 }}>
        {PERSONAS.map((p) => (
          <Link key={p.href} href={p.href}>
            <div className="card">
              <h2>{p.title}</h2>
              <p className="muted">{p.desc}</p>
            </div>
          </Link>
        ))}
      </div>
    </main>
  );
}
