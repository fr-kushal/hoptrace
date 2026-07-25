import type { Metadata, Viewport } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import { Providers } from "@/components/providers";
import { Toaster } from "sonner";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
  display: "swap",
});

export const metadata: Metadata = {
  title: {
    default: "HopTrace | Multi-Hop Reasoning Research Platform",
    template: "%s | HopTrace",
  },
  description:
    "Production research platform for multi-hop reasoning hallucination detection, propagation analysis, and selective self-correction. Suitable for academic publication and conference demonstrations.",
  keywords: [
    "multi-hop reasoning",
    "hallucination detection",
    "LLM research",
    "reasoning graphs",
    "AI research platform",
    "NLP",
    "HotpotQA",
    "FEVER",
  ],
  authors: [{ name: "HopTrace Research Team" }],
  openGraph: {
    title: "HopTrace Research Platform",
    description: "Visualize, analyze, and correct multi-hop reasoning hallucinations",
    type: "website",
  },
};

export const viewport: Viewport = {
  themeColor: "#0a7aff",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="dark" suppressHydrationWarning>
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="" />
      </head>
      <body className={`${inter.variable} font-sans antialiased min-h-screen`} suppressHydrationWarning>
        <Providers>
          {children}
          <Toaster
            theme="dark"
            position="bottom-right"
            richColors
            toastOptions={{
              style: {
                background: "rgba(15, 23, 42, 0.95)",
                border: "1px solid rgba(255,255,255,0.1)",
                backdropFilter: "blur(16px)",
              },
            }}
          />
        </Providers>
      </body>
    </html>
  );
}
