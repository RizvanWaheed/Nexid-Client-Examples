import { ChangeDetectionStrategy, Component, ElementRef, inject, input, OnDestroy, signal, viewChild } from '@angular/core';
import { firstValueFrom } from 'rxjs';
import { captureFrames, Modality, NexidApiError, NexidBiometricsService, VerificationResult } from '../public-api';

/** Live camera → 3 frames → 1:1 face verification. <nx-face-verify [subjectId]="id" /> */
@Component({
  selector: 'nx-face-verify',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <video #video autoplay playsinline muted [class.live]="streaming()"></video>
    @if (!streaming()) {
      <button type="button" (click)="start()">Start camera</button>
    } @else {
      <button type="button" (click)="verify()" [disabled]="busy()">{{ busy() ? 'Verifying…' : 'Verify' }}</button>
    }
    @if (result(); as r) {
      <p role="status" [class]="r.decision">
        {{ r.decision }} · score {{ r.score ?? '—' }} / threshold {{ r.threshold }}
        @if (r.reason) { · {{ r.reason }} }
      </p>
    }
    @if (error()) { <p role="alert">{{ error() }}</p> }
  `,
  styles: `video { width: 100%; max-width: 480px; border-radius: 12px; background: #111; }
           .Match { color: #1f7a3a } .NoMatch, .Rejected { color: #c1121f }`,
})
export class FaceVerifyComponent implements OnDestroy {
  readonly subjectId = input.required<string>();

  private readonly api = inject(NexidBiometricsService);
  private readonly video = viewChild.required<ElementRef<HTMLVideoElement>>('video');
  private stream?: MediaStream;

  readonly streaming = signal(false);
  readonly busy = signal(false);
  readonly result = signal<VerificationResult | null>(null);
  readonly error = signal('');

  async start(): Promise<void> {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'user', width: { ideal: 1280 }, height: { ideal: 720 } } });
      this.stream = stream;
      this.video().nativeElement.srcObject = stream;
      this.streaming.set(true);
    } catch {
      this.error.set('Camera permission is required.');
    }
  }

  async verify(): Promise<void> {
    this.busy.set(true);
    this.error.set('');
    try {
      // Several frames let the face service check liveness and frame consistency.
      const images = await captureFrames(this.video().nativeElement, 3);
      this.result.set(await firstValueFrom(this.api.verify(Modality.Face, this.subjectId(), { images, source: 'Camera' })));
    } catch (e) {
      this.error.set(e instanceof NexidApiError
        ? (e.captureRejected ? `Please retake: ${e.detail}` : `${e.title} (${e.code})`)
        : 'Verification failed.');
    } finally {
      this.busy.set(false);
    }
  }

  ngOnDestroy(): void {
    this.stream?.getTracks().forEach(t => t.stop());
  }
}
