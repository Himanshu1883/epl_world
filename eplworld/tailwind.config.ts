import type { Config } from "tailwindcss";

export default {
  content: ["./app/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: { plum: "#240d2c", purple: "#5f1f74", gold: "#fdb920" },
    },
  },
} satisfies Config;
