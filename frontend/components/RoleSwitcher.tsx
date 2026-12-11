"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const ROLES = [
  { href: "/", label: "Главная" },
  { href: "/customer", label: "ЛПР" },
  { href: "/performer", label: "Исполнитель" },
  { href: "/operator", label: "Оператор" },
];

export default function RoleSwitcher() {
  const pathname = usePathname();

  return (
    <nav>
      <strong>AI Funnel</strong>
      {ROLES.map((r) => {
        const active =
          r.href === "/" ? pathname === "/" : pathname.startsWith(r.href);
        return (
          <Link key={r.href} href={r.href}>
            <button className={active ? "" : "secondary"}>{r.label}</button>
          </Link>
        );
      })}
    </nav>
  );
}
