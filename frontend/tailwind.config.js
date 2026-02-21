/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        primary: "#1F4E79",
        "primary-light": "#2E75B6",
        secondary: "#2E75B6",
        success: "#52C41A",
        warning: "#FAAD14",
        danger: "#FF4D4F",
        "bg-main": "#F5F5F5",
      },
    },
  },
  plugins: [],
  corePlugins: {
    preflight: false,
  },
};
