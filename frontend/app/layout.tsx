import type { Metadata } from "next";
import AppProviders from "@/components/AppProviders";
import "./globals.css";

export const metadata: Metadata = {
  title: "ЯсноПросто — маркетплейс ИИ-решений",
  description: "Диагностика → подбор исполнителя → пилот → эскроу → подтверждённый кейс",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ru">
      <body>
        <AppProviders>{children}</AppProviders>
      </body>
    </html>
  );
}