import type { Metadata } from "next";
import { cookies } from "next/headers";
import AppProviders from "@/components/AppProviders";
import { COLOR_MODE_BOOT_SCRIPT, COLOR_MODE_COOKIE, parseColorMode, type ColorMode } from "@/lib/colorMode";
import "./globals.css";

export const metadata: Metadata = {
  title: "ЯсноПросто — маркетплейс ИИ-решений",
  description: "Диагностика → подбор исполнителя → внедрение → подтверждённый кейс",
};

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  // Тема приходит из cookie: сервер и клиент рендерят одну и ту же схему, поэтому
  // гидратация не «замораживает» светлые className'ы при тёмной теме.
  const cookieStore = await cookies();
  const mode: ColorMode = parseColorMode(cookieStore.get(COLOR_MODE_COOKIE)?.value) ?? "light";

  return (
    // data-theme правит COLOR_MODE_BOOT_SCRIPT до первой отрисовки — это ожидаемое расхождение.
    <html lang="ru" data-theme={mode} suppressHydrationWarning>
      <body>
        <script dangerouslySetInnerHTML={{ __html: COLOR_MODE_BOOT_SCRIPT }} />
        <AppProviders initialMode={mode}>{children}</AppProviders>
      </body>
    </html>
  );
}
