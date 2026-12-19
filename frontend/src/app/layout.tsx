import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Andaaz Se: Cooking Audio & Video to Structured Recipe",
  description:
    "Convert spoken Hinglish cooking clips into timestamped recipes with gram ranges, confidence scores, and visual cues.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="bg-[#F3F1EC] text-[#111312] font-sans antialiased">
        {children}
      </body>
    </html>
  );
}
