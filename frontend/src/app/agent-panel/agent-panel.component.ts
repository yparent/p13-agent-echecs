import { Component, ElementRef, computed, inject, input, linkedSignal, output } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { DomSanitizer } from '@angular/platform-browser';

import { Analysis, Video } from '../models';
import { formatEvaluation, frenchSan, whiteShare } from '../notation';

@Component({
  selector: 'app-agent-panel',
  imports: [FormsModule],
  templateUrl: './agent-panel.component.html',
  styleUrl: './agent-panel.component.scss',
})
export class AgentPanelComponent {
  readonly analysis = input<Analysis | null>(null);
  readonly loading = input(false);
  readonly error = input<string | null>(null);
  readonly started = input(false);

  readonly playMove = output<string>();
  readonly ask = output<string>();

  private readonly sanitizer = inject(DomSanitizer);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);

  /** La vidéo ouverte se ferme quand l'analyse change. */
  readonly openVideo = linkedSignal<Analysis | null, Video | null>({
    source: this.analysis,
    computation: () => null,
  });
  readonly playerUrl = computed(() => {
    const id = this.openVideo()?.video_id;
    // L'identifiant est vérifié avant de contourner la protection d'Angular sur les iframes.
    if (!id || !/^[\w-]{11}$/.test(id)) return null;
    return this.sanitizer.bypassSecurityTrustResourceUrl(
      `https://www.youtube-nocookie.com/embed/${id}`,
    );
  });

  question = '';
  readonly san = frenchSan;
  readonly evaluationText = formatEvaluation;
  readonly whiteShare = whiteShare;

  submit(): void {
    const question = this.question.trim();
    if (!question) return;
    this.ask.emit(question);
    this.question = '';
    // La réponse s'affiche en haut du panneau, loin du champ de question.
    this.host.nativeElement.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  isLink(source: string): boolean {
    return /^https?:\/\//.test(source);
  }
}
