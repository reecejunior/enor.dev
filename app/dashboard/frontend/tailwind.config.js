/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ground: "#0C1117",
        surface: "#151C24",
        surface2: "#1B242E",
        hair: "#232D38",
        ink: "#E6EBF0",
        muted: "#8B97A5",
        accent: "#4C8DFF",
        ok: "#3FB27F",
        warn: "#E0A23C",
        crit: "#E5544B",
      },
      fontFamily: {
        sans: ["ui-sans-serif", "-apple-system", "Segoe UI", "Roboto", "Helvetica", "Arial", "sans-serif"],
        mono: ["ui-monospace", "SFMono-Regular", "SF Mono", "Cascadia Code", "Consolas", "monospace"],
      },
    },
  },
  plugins: [],
};
