import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "SparkX : Pinch-to-Gram",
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
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link
          rel="preconnect"
          href="https://fonts.gstatic.com"
          crossOrigin="anonymous"
        />
        <link
          rel="stylesheet"
          href="https://fonts.googleapis.com/css2?family=Noto+Sans+Devanagari:wght@400;500;600;700&display=swap"
        />
      </head>
      <body className="bg-[#F3F1EC] text-[#111312] font-sans antialiased">
        {children}
      </body>
    </html>
  );
}
