import type { Metadata } from "next";
import RoleSwitcher from "@/components/RoleSwitcher";
import "./globals.css";

export const metadata: Metadata = {
  title: "AI Funnel",
  description: "Каталог ИИ-решений → управляемая воронка",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ru">
      <body>
        <RoleSwitcher />
        {children}
      </body>
    </html>
  );
}
