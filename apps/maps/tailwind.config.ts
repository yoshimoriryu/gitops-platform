import type { Config } from 'tailwindcss'

export default {
  content: ['./app/**/*.{ts,tsx}', './components/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        sqe: {
          blue: '#5B8DF5',
          purple: '#C060E0',
          navy: '#0B0F1E',
          card: '#111827',
          border: 'rgba(255,255,255,0.08)',
        },
      },
      backgroundImage: {
        'gradient-sqe': 'linear-gradient(135deg, #C060E0 0%, #5B8DF5 100%)',
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [],
} satisfies Config
