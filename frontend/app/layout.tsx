import type { Metadata } from "next";
import { GeistSans } from "geist/font/sans";
import { GeistMono } from "geist/font/mono";
import "./globals.css";
import { AppShell } from "@/components/app-shell";
import { ConversationsProvider } from "@/lib/conversations";
import { ModelsProvider } from "@/lib/models";

// Fonts are bundled from the "geist" npm package, so building needs no access to Google Fonts
// (works on offline lab machines).
const geistSans = GeistSans;
const geistMono = GeistMono;

export const metadata: Metadata = {
  title: "Nerve",
  description: "Chat with your Pydantic AI agents",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="min-h-full">
        <ConversationsProvider>
          <ModelsProvider>
            <AppShell />
            {children}
          </ModelsProvider>
        </ConversationsProvider>
      </body>
    </html>
  );
}
