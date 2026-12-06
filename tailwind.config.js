/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    './templates/**/*.html',
    './static/js/**/*.js',
  ],
  theme: {
    extend: {
      colors: {
        primary: {
          50: '#F0FDFA',
          600: '#0F766E',
          700: '#115E59',
        },
        secondary: {
          600: '#0E7490',
        },
        canvas: '#F8FAFC',
        surface: '#FFFFFF',
        border: '#E2E8F0',
        'text-primary': '#0F172A',
        'text-secondary': '#475569',
        success: '#15803D',
        warning: '#B45309',
        error: '#B91C1C',
        info: '#0369A1',
        neutral: {
          50: '#F8FAFC',
          100: '#F1F5F9',
          200: '#E2E8F0',
          300: '#CBD5E1',
          400: '#94A3B8',
          500: '#64748B',
          600: '#475569',
          700: '#334155',
          800: '#1E293B',
          900: '#0F172A',
        },
      },
      fontFamily: {
        sans: ['system-ui', '-apple-system', '"Segoe UI"', 'Roboto', 'sans-serif'],
        mono: ['ui-monospace', '"Cascadia Mono"', '"SFMono-Regular"', 'monospace'],
      },
      borderRadius: {
        sm: '8px',
        md: '12px',
        lg: '16px',
        xl: '20px',
      },
      boxShadow: {
        none: 'none',
        sm: '0 1px 2px rgba(15, 23, 42, 0.05)',
        md: '0 6px 16px rgba(15, 23, 42, 0.08)',
        lg: '0 12px 28px rgba(15, 23, 42, 0.14)',
      },
    },
  },
  plugins: [],
};
