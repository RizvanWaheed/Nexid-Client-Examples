import { bootstrapApplication } from '@angular/platform-browser';
import { App } from './app/app/app';
import { appConfig } from './app/app.config';

bootstrapApplication(App, appConfig).catch(err => {
  console.error(err);
  document.body.textContent = err instanceof Error ? err.message : String(err);
});
