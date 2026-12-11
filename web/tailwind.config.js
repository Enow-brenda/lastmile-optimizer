/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: { 50: "#eef7f6", 100: "#d6ecea", 500: "#1f8a7a", 600: "#177367", 700: "#135c53", 900: "#0c2f2b" },
        ink: "#10211f",
      },
    },
  },
  plugins: [],
};
