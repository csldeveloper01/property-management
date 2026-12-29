/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        enterprise: {
          bg: "#F5F7FA",
          surface: "#FFFFFF",
          sidebar: "#172B45",
          sidebarHover: "#20395A",
          primary: "#285B91",
          primaryHover: "#1F4874",
          accent: "#3B82C4",
          text: "#1E293B",
          muted: "#64748B",
          border: "#E2E8F0",
          success: "#15803D",
          warning: "#D97706",
          danger: "#DC2626",
        },
        navy: {
          50: "#EEF4FA",
          100: "#D5E4F2",
          200: "#ABC8E5",
          500: "#3B82C4",
          600: "#285B91",
          700: "#285B91",
          800: "#1F4874",
          900: "#172B45",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "Segoe UI", "Roboto", "sans-serif"],
      },
    },
  },
  plugins: [],
};
