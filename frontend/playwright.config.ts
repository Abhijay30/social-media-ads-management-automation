import {defineConfig} from '@playwright/test';

export default defineConfig({
  testDir:'./tests',
  workers:1,
  timeout:45_000,
  use:{
    baseURL:process.env.POSTROOM_TEST_URL??'http://127.0.0.1:4173',
    channel:process.env.POSTROOM_BROWSER_CHANNEL||undefined,
    trace:'retain-on-failure',
    viewport:{width:1440,height:1000}
  }
});
