import { defineConfig } from 'vitest/config';

export default defineConfig({
  test: {
    // Runtime artifacts, downloaded material and isolated fixture sites must never become executable test inputs.
    include: ['scripts/__tests__/**/*.test.ts', 'vendor/agents-radar/src/__tests__/**/*.test.ts'],
  },
});
