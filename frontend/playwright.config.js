import {defineConfig, devices} from '@playwright/test';
export default defineConfig({
  testDir:'./e2e',
  use:{...devices['Desktop Chrome'], baseURL:'http://127.0.0.1:5173',
    channel: process.env.PLAYWRIGHT_CHANNEL || (process.platform === 'win32' ? 'msedge' : undefined)},
  workers:1,
  timeout:35000,
  expect:{timeout:10000},
  reporter:'list',
});
