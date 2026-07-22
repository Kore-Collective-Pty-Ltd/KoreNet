/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        kore: {
          bg: '#0b1020',
          card: '#121a30',
          accent: '#3b82f6',
          danger: '#ef4444',
          warn: '#f59e0b',
          ok: '#22c55e',
        },
      },
    },
  },
  plugins: [],
};
