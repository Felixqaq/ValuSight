import type { Metadata } from "next";
import Script from "next/script";

import "@fontsource/inter/400.css";
import "@fontsource/inter/500.css";
import "@fontsource/inter/600.css";
import "@fontsource/inter/700.css";
import "@fontsource/manrope/500.css";
import "@fontsource/manrope/700.css";
import "@fontsource/manrope/800.css";

import { Sidebar } from "@/components/layout/sidebar";
import { TopBar } from "@/components/layout/top-bar";
import { getScreenerData } from "@/lib/data";

import "./globals.css";

export const metadata: Metadata = {
  title: "Value Intel",
  description: "Institutional-grade deep value screener terminal.",
};

const themeInitScript = `
  (() => {
    const storageKey = "value-intel-theme";
    const stored = window.localStorage.getItem(storageKey);
    const prefersDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
    const isDark = stored ? stored === "dark" : prefersDark;
    document.documentElement.classList.toggle("dark", isDark);
  })();
`;

export default async function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  const data = await getScreenerData();

  return (
    <html lang="zh-Hant" suppressHydrationWarning>
      <head>
        <Script id="theme-init" strategy="beforeInteractive">
          {themeInitScript}
        </Script>
      </head>
      <body className="min-h-screen bg-background text-foreground">
        <Sidebar />
        <TopBar meta={data.meta} />
        <div className="min-h-screen pl-0 lg:pl-64">
          <main className="min-h-screen pt-16">
            <div className="mx-auto max-w-[1024px] px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
              {children}
            </div>
          </main>
        </div>
      </body>
    </html>
  );
}
