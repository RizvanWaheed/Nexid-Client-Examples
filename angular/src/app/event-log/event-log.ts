import { DatePipe } from '@angular/common';
import { Component, inject } from '@angular/core';
import { AuthService } from '../auth/auth.service';

/** The token log: sign-in, expiring warnings, renewals, 401 retries and the end of the session. */
@Component({
  selector: 'app-event-log',
  imports: [DatePipe],
  templateUrl: './event-log.html',
  styleUrl: './event-log.scss',
})
export class EventLog {
  protected readonly auth = inject(AuthService);
}
