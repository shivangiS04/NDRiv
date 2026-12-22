import type { Config } from "tailwindcss";

// "Control Room" design tokens: dark, high-contrast, saffron = the one colour that means "act".
const config: Config = {
  content: ["./components/**/*.{js,ts,jsx,tsx,mdx}", "./app/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        ink: "#0B0E13", surface: "#12171E", raised: "#1A212A", line: "#263040",
        fg: "#E8ECF1", muted: "#8794A6", faint: "#5C6878",
        saffron: "#FF9D2E", rescue: "#34D399", risk: "#FF6B6B", handoff: "#A78BFA", info: "#60C5FF",
      },
      fontFamily: {
        sans: ["var(--font-sans)", "Inter", "ui-sans-serif", "system-ui", "Noto Sans", "Noto Sans Devanagari", "Noto Sans Tamil", "sans-serif"],
        mono: ["var(--font-mono)", "ui-monospace", "SFMono-Regular", "monospace"],
      },
      keyframes: {
        flow: { "0%": { backgroundPosition: "0 0" }, "100%": { backgroundPosition: "24px 0" } },
        ping2: { "0%": { transform: "scale(1)", opacity: ".6" }, "100%": { transform: "scale(2.4)", opacity: "0" } },
        dots: { "0%,80%,100%": { opacity: ".25", transform: "translateY(0)" }, "40%": { opacity: "1", transform: "translateY(-2px)" } },
      },
      animation: { flow: "flow 1.2s linear infinite", ping2: "ping2 1.6s ease-out infinite", dots: "dots 1.2s infinite" },
    },
  },
  plugins: [],
};
export default config;
